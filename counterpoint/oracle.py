"""Exact deterministic Mealy machine with a dense ternary state ID."""

from .events import EVENTS, checked_id
from .world import tick

VALUES = (None, 0, 1)
STATES = tuple((a, b) for a in VALUES for b in VALUES)


def _transition(slots, event):
    updated, action = tick(slots, event)
    return STATES.index(updated), action


_TABLE = tuple(tuple(_transition(s, x) for x in range(len(EVENTS))) for s in STATES)


def step(state: int, event: int) -> tuple[int, int]:
    """Return (next state, emitted action). Initial state is 0."""
    return _TABLE[checked_id(state, len(STATES))][checked_id(event, len(EVENTS))]


def table() -> list[list[tuple[int, int]]]:
    """Return a fresh writable copy without exposing the live reference."""
    return [list(row) for row in _TABLE]
