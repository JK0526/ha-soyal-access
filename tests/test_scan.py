"""Station search: read-only, tolerant of slow replies, and never automatic."""

import asyncio
import contextlib
from contextlib import asynccontextmanager

import pytest
from homeassistant.config_entries import SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType

from custom_components.soyal_access import scan
from custom_components.soyal_access.const import DOMAIN
from custom_components.soyal_access.protocol import Frame, FrameBuffer, encode

pytestmark = pytest.mark.usefixtures("enable_custom_integrations", "socket_enabled")


@pytest.fixture(autouse=True)
def fast(monkeypatch):
    monkeypatch.setattr(scan, "REPLY_WAIT", 0.03)
    monkeypatch.setattr(
        "custom_components.soyal_access.hub.Hub.start_polling", lambda self: None
    )


@asynccontextmanager
async def bus(*stations, delay=0, noise=None, close=False):
    """Emulate a Gateway with the given stations and record every request."""
    requests = []

    async def accept(reader, writer):
        buffer = FrameBuffer()
        loop = asyncio.get_running_loop()
        with contextlib.suppress(ConnectionError):
            while chunk := await reader.read(4096):
                for frame in buffer.feed(chunk):
                    requests.append((frame.node, frame.code, frame.payload))
                    if close:
                        writer.close()
                        return
                    if frame.node == noise:
                        writer.write(b"\x7e\x01\xff\x00garbage")
                    elif frame.node in stations:
                        reply = Frame(0, 3, bytes([frame.node, 0, 0x10, 0, 0x18]))
                        loop.call_later(delay, writer.write, encode(reply))
        writer.close()

    async with await asyncio.start_server(accept, "127.0.0.1", 0) as server:
        yield server.sockets[0].getsockname()[1], requests


async def test_scan_only_reads_status(hass):
    async with bus(2, 9) as (port, requests):
        seen = []
        found = await scan.scan_stations("127.0.0.1", port, range(1, 17), seen.append)
    assert found == [2, 9]
    assert requests == [(node, 0x21, b"\x00\x00") for node in range(1, 17)]
    assert seen[-1] == 1


async def test_scan_accepts_late_replies_and_ignores_noise(hass):
    async with bus(4, 16, delay=0.04, noise=3) as (port, _):
        assert await scan.scan_stations("127.0.0.1", port, range(1, 17)) == [4, 16]


async def test_scan_reports_a_closed_connection(hass):
    async with bus(close=True) as (port, _):
        with pytest.raises(ConnectionError):
            await scan.scan_stations("127.0.0.1", port, range(1, 17))


async def start(hass, port, **data):
    flow = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    return await configure(hass, flow, {"host": "127.0.0.1", "port": port, **data})


async def configure(hass, flow, data):
    flow = await hass.config_entries.flow.async_configure(flow["flow_id"], data)
    if flow["type"] is FlowResultType.SHOW_PROGRESS:
        await hass.async_block_till_done()
        flow = await hass.config_entries.flow.async_configure(flow["flow_id"])
    return flow


async def test_flow_lists_found_stations(hass):
    async with bus(1, 7) as (port, _):
        await start(hass, port)  # abandoned, as when the page is reloaded
        flow = await start(hass, port)
        assert (flow["type"], flow["step_id"]) == (FlowResultType.FORM, "station")
        (selector,) = flow["data_schema"].schema.values()
        assert [o for o in selector.config["options"]] == ["1", "7"]
        flow = await configure(hass, flow, {"node_id": "7"})
        assert flow["type"] is FlowResultType.CREATE_ENTRY
        entry = flow["result"]
        assert entry.data == {"host": "127.0.0.1", "port": port, "node_id": 7}
        assert not hass.config_entries.flow.async_progress()
        await hass.async_block_till_done()
        await hass.config_entries.async_unload(entry.entry_id)


async def test_flow_searches_all_then_falls_back_to_manual(hass):
    async with bus() as (port, requests):
        flow = await start(hass, port)
        assert (flow["type"], flow["step_id"]) == (FlowResultType.MENU, "not_found")
        assert flow["menu_options"] == ["scan_all", "user"]
        flow = await configure(hass, flow, {"next_step_id": "scan_all"})
        assert flow["menu_options"] == ["user"]
        assert requests[-1][0] == 254
        flow = await configure(hass, flow, {"next_step_id": "user"})
        assert flow["step_id"] == "user"
        flow = await configure(
            hass, flow, {"host": "127.0.0.1", "port": port, "node_id": 3}
        )
        assert flow["type"] is FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        await hass.config_entries.async_unload(flow["result"].entry_id)


async def test_flow_reports_an_unreachable_gateway(hass, unused_tcp_port):
    flow = await start(hass, unused_tcp_port)
    assert (flow["type"], flow["step_id"]) == (FlowResultType.MENU, "cannot_connect")
    assert flow["menu_options"] == ["scan", "user"]
    flow = await configure(hass, flow, {"next_step_id": "scan"})
    assert flow["step_id"] == "cannot_connect"
