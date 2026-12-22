"""Read-only history query action and display names."""

import hashlib
import sqlite3
from contextlib import asynccontextmanager
from unittest.mock import patch

import pytest
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er

from custom_components.soyal_access.const import DOMAIN
from custom_components.soyal_access.fifo_storage import FifoStorage
from tests.test_ha import gateway, setup_entry

pytestmark = pytest.mark.usefixtures("enable_custom_integrations", "socket_enabled")


@pytest.fixture(autouse=True)
def skip_network_polling(monkeypatch):
    monkeypatch.setattr(
        "custom_components.soyal_access.hub.Hub.start_polling", lambda self: None
    )


@asynccontextmanager
async def loaded_entry(hass):
    """Unload before the gateway closes, since it waits for its connection."""
    async with gateway() as (port, _, _):
        entry = await setup_entry(hass, port)
        try:
            yield entry
        finally:
            await hass.config_entries.async_unload(entry.entry_id)


def save(storage, local, user=2, kind="card_access", *, node=2, code=11, at=None):
    storage.save_event(
        {
            "node_id": node,
            "event_code": code,
            "event_type": kind,
            "event_time_local": local,
            "port": 1,
            "user_address": user,
            "raw_frame_hex": "00",
        },
        at or "2026-12-20T00:00:00+00:00",
    )


async def query(hass, **data):
    return await hass.services.async_call(
        DOMAIN, "query_history", data, blocking=True, return_response=True
    )


async def open_names(hass, entry):
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    return await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "names"}
    )


async def test_query_filters_orders_and_never_writes(hass):
    await hass.config.async_set_time_zone("Asia/Taipei")
    async with loaded_entry(hass) as entry:
        storage = entry.runtime_data.fifo_storage
        save(storage, "2026-12-21T23:59:59")
        save(storage, "2026-12-22T09:00:00", 10)
        save(storage, "2026-12-22T08:00:00")  # delivered late: sorted by time
        save(storage, "2026-12-22T08:30:00", 2, "unknown_event", code=1)
        save(storage, "2026-12-22T08:00:00", node=3)
        # Invalid controller clock: 17:00 UTC is 01:00 the next day in Taipei.
        save(storage, None, 20, at="2026-12-21T17:00:00.5+00:00")
        save(storage, None, 20, at="not a time")
        storage.save_ha_event(
            2,
            "ha_pulse_open",
            "2026-12-22T02:00:00+00:00",
            "2026-12-22T10:00:00.123456+08:00",
            "id",
            "Admin",
        )
        before = hashlib.sha256(storage.path.read_bytes()).hexdigest()

        result = await query(hass, start_date="2026-12-22")
        assert [(e["local_time"][11:], e["event_type"]) for e in result["events"]] == [
            ("10:00:00", "ha_pulse_open"),
            ("09:00:00", "card_access"),
            ("08:30:00", "invalid_user_pin"),
            ("08:00:00", "card_access"),
            ("01:00:00", "card_access"),
        ]
        assert result["events"][0]["user_name"] == "Admin"
        assert (result["total"], result["truncated"]) == (5, False)
        assert result["end_date"] == "2026-12-22"
        assert [u["user_address"] for u in result["users"]] == [2, 10, 20]

        assert (await query(hass, start_date="2026-12-22", user_address=10))[
            "total"
        ] == 1
        assert (await query(hass, start_date="2026-12-21", end_date="2026-12-22"))[
            "total"
        ] == 6
        assert (await query(hass, start_date="2026-12-19"))["events"] == []
        assert hashlib.sha256(storage.path.read_bytes()).hexdigest() == before


async def test_query_defaults_to_today_and_caps_rows(hass, freezer):
    await hass.config.async_set_time_zone("Asia/Taipei")
    freezer.move_to("2026-12-21T17:00:00+00:00")
    async with loaded_entry(hass) as entry:
        for index in range(105):
            save(
                entry.runtime_data.fifo_storage,
                f"2026-12-22T08:{index // 60:02}:{index % 60:02}",
            )
        result = await query(hass)
        assert (result["total"], len(result["events"])) == (105, 100)
        assert result["truncated"] is True
        assert result["events"][0]["local_time"] == "2026-12-22T08:01:44"


async def test_query_errors(hass):
    async with loaded_entry(hass) as entry:
        with pytest.raises(ServiceValidationError) as err:
            await query(hass, start_date="2026-12-22", end_date="2026-12-21")
        assert err.value.translation_key == "invalid_date_range"
        with pytest.raises(ServiceValidationError) as err:
            await query(hass, config_entry_id="missing")
        assert err.value.translation_key == "entry_not_loaded"
        with (
            patch.object(FifoStorage, "query_history", side_effect=sqlite3.Error),
            pytest.raises(HomeAssistantError) as err,
        ):
            await query(hass)
        assert err.value.translation_key == "history_unavailable"

        async with loaded_entry(hass):
            with pytest.raises(ServiceValidationError) as err:
                await query(hass)
            assert err.value.translation_key == "choose_entry"
            assert (await query(hass, config_entry_id=entry.entry_id))["total"] == 0


async def test_names_apply_without_reconnecting(hass):
    async with loaded_entry(hass) as entry:
        hub = entry.runtime_data
        flow = await open_names(hass, entry)
        assert (flow["type"], flow["reason"]) == (FlowResultType.ABORT, "no_users")

        save(hub.fifo_storage, "2026-12-22T08:00:00", 10)
        save(hub.fifo_storage, "2026-12-22T08:01:00", 2)
        save(hub.fifo_storage, "2026-12-22T08:02:00", 65535, "egress", code=16)
        flow = await open_names(hass, entry)
        assert [str(key) for key in flow["data_schema"].schema] == ["#2", "#10"]
        flow = await hass.config_entries.options.async_configure(
            flow["flow_id"], {"#2": " 小明 ", "#10": ""}
        )
        assert flow["type"] is FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        assert entry.options == {"user_names": {"2": "小明"}}
        assert entry.runtime_data is hub
        assert hub.transport.session_id == 1

        entity_id = er.async_get(hass).async_get_entity_id(
            "sensor", DOMAIN, f"{entry.entry_id}:2:access_event_history"
        )
        events = hass.states.get(entity_id).attributes["events"]
        assert [e["user_name"] for e in events] == [None, "小明", None]

        # Clearing a field removes the name again.
        flow = await open_names(hass, entry)
        await hass.config_entries.options.async_configure(flow["flow_id"], {})
        assert entry.options == {"user_names": {}}
