"""Controllers with their own network port, using bytes captured from firmware 4.5."""

import asyncio
import contextlib
from contextlib import asynccontextmanager

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.soyal_access.const import DOMAIN
from custom_components.soyal_access.fifo import parse_event
from custom_components.soyal_access.protocol import (
    Frame,
    FrameBuffer,
    ProtocolError,
    decode,
    encode,
    is_unlocked,
)
from custom_components.soyal_access.scan import scan_stations
from tests.test_stage5 import eventually

pytestmark = pytest.mark.usefixtures("enable_custom_integrations", "socket_enabled")

LOCKED = bytes.fromhex("7E 0D 00 03 01 45 0F 91 10 10 00 00 00 26 2F")
UNLOCKED = bytes.fromhex("7E 0D 00 03 01 45 0F 90 10 10 00 00 00 27 2F")
ACK = encode(Frame(0, 4))
NACK = encode(Frame(0, 5))


def event(code, *, user=10, year=26, pin=b"\x00\x00\x04\xd2"):
    data = [1, 5, 30, 14, 3, 22, 12, year, 17, *user.to_bytes(2, "big")]
    return Frame(0, code, bytes(data).ljust(25, b"\x07") + pin)


class Controller:
    """Emulate the controller, including its event queue."""

    def __init__(self, ack=ACK, control=None):
        self.ack, self.control = ack, control
        self.unlocked = False
        self.queue = []
        self.controls = []
        self.connections = 0

    def reply(self, frame):
        if frame.code == 0x25:
            return encode(self.queue[0]) if self.queue else self.ack
        if frame.code == 0x37:
            self.queue.pop(0)
            return self.ack
        assert frame.code == 0x21
        if frame.payload != b"\x00\x00":
            self.controls.append(frame.payload)
            if self.control:
                return self.control
            self.unlocked = frame.payload[0] != 0x83
        return UNLOCKED if self.unlocked else LOCKED

    async def accept(self, reader, writer):
        self.connections += 1
        buffer = FrameBuffer()
        with contextlib.suppress(ConnectionError):
            while chunk := await reader.read(4096):
                for frame in buffer.feed(chunk):
                    writer.write(self.reply(frame))
        writer.close()


@asynccontextmanager
async def running(hass, controller, monkeypatch):
    monkeypatch.setattr("custom_components.soyal_access.hub.POLL_INTERVAL", 0.02)
    monkeypatch.setattr("custom_components.soyal_access.hub.FIFO_INTERVAL", 0.05)
    async with await asyncio.start_server(controller.accept, "127.0.0.1", 0) as server:
        entry = MockConfigEntry(
            domain=DOMAIN,
            data={
                "host": "127.0.0.1",
                "port": server.sockets[0].getsockname()[1],
                "node_id": 1,
                "timeout": 0.3,
            },
        )
        entry.add_to_hass(hass)
        assert await hass.config_entries.async_setup(entry.entry_id)
        try:
            await eventually(lambda: entry.runtime_data.can_pulse)
            yield entry.runtime_data
        finally:
            await hass.config_entries.async_unload(entry.entry_id)


def test_captured_status_replies():
    assert not is_unlocked(decode(LOCKED).payload)
    assert is_unlocked(decode(UNLOCKED).payload)


def test_captured_power_on_event_has_no_usable_clock():
    data = bytes.fromhex("01 00 00 0C 07 19 09 0A 11 00 00 00 00 10 00").ljust(
        29, b"\0"
    )
    parsed = parse_event(Frame(0, 0x18, data), 1)
    assert parsed["event_type"] == "unknown_event"
    assert parsed["event_time_local"] is None
    assert parsed["user_address"] == 65535


def test_typed_pin_is_never_kept():
    parsed = parse_event(event(0x01), 1)
    assert parsed["event_type"] == "invalid_user_pin"
    assert "04 D2" not in parsed["raw_frame_hex"]
    assert decode(bytes.fromhex(parsed["raw_frame_hex"])).payload[25:] == bytes(4)


@pytest.mark.parametrize(
    ("code", "kind", "user"),
    [
        (0x0A, "card_access", 10),
        (0x0B, "card_access", 10),
        (0x1C, "pin_access", 10),
        (0x10, "egress", 65535),
        (0x03, "unknown_event", 65535),
        (0x04, "unknown_event", 65535),
    ],
)
def test_events(code, kind, user):
    parsed = parse_event(event(code), 1)
    assert (parsed["event_type"], parsed["user_address"]) == (kind, user)
    assert parsed["event_time_local"] == "2026-12-22T14:30:05"
    with pytest.raises(ProtocolError):
        parse_event(event(code), 2)


@pytest.mark.parametrize(
    "ack",
    [ACK, encode(Frame(0, 4, b"\x01")), encode(Frame(0, 4, b"\xc1\x45\x0f\x91" * 2))],
)
async def test_status_control_and_events(hass, monkeypatch, ack):
    controller = Controller(ack)
    async with running(hass, controller, monkeypatch) as hub:
        assert hub.unlock_output is False
        await hub.pulse()
        assert controller.controls == [b"\x84\x00"]
        await eventually(lambda: hub.unlock_output is True)
        await hub.set_hold_open(True)
        await hub.set_hold_open(False)
        assert controller.controls[1:] == [b"\x82\x00", b"\x83\x00"]
        await eventually(lambda: hub.unlock_output is False)

        # Until the queue was seen empty, old events are stored but not announced.
        await eventually(lambda: hub._live_session == hub.transport.session_id)
        # Event codes 4 and 5 look like ACK/NACK but must not block the queue.
        controller.queue = [event(0x04), event(0x05), event(0x0B)]
        await eventually(lambda: not controller.queue)
        await eventually(
            lambda: (
                hub.fifo_storage.read_history(1)[1][0]["event_type"] == "card_access"
            )
        )
        assert controller.connections == 1
        entity_id = er.async_get(hass).async_get_entity_id(
            "event", DOMAIN, f"{hub.node_uid}:access_event"
        )
        await eventually(
            lambda: hass.states.get(entity_id).attributes["event_type"] == "card_access"
        )


async def test_rejected_control(hass, monkeypatch):
    async with running(hass, Controller(control=NACK), monkeypatch) as hub:
        with pytest.raises(HomeAssistantError, match="NACK"):
            await hub.pulse()


async def test_unknown_reply_is_reported_without_private_bytes(
    hass, monkeypatch, caplog
):
    unknown = encode(Frame(0, 7, b"\x01" + bytes(15) + b"\xab\xcd" * 6))
    async with running(hass, Controller(control=unknown), monkeypatch) as hub:
        with pytest.raises(HomeAssistantError, match="unconfirmed"):
            await hub.pulse()
    assert "Unsupported SOYAL reply from station 1" in caplog.text
    assert "AB CD" not in caplog.text


async def test_search_finds_a_network_controller(hass):
    async with await asyncio.start_server(
        Controller().accept, "127.0.0.1", 0
    ) as server:
        port = server.sockets[0].getsockname()[1]
        assert await scan_stations("127.0.0.1", port, range(1, 3)) == [1]
