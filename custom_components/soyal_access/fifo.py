"""Parsing helpers for the observed SOYAL FIFO event format."""

from datetime import datetime

from .protocol import Frame, ProtocolError, encode

EVENT_SIZE = 25
NETWORK_EVENT_SIZE = 29

EVENT_TYPES = {
    0x01: "invalid_user_pin",
    0x0B: "card_access",
    0x10: "egress",
    0x1C: "pin_access",
}


# Card and PIN together. Only documented for network controllers.
NETWORK_EVENT_TYPES = {**EVENT_TYPES, 0x0A: "card_access"}
NO_USER = 65535


def is_event(frame: Frame) -> bool:
    """Tell an event from an ACK/NACK. Event codes can also be 4 or 5."""
    return len(frame.payload) >= EVENT_SIZE


def parse_event(frame: Frame, node_id: int) -> dict:
    """Return the confirmed fields from a 31-byte or 35-byte FIFO event."""
    data = frame.payload
    network = len(data) == NETWORK_EVENT_SIZE
    if (
        frame.node != 0
        or len(data) not in (EVENT_SIZE, NETWORK_EVENT_SIZE)
        or data[0] != node_id
        or (frame.code in (4, 5) and not network)
    ):
        raise ProtocolError("Unexpected FIFO event format")
    if network:
        # The last four bytes can hold the PIN that was typed: never store it.
        data = bytes(data[:EVENT_SIZE]) + bytes(4)
        frame = Frame(frame.node, frame.code, data)

    second, minute, hour, _, day, month, year = data[1:8]
    try:
        if year > 99:
            raise ValueError("RTC year outside the supported range")
        event_time = datetime(2000 + year, month, day, hour, minute, second)
        if network and year < 20:
            raise ValueError("RTC was never set")
    except ValueError:
        event_time = None

    event_type = (NETWORK_EVENT_TYPES if network else EVENT_TYPES).get(
        frame.code, "unknown_event"
    )
    user_address = int.from_bytes(data[9:11], "big")
    if network and event_type not in ("card_access", "pin_access"):
        # These bytes are part of the card number or unused for other events.
        user_address = NO_USER

    return {
        "event_code": frame.code,
        "event_type": event_type,
        "node_id": data[0],
        "event_time_local": event_time.isoformat() if event_time else None,
        "port": data[8],
        "user_address": user_address,
        "raw_frame_hex": encode(frame).hex(" ").upper(),
    }
