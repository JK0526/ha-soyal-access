"""Actions exposed by the integration."""

import sqlite3

import voluptuous as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import SupportsResponse, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.util import dt as dt_util

from .const import DOMAIN, HISTORY_LIMIT, MAX_USER_ADDRESS

SERVICE_QUERY_HISTORY = "query_history"
_QUERY_SCHEMA = vol.Schema(
    {
        vol.Optional("config_entry_id"): cv.string,
        vol.Optional("start_date"): cv.date,
        vol.Optional("end_date"): cv.date,
        vol.Optional("user_address"): vol.All(
            vol.Coerce(int), vol.Range(min=0, max=MAX_USER_ADDRESS)
        ),
    }
)


def _to_local(received_at):
    """Convert a stored UTC timestamp to HA local time for SQLite."""
    parsed = dt_util.parse_datetime(received_at)
    return dt_util.as_local(parsed).isoformat() if parsed else ""


def _loaded_entry(hass, entry_id):
    """Return the requested entry, or the only loaded one when none is given."""
    entries = [
        entry
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED and entry_id in (None, entry.entry_id)
    ]
    if len(entries) == 1:
        return entries[0]
    raise ServiceValidationError(
        translation_domain=DOMAIN,
        translation_key="choose_entry" if entries else "entry_not_loaded",
    )


async def _query_history(call):
    hass = call.hass
    hub = _loaded_entry(hass, call.data.get("config_entry_id")).runtime_data
    start = call.data.get("start_date") or call.data.get("end_date")
    start = start or dt_util.now().date()
    end = call.data.get("end_date") or start
    if end < start:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="invalid_date_range"
        )
    storage = hub.fifo_storage
    try:
        total, events = await hass.async_add_executor_job(
            storage.query_history,
            hub.node_id,
            start.isoformat(),
            end.isoformat(),
            call.data.get("user_address"),
            HISTORY_LIMIT,
            _to_local,
        )
        addresses = await hass.async_add_executor_job(
            storage.read_user_addresses, hub.node_id
        )
    except (OSError, sqlite3.Error) as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="history_unavailable"
        ) from err
    names = hub.user_names
    return {
        "node_id": hub.node_id,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "total": total,
        "truncated": total > len(events),
        "events": hub.add_user_names(events),
        "users": [
            {"user_address": address, "name": names.get(address)}
            for address in sorted({*addresses, *names})
        ],
    }


@callback
def async_setup_services(hass):
    hass.services.async_register(
        DOMAIN,
        SERVICE_QUERY_HISTORY,
        _query_history,
        schema=_QUERY_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
