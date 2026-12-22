"""Live access events for automations, separate from the stored history."""

from homeassistant.components.event import EventEntity
from homeassistant.core import callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .fifo import EVENT_TYPES

ACCESS_EVENT_TYPES = [
    *EVENT_TYPES.values(),
    "unknown_event",
    "ha_pulse_open",
    "ha_hold_open",
    "ha_release_open",
    "ha_hold_open_timeout",
]


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([AccessEvent(entry.runtime_data)])


class AccessEvent(EventEntity):
    """Fire once for each access event as it happens."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_translation_key = "access_event"
    _attr_event_types = ACCESS_EVENT_TYPES
    # Names stay in the integration's own database, not in the Recorder.
    _unrecorded_attributes = frozenset({"user_name", "user_address"})

    def __init__(self, hub):
        self._hub = hub
        self._attr_unique_id = f"{hub.node_uid}:access_event"
        self._attr_device_info = hub.node_device

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(self.hass, self._hub.access_signal, self._received)
        )

    @callback
    def _received(self, event):
        (event,) = self._hub.add_user_names([event])
        address = event["user_address"]
        self._trigger_event(
            event["event_type"],
            {
                "user_name": event["user_name"],
                "user_address": address if 0 <= address < 65535 else None,
                "event_time": event["event_time_local"],
            },
        )
        self.async_write_ha_state()
