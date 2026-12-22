"""SOYAL Gateway connectivity."""

import logging
import sqlite3
from pathlib import Path

from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .backup import BackupView
from .const import CONF_HISTORY_FILE, CONF_USER_NAMES, DOMAIN, PLATFORMS
from .frontend import async_setup_card
from .history_files import FOLDER, SUFFIX, adopt, save_details
from .hub import Hub
from .services import async_setup_services

_LOGGER = logging.getLogger(__name__)
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

_REMOVED_ENTITIES = {
    ("button", "manual_query"),
    ("sensor", "query_result"),
    ("button", "read_fifo_event"),
    ("button", "sync_one_fifo_event"),
    ("sensor", "fifo_read_result"),
    ("sensor", "fifo_sync_status"),
    ("switch", "fifo_auto_sync"),
}


def _remove_legacy_features(hass, entry):
    """Remove only the retired entity registry entries for this config entry."""
    data = dict(entry.data)
    for key in ("desired_auto_sync", "fifo_auto_sync"):
        data.pop(key, None)
    if data != entry.data:
        hass.config_entries.async_update_entry(entry, data=data)

    registry = er.async_get(hass)
    for domain, suffix in _REMOVED_ENTITIES:
        unique_id = f"{entry.entry_id}:2:{suffix}"
        entity_id = registry.async_get_entity_id(domain, DOMAIN, unique_id)
        if (
            entity_id
            and registry.async_get(entity_id).config_entry_id == entry.entry_id
        ):
            registry.async_remove(entity_id)


def _remove_inactive_nodes(hass, entry, hub):
    """Remove registry entries belonging to this entry's former stations."""
    devices = dr.async_get(hass)
    entities = er.async_get(hass)
    prefix = f"{entry.entry_id}:"

    def is_inactive_node(identifier):
        node = identifier.removeprefix(prefix)
        return (
            identifier.startswith(prefix)
            and node.isdecimal()
            and int(node) != hub.node_id
        )

    for entity in er.async_entries_for_config_entry(entities, entry.entry_id):
        node_uid = entity.unique_id.rpartition(":")[0]
        if entity.platform == DOMAIN and is_inactive_node(node_uid):
            entities.async_remove(entity.entity_id)
    for device in dr.async_entries_for_config_entry(devices, entry.entry_id):
        if any(
            domain == DOMAIN and is_inactive_node(uid)
            for domain, uid in device.identifiers
        ):
            devices.async_remove_device(device.id)


async def async_setup(hass, config):
    """Register the integration's actions and dashboard card."""
    async_setup_services(hass)
    if "http" in hass.config.components:
        hass.http.register_view(BackupView)
    await async_setup_card(hass)
    return True


def _history_path(hass, entry):
    return Path(hass.config.path(FOLDER, f"{entry.entry_id}{SUFFIX}"))


async def _adopt_history(hass, entry):
    """Take over the database chosen during setup, once, before it is opened."""
    data = dict(entry.data)
    if (name := data.pop(CONF_HISTORY_FILE, None)) is None:
        return
    try:
        await hass.async_add_executor_job(
            adopt, Path(hass.config.path(FOLDER)), name, _history_path(hass, entry)
        )
    except (OSError, sqlite3.Error):
        # The door matters more. The old file is untouched and can be chosen
        # again by adding the Gateway another time.
        _LOGGER.exception("SOYAL history %s could not be taken over", name)
    hass.config_entries.async_update_entry(entry, data=data)


async def async_setup_entry(hass, entry):
    """Open one socket and expose its connection state."""
    await _adopt_history(hass, entry)
    _remove_legacy_features(hass, entry)
    gateway_device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, entry.entry_id)},
        name="SOYAL Gateway",
    )
    hub = Hub(hass, entry, gateway_device.id)
    await hub.warn_legacy_uncertainty()
    await hub.initialize_fifo_storage()
    entry.runtime_data = hub
    try:
        await hub.hold_open_timeout.async_load()
        await hub.transport.start()
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
        _remove_inactive_nodes(hass, entry, hub)
    except BaseException:
        await hub.stop()
        raise

    hub.start_polling()

    async def stop(_event):
        await hub.stop()

    entry.async_on_unload(hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, stop))
    return True


async def async_unload_entry(hass, entry):
    """Unload the sensor and release the socket."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    await entry.runtime_data.stop()
    return True


async def async_remove_entry(hass, entry):
    """Keep the history and its names so the Gateway can be added again."""
    try:
        await hass.async_add_executor_job(
            save_details,
            _history_path(hass, entry),
            entry.title,
            dict(entry.options.get(CONF_USER_NAMES, {})),
        )
    except OSError:
        _LOGGER.exception("SOYAL names could not be kept, the history is unaffected")
