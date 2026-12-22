"""Automations see each access event once, when it happens."""

import datetime as dt
from unittest.mock import patch

import pytest
from homeassistant.core import Context
from homeassistant.helpers import entity_registry as er

from custom_components.soyal_access.const import DOMAIN
from custom_components.soyal_access.event import ACCESS_EVENT_TYPES
from custom_components.soyal_access.protocol import Frame
from tests.test_history_query import loaded_entry

pytestmark = pytest.mark.usefixtures("enable_custom_integrations", "socket_enabled")
EMPTY = Frame(0, 4, b"\x02")


@pytest.fixture(autouse=True)
def skip_network_polling(monkeypatch):
    monkeypatch.setattr(
        "custom_components.soyal_access.hub.Hub.start_polling", lambda self: None
    )


def frame(when, code=0x0B, user=10):
    clock = [when.second, when.minute, when.hour, 1, when.day, when.month]
    data = [2, *clock, when.year - 2000, 1, *user.to_bytes(2, "big")]
    return Frame(0, code, bytes(data).ljust(25, b"\0"))


@pytest.fixture
async def door(hass, freezer):
    """Return a function that feeds one FIFO reply and gives the event state."""
    await hass.config.async_set_time_zone("Asia/Taipei")
    freezer.move_to("2026-12-22T04:00:00+00:00")
    async with loaded_entry(hass) as entry:
        hass.config_entries.async_update_entry(
            entry, options={"user_names": {"10": "志豪"}}
        )
        hub = entry.runtime_data
        hub._validation_polls = 2
        entity_id = er.async_get(hass).async_get_entity_id(
            "event", DOMAIN, f"{entry.entry_id}:2:access_event"
        )

        async def read(reply):
            with patch.object(hub.transport, "read_fifo_event", return_value=reply):
                await hub._read_fifo_event()
            await hass.async_block_till_done()
            return hass.states.get(entity_id)

        read.hub = hub
        read.entity_id = entity_id
        yield read


NOW = dt.datetime(2026, 12, 22, 12, 0, 0)


async def test_live_event_names_the_person(hass, door):
    assert (await door(EMPTY)).state == "unknown"
    state = await door(frame(NOW))
    assert state.attributes["event_type"] == "card_access"
    assert state.attributes["user_name"] == "志豪"
    assert state.attributes["user_address"] == 10
    assert state.attributes["event_time"] == "2026-12-22T12:00:00"
    assert set(state.attributes["event_types"]) == set(ACCESS_EVENT_TYPES)

    state = await door(frame(NOW, code=0x01, user=65535))
    assert state.attributes["event_type"] == "invalid_user_pin"
    assert state.attributes["user_name"] is None
    assert state.attributes["user_address"] is None


async def test_backlog_is_stored_but_not_announced(hass, door):
    assert (await door(frame(NOW - dt.timedelta(hours=3)))).state == "unknown"
    recent = await door(frame(NOW - dt.timedelta(seconds=30)))
    assert recent.attributes["event_type"] == "card_access"
    assert door.hub.fifo_storage.read_history(2)[0] == 2


async def test_wrong_controller_clock_never_silences_live_events(hass, door):
    await door(EMPTY)
    state = await door(frame(NOW - dt.timedelta(days=400)))
    assert state.attributes["event_type"] == "card_access"
    # After a reconnect, waiting events are backlog again.
    door.hub.transport.session_id += 1
    again = await door(frame(NOW - dt.timedelta(days=300)))
    assert again.state == state.state


async def test_event_read_twice_is_announced_once(hass, door):
    await door(EMPTY)
    first = await door(frame(NOW))
    assert (await door(frame(NOW))).state == first.state


async def test_stopped_controller_clock_still_announces_each_event(hass, door, freezer):
    await door(EMPTY)
    first = await door(frame(NOW))
    door.hub._fifo_delete_waiting_for_poll = False
    with patch.object(door.hub.transport, "delete_fifo_event", return_value=4):
        await door.hub._delete_fifo_event()
    freezer.tick(5)
    assert (await door(frame(NOW))).state != first.state


async def test_ha_operations_are_announced(hass, door, hass_admin_user):
    with patch.object(door.hub.transport, "control_node", return_value=4):
        await door.hub.pulse(user_id=Context(user_id=hass_admin_user.id).user_id)
    await hass.async_block_till_done()
    attributes = hass.states.get(door.entity_id).attributes
    assert attributes["event_type"] == "ha_pulse_open"
    assert attributes["user_name"] == hass_admin_user.name
