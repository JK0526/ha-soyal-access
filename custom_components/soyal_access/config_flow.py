"""Validate gateway settings without opening a socket."""

import ipaddress
import re
import sqlite3

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    TextSelector,
)

from .const import (
    CONF_USER_NAMES,
    DEFAULT_NODE_ID,
    DEFAULT_PORT,
    DOMAIN,
    MAX_NODE_ID,
    MIN_NODE_ID,
)
from .scan import scan_stations

COMMON_STATIONS = range(1, 17)
ALL_STATIONS = range(MIN_NODE_ID, MAX_NODE_ID + 1)


def normalized_host(value: str) -> str:
    host = value.strip().lower().rstrip(".")
    try:
        return ipaddress.ip_address(host).compressed
    except ValueError:
        if len(host) > 253 or not all(
            re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
            for label in host.split(".")
        ):
            raise vol.Invalid("invalid_host") from None
        return host


def schema(defaults, *, search=False):
    """Build the Gateway form. With search, an empty station is looked up."""
    node_id = (
        vol.Optional(
            "node_id", description={"suggested_value": defaults.get("node_id")}
        )
        if search
        else vol.Required("node_id", default=defaults.get("node_id", DEFAULT_NODE_ID))
    )
    return vol.Schema(
        {
            vol.Required("host", default=defaults.get("host", "")): str,
            vol.Required("port", default=defaults.get("port", DEFAULT_PORT)): vol.All(
                int, vol.Range(min=1, max=65535)
            ),
            node_id: NumberSelector(
                NumberSelectorConfig(
                    min=MIN_NODE_ID,
                    max=MAX_NODE_ID,
                    step=1,
                    mode=NumberSelectorMode.BOX,
                )
            ),
        }
    )


class SoyalConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Create or reconfigure one gateway entry."""

    def __init__(self):
        self._gateway = {}
        self._stations = COMMON_STATIONS
        self._scan_task = None
        self._found = []

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return SoyalOptionsFlow()

    async def async_step_user(self, user_input=None):
        return await self._configure("user", self._gateway, user_input)

    async def async_step_scan(self, user_input=None):
        """Look for stations while the frontend shows the progress."""
        if self._scan_task is None:
            self._scan_task = self.hass.async_create_task(
                scan_stations(
                    self._gateway["host"],
                    self._gateway["port"],
                    self._stations,
                    self.async_update_progress,
                )
            )
        if not self._scan_task.done():
            return self.async_show_progress(
                step_id="scan",
                progress_action="scan",
                progress_task=self._scan_task,
                description_placeholders={
                    "first": str(self._stations[0]),
                    "last": str(self._stations[-1]),
                },
            )
        task, self._scan_task = self._scan_task, None
        try:
            self._found = task.result()
        except OSError:
            return self.async_show_progress_done(next_step_id="cannot_connect")
        return self.async_show_progress_done(
            next_step_id="station" if self._found else "not_found"
        )

    async def async_step_scan_all(self, user_input=None):
        self._stations = ALL_STATIONS
        return await self.async_step_scan()

    async def async_step_not_found(self, user_input=None):
        options = ["user"]
        if self._stations is not ALL_STATIONS:
            options.insert(0, "scan_all")
        return self.async_show_menu(step_id="not_found", menu_options=options)

    async def async_step_cannot_connect(self, user_input=None):
        return self.async_show_menu(
            step_id="cannot_connect", menu_options=["scan", "user"]
        )

    async def async_step_station(self, user_input=None):
        """Let the user confirm which door controller this is."""
        if user_input is not None:
            return self._create(
                {**self._gateway, "node_id": int(user_input["node_id"])}
            )
        stations = [str(station) for station in self._found]
        return self.async_show_form(
            step_id="station",
            data_schema=vol.Schema(
                {
                    vol.Required("node_id", default=stations[0]): SelectSelector(
                        SelectSelectorConfig(options=stations)
                    )
                }
            ),
        )

    def _create(self, data):
        # Another flow may have added this Gateway while this one was searching.
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title=self.unique_id, data=data)

    async def async_step_reconfigure(self, user_input=None):
        entry = self._get_reconfigure_entry()
        return await self._configure("reconfigure", entry.data, user_input)

    async def _configure(self, step, defaults, user_input):
        errors = {}
        if user_input is not None:
            search = step == "user" and user_input.get("node_id") is None
            data = {"node_id": defaults.get("node_id", DEFAULT_NODE_ID), **user_input}
            if search:
                data["node_id"] = DEFAULT_NODE_ID
            try:
                data["host"] = normalized_host(data["host"])
            except vol.Invalid:
                errors["host"] = "invalid_host"
            node_id = data["node_id"]
            if (
                type(node_id) not in (int, float)
                or not MIN_NODE_ID <= node_id <= MAX_NODE_ID
                or node_id % 1
            ):
                errors["node_id"] = "invalid_node_id"
            else:
                data["node_id"] = int(node_id)
            if not errors:
                key = f"[{data['host']}]:{data['port']}"
                # A page closed during the search leaves its flow behind. It must
                # not block a new attempt.
                await self.async_set_unique_id(key, raise_on_progress=False)
                if step == "user":
                    # Checked first: never search a Gateway that is in use.
                    self._abort_if_unique_id_configured()
                    self._gateway = {"host": data["host"], "port": data["port"]}
                    if search:
                        self._stations = COMMON_STATIONS
                        return await self.async_step_scan()
                    return self._create(data)
                entry = self._get_reconfigure_entry()
                if any(
                    other.entry_id != entry.entry_id and other.unique_id == key
                    for other in self._async_current_entries()
                ):
                    return self.async_abort(reason="already_configured")
                if data["node_id"] != entry.data.get("node_id", DEFAULT_NODE_ID):
                    hub = getattr(entry, "runtime_data", None)
                    if (
                        entry.state is not config_entries.ConfigEntryState.LOADED
                        or hub is None
                        or hub.stopping
                        or hub.node_id != entry.data.get("node_id", DEFAULT_NODE_ID)
                    ):
                        return self.async_abort(reason="node_change_unavailable")
                    if (
                        hub.busy
                        or hub.hold_open is True
                        or not hub.hold_open_timeout.can_change_node
                    ):
                        return self.async_abort(reason="node_change_hold_open")
                updated = dict(entry.data) | data
                return self.async_update_reload_and_abort(
                    entry, unique_id=key, title=key, data=updated
                )
        return self.async_show_form(
            step_id=step,
            data_schema=schema(defaults | (user_input or {}), search=step == "user"),
            errors=errors,
        )


class SoyalOptionsFlow(config_entries.OptionsFlow):
    """Name the people found in the access history."""

    async def async_step_init(self, user_input=None):
        entry = self.config_entry
        if entry.state is not config_entries.ConfigEntryState.LOADED:
            return self.async_abort(reason="not_loaded")
        hub = entry.runtime_data
        names = hub.user_names
        try:
            found = await self.hass.async_add_executor_job(
                hub.fifo_storage.read_user_addresses, hub.node_id
            )
        except (OSError, sqlite3.Error):
            return self.async_abort(reason="history_unavailable")
        addresses = sorted({*found, *names})
        if not addresses:
            return self.async_abort(reason="no_users")

        # The addresses are only known at runtime, so the field name doubles as
        # its label: the frontend shows it when no translation exists.
        fields = {f"#{address}": address for address in addresses}
        if user_input is not None:
            for field, address in fields.items():
                if name := user_input.get(field, "").strip():
                    names[address] = name
                else:
                    names.pop(address, None)
            options = {
                **entry.options,
                CONF_USER_NAMES: {str(key): names[key] for key in sorted(names)},
            }
            # Saved first so entities refresh with the new names, without a
            # reload that would drop the door connection.
            self.hass.config_entries.async_update_entry(entry, options=options)
            async_dispatcher_send(self.hass, hub.events_signal)
            return self.async_create_entry(data=options)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        field, description={"suggested_value": names.get(address, "")}
                    ): TextSelector()
                    for field, address in fields.items()
                }
            ),
        )
