"""CPT1 controller codec. This module needs only the standard library."""

from struct import Struct

from .events import ACTIONS, EVENTS, RESET, WAIT, checked_id

HEADER = Struct("<4sBBBB")
MAX_STATES = 39


def encode(table) -> bytes:
    """Serialize rows in state-major, event-minor order with no padding."""
    count = len(table)
    if not 1 <= count <= MAX_STATES:
        raise ValueError("invalid CPT1 state count")
    payload = bytearray(HEADER.pack(b"CPT1", count, len(EVENTS), 0, 0))
    for row in table:
        if len(row) != len(EVENTS):
            raise ValueError("incorrect event count")
        for event, (nxt, action) in enumerate(row):
            pair = checked_id(nxt, count), checked_id(action, len(ACTIONS))
            if event == RESET and pair != (0, WAIT):
                raise ValueError("RESET must emit WAIT and return to state 0")
            payload.extend(pair)
    return bytes(payload)


def decode(data: bytes) -> list[list[tuple[int, int]]]:
    """Reject truncated, oversized, malformed and unsupported artifacts."""
    if len(data) < HEADER.size:
        raise ValueError("truncated CPT1 header")
    magic, states, width, start, flags = HEADER.unpack_from(data)
    if (magic, width, start, flags) != (b"CPT1", len(EVENTS), 0, 0):
        raise ValueError("unsupported CPT1 header")
    if not 1 <= states <= MAX_STATES or len(data) != HEADER.size + 2 * width * states:
        raise ValueError("invalid CPT1 state count or size")
    pairs = Struct("<BB").iter_unpack(memoryview(data)[HEADER.size:])
    table = [[next(pairs) for _ in range(width)] for _ in range(states)]
    encode(table)  # Validate every cell, including unreachable rows.
    return table
