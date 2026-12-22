"""The bundled dashboard card loads by itself and never blocks door control."""

from unittest.mock import AsyncMock, Mock

import pytest
from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL

from custom_components.soyal_access.frontend import (
    CARD_PATH,
    CARD_URL,
    async_setup_card,
)


@pytest.fixture
def frontend(hass):
    hass.config.components.add("frontend")
    hass.data[DATA_EXTRA_MODULE_URL] = urls = set()
    hass.http = Mock(async_register_static_paths=AsyncMock())
    return urls


async def test_card_is_served_and_loaded(hass, frontend):
    await async_setup_card(hass)
    (config,) = hass.http.async_register_static_paths.await_args.args[0]
    assert (config.url_path, config.path) == (CARD_URL, str(CARD_PATH))
    (url,) = frontend
    assert url.startswith(f"{CARD_URL}?v=")


async def test_card_failure_is_only_logged(hass, frontend, caplog):
    hass.http.async_register_static_paths.side_effect = RuntimeError
    await async_setup_card(hass)
    assert not frontend
    assert "door control unaffected" in caplog.text


async def test_card_is_skipped_without_frontend(hass):
    hass.http = Mock(async_register_static_paths=AsyncMock())
    await async_setup_card(hass)
    hass.http.async_register_static_paths.assert_not_awaited()
