"""Download a full backup of one Gateway's history and names."""

import logging
import sqlite3
from datetime import timedelta
from http import HTTPStatus

from aiohttp import web
from homeassistant.components.http import KEY_HASS, KEY_HASS_USER, HomeAssistantView
from homeassistant.components.http.auth import async_sign_path
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import Unauthorized
from homeassistant.util import dt as dt_util

from .const import CONF_USER_NAMES, DOMAIN
from .history_files import create_backup

_LOGGER = logging.getLogger(__name__)
LINK_LIFETIME = timedelta(minutes=10)


class BackupView(HomeAssistantView):
    """Serve backups to administrators only: they contain names and times."""

    url = f"/api/{DOMAIN}/backup/{{entry_id}}"
    name = f"api:{DOMAIN}:backup"

    async def get(self, request, entry_id):
        if not request[KEY_HASS_USER].is_admin:
            raise Unauthorized
        hass = request.app[KEY_HASS]
        entry = hass.config_entries.async_get_entry(entry_id)
        if (
            entry is None
            or entry.domain != DOMAIN
            or entry.state is not ConfigEntryState.LOADED
        ):
            return self.json_message("Not loaded", HTTPStatus.NOT_FOUND)
        hub = entry.runtime_data
        now = dt_util.now()
        try:
            content = await hass.async_add_executor_job(
                create_backup,
                hub.fifo_storage,
                hub.node_id,
                dict(entry.options.get(CONF_USER_NAMES, {})),
                now,
            )
        except (OSError, sqlite3.Error):
            _LOGGER.exception("SOYAL backup failed")
            return self.json_message("Backup failed", HTTPStatus.INTERNAL_SERVER_ERROR)
        name = f"soyal-access-node{hub.node_id:02d}-{now:%Y%m%d-%H%M}.zip"
        return web.Response(
            body=content,
            content_type="application/zip",
            headers={
                "Content-Disposition": f'attachment; filename="{name}"',
                "Cache-Control": "no-store",
            },
        )


def async_backup_link(hass, entry_id):
    """Return a short-lived link that works for the current user only."""
    return async_sign_path(hass, f"/api/{DOMAIN}/backup/{entry_id}", LINK_LIFETIME)
