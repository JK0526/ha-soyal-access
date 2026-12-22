"""Serve the bundled dashboard card and load it on every dashboard."""

import logging
from hashlib import sha256
from pathlib import Path

from homeassistant.components.http import StaticPathConfig

from ..const import DOMAIN

_LOGGER = logging.getLogger(__name__)
CARD_PATH = Path(__file__).parent / "soyal-access-card.js"
CARD_URL = f"/{DOMAIN}/soyal-access-card.js"


async def async_setup_card(hass):
    """Load the card. A failure here must never affect door control."""
    if "frontend" not in hass.config.components:
        return
    try:
        from homeassistant.components.frontend import add_extra_js_url

        content = await hass.async_add_executor_job(CARD_PATH.read_bytes)
        await hass.http.async_register_static_paths(
            [StaticPathConfig(CARD_URL, str(CARD_PATH), True)]
        )
        # The digest changes with the file, so browsers never keep an old card.
        digest = sha256(content).hexdigest()[:12]
        add_extra_js_url(hass, f"{CARD_URL}?v={digest}")
    except Exception:
        _LOGGER.exception("SOYAL dashboard card unavailable, door control unaffected")
