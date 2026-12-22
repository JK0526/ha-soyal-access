"""Find controller stations during setup, before any entry owns the Gateway."""

import asyncio
import contextlib
from collections.abc import Callable, Iterable

from .const import DEFAULT_TIMEOUT
from .protocol import (
    NETWORK_STATUS_SIZE,
    STATUS_SIZE,
    Frame,
    FrameBuffer,
    ProtocolError,
    encode,
)

REPLY_WAIT = 0.3


async def scan_stations(
    host: str,
    port: int,
    stations: Iterable[int],
    progress: Callable[[float], None] = lambda _: None,
) -> list[int]:
    """Ask each station for its status and return those that answered.

    Only the read-only 0x21 status query is sent, so no door can open. Uses its
    own connection and raises OSError if the Gateway cannot be reached.
    """
    stations = list(stations)
    async with asyncio.timeout(DEFAULT_TIMEOUT):
        reader, writer = await asyncio.open_connection(host, port)
    asked = set()
    found = set()
    buffer = FrameBuffer()

    async def receive():
        nonlocal buffer
        while chunk := await reader.read(4096):
            try:
                frames = buffer.feed(chunk)
            except ProtocolError:
                # Line noise or colliding replies: never guess a station.
                buffer = FrameBuffer()
                continue
            for frame in frames:
                # A late reply still names its own station.
                if (
                    frame.node == 0
                    and frame.code == 3
                    and len(frame.payload) in (STATUS_SIZE, NETWORK_STATUS_SIZE)
                    and frame.payload[0] in asked
                ):
                    found.add(frame.payload[0])
                    answered.set()
        raise ConnectionResetError("Gateway closed the connection")

    answered = asyncio.Event()
    receiver = asyncio.create_task(receive(), name="soyal_access_scan_rx")
    try:
        for index, station in enumerate(stations):
            answered.clear()
            asked.add(station)
            writer.write(encode(Frame(station, 0x21, b"\x00\x00")))
            await writer.drain()
            waiter = asyncio.create_task(answered.wait())
            try:
                await asyncio.wait(
                    (waiter, receiver),
                    timeout=REPLY_WAIT,
                    return_when=asyncio.FIRST_COMPLETED,
                )
            finally:
                waiter.cancel()
            if receiver.done():
                receiver.result()
            progress((index + 1) / len(stations))
        await asyncio.sleep(REPLY_WAIT)
        return sorted(found)
    finally:
        receiver.cancel()
        await asyncio.gather(receiver, return_exceptions=True)
        writer.close()
        with contextlib.suppress(OSError):
            async with asyncio.timeout(DEFAULT_TIMEOUT):
                await writer.wait_closed()
