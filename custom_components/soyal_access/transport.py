"""One TCP connection and one in-flight transaction per loaded config entry."""

import asyncio
import logging
from time import monotonic

from .protocol import (
    HEADER,
    NETWORK_STATUS_SIZE,
    Frame,
    ProtocolError,
    decode,
    encode,
)

# Payload byte 2 mirrors live I/O. The last payload byte also varies in
# captured ACKs (Node 01: 0x74; Node 02: 0x73). Match the remaining bytes.
_FIFO_STATUS_MASK = bytes.fromhex("FF FF 00 FF FF 00")
# Network controllers may answer ACK/NACK without a source and with extra data.
_NETWORK_ACKS = dict.fromkeys(range(4, 17), (4, 5))
_NETWORK_EVENT = 33


class NotSentError(ConnectionError):
    """The transaction was rejected before any socket write."""


_LOGGER = logging.getLogger(__name__)


class Transport:
    def __init__(self, host, port, timeout, link_changed, *, node_id):
        self._node_id = node_id
        self._query = encode(Frame(node_id, 0x21, b"\x00\x00"))
        self._fifo = encode(Frame(node_id, 0x25))
        self._fifo_delete = encode(Frame(node_id, 0x37))
        self._fifo_status = bytes([node_id]) + bytes.fromhex("34 00 00 18 00")
        self._controls = {
            code: encode(Frame(node_id, 0x21, bytes([code])))
            for code in (0x82, 0x83, 0x84)
        }
        # The vendor protocol names the port, 0 being the main door.
        self._network_controls = {
            code: encode(Frame(node_id, 0x21, bytes([code, 0])))
            for code in (0x82, 0x83, 0x84)
        }
        self._host = host
        self._port = port
        self._timeout = timeout
        self._link_changed = link_changed
        self._lifecycle = asyncio.Lock()
        self._receiver = None
        self._writer = None
        self.connected = False
        self.session_id = 0
        self.pending = None
        self.tainted = False
        self._expected = {9: (3,)}
        self._payload_masks = {}
        self.last_io = None
        # Known after the first status reply of a session.
        self.network_controller = None
        self._reported = False

    async def start(self):
        async with self._lifecycle:
            if self.connected or self.pending is not None:
                return
            await self._close_stream()
            try:
                async with asyncio.timeout(self._timeout):
                    reader, writer = await asyncio.open_connection(
                        self._host, self._port
                    )
            except OSError as err:
                _LOGGER.warning("Gateway TCP connection failed: %s", err)
                return
            self.session_id += 1
            self.tainted = False
            self.network_controller = None
            self._writer = writer
            self._receiver = asyncio.create_task(
                self._receive(reader, writer), name="soyal_access_tcp_rx"
            )
            self.connected = True
            self._link_changed()

    async def _receive(self, reader, writer):
        buffer = bytearray()
        try:
            while chunk := await reader.read(4096):
                pending = self.pending
                if pending is None or pending.done():
                    self.tainted = True
                    break
                buffer.extend(chunk)
                if buffer[0] != HEADER or (
                    len(buffer) >= 2 and buffer[1] not in self._expected
                ):
                    self._report(buffer)
                    raise ProtocolError("Unexpected SOYAL response header or length")
                if len(buffer) < 2 or len(buffer) < buffer[1] + 2:
                    continue
                frame = decode(buffer)
                codes = self._expected[buffer[1]]
                valid_code = (
                    frame.code not in (4, 5) if codes is None else frame.code in codes
                )
                if (
                    frame.node != 0
                    or not valid_code
                    or not self._valid_source(frame)
                    or (
                        buffer[1] in self._payload_masks
                        and not self._matches_payload_mask(
                            frame.payload, *self._payload_masks[buffer[1]]
                        )
                    )
                ):
                    self._report(buffer)
                    raise ProtocolError("Unexpected SOYAL response type or source")
                if buffer[1] == 9:
                    self.last_io = bytes(buffer)
                buffer.clear()
                pending.set_result((monotonic(), frame))
        except (OSError, ProtocolError) as err:
            self.tainted = True
            if self.pending is not None and not self.pending.done():
                self.pending.set_exception(err)
        finally:
            if self.pending is not None and not self.pending.done():
                self.tainted = True
                error = (
                    ProtocolError("Truncated SOYAL response")
                    if buffer
                    else ConnectionError("Gateway disconnected")
                )
                self.pending.set_exception(error)
            writer.close()
            self._set_disconnected()

    def _valid_source(self, frame):
        if self.network_controller and frame.code in (4, 5) and len(frame.payload) < 13:
            return True
        return bool(frame.payload) and frame.payload[0] == self._node_id

    def _report(self, buffer):
        """Show an unknown reply once, without card numbers or typed PINs."""
        if not self._reported:
            self._reported = True
            _LOGGER.warning(
                "Unsupported SOYAL reply from station %s (%s bytes): %s",
                self._node_id,
                len(buffer),
                bytes(buffer[:19]).hex(" ").upper(),
            )

    async def poll_node(self):
        expected = {9: (3,), 13: (3,), 5: (5,)}
        if self.network_controller is not None:
            del expected[9 if self.network_controller else 13]
        _, frame = await self._exchange(self._query, expected=expected)
        if frame.code != 3:
            return None
        self.network_controller = len(frame.payload) == NETWORK_STATUS_SIZE
        return frame

    async def control_node(self, action):
        if self.network_controller:
            _, frame = await self._exchange(
                self._network_controls[action],
                expected=_NETWORK_ACKS | {13: (3, 4, 5)},
            )
            return frame.code
        _, frame = await self._exchange(
            self._controls[action], expected={9: (3,), 5: (4, 5)}
        )
        return frame.code

    async def read_fifo_event(self):
        """Read the oldest FIFO event or a recognized empty/NACK response."""
        if self.network_controller:
            _, frame = await self._exchange(
                self._fifo, expected=_NETWORK_ACKS | {_NETWORK_EVENT: range(256)}
            )
            return frame
        _, frame = await self._exchange(
            self._fifo,
            expected={5: (4, 5), 10: (4, 5), 29: None},
            payload_masks={10: (self._fifo_status, _FIFO_STATUS_MASK)},
        )
        return frame

    async def delete_fifo_event(self):
        """Delete the FIFO head after its event has been committed locally."""
        if self.network_controller:
            _, frame = await self._exchange(self._fifo_delete, expected=_NETWORK_ACKS)
            return frame.code
        _, frame = await self._exchange(
            self._fifo_delete,
            expected={10: (4, 5)},
            payload_masks={10: (self._fifo_status, _FIFO_STATUS_MASK)},
        )
        return frame.code

    @staticmethod
    def _matches_payload_mask(payload, expected, mask):
        return len(payload) == len(expected) == len(mask) and all(
            actual & bits == value & bits
            for actual, value, bits in zip(payload, expected, mask, strict=True)
        )

    async def _exchange(self, packet, *, expected, payload_masks=None):
        if (
            not self.connected
            or self._writer is None
            or self._writer.is_closing()
            or self.tainted
            or self.pending is not None
        ):
            raise NotSentError("Gateway cannot accept a transaction")
        future = asyncio.get_running_loop().create_future()
        self._expected = expected
        self._payload_masks = payload_masks or {}
        self.pending = future
        started = monotonic()
        try:
            async with asyncio.timeout(self._timeout):
                self._writer.write(packet)
                await self._writer.drain()
                received, frame = await future
                if self.tainted:
                    raise ProtocolError("Unexpected data after the response")
                return received - started, frame
        except (TimeoutError, OSError, ProtocolError, asyncio.CancelledError):
            self.tainted = True
            self._link_changed()
            await self.close()
            raise
        finally:
            self.pending = None
            if not future.done():
                future.cancel()
            elif not future.cancelled():
                future.exception()

    def _set_disconnected(self):
        if self.connected:
            self.connected = False
            self._link_changed()

    async def _wait_closed(self, writer):
        try:
            async with asyncio.timeout(self._timeout):
                await writer.wait_closed()
        except OSError:
            writer.transport.abort()
        except asyncio.CancelledError:
            writer.transport.abort()
            raise

    async def close(self):
        async with self._lifecycle:
            await self._close_stream()

    async def _close_stream(self):
        if self._writer is None:
            return
        self._writer.close()
        self._receiver.cancel()
        await asyncio.gather(self._receiver, return_exceptions=True)
        if self.pending is not None and not self.pending.done():
            self.tainted = True
            self.pending.set_exception(ConnectionError("Gateway disconnected"))
        await self._wait_closed(self._writer)
        self._receiver = None
        self._writer = None
        self._set_disconnected()
