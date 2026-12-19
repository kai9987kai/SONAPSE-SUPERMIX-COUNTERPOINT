"""Visible-token task semantics on two slots. None denotes an unset bit."""

from . import events as e

Slots = tuple[int | None, int | None]
EMPTY: Slots = (None, None)


def tick(slots: Slots, event: int) -> tuple[Slots, int]:
    """One input, one output. Queries read and preserve the current slots."""
    event = e.checked_id(event, len(e.EVENTS))
    a, b = slots
    if event in (e.SET_A0, e.SET_A1):
        return (event - e.SET_A0, b), e.WAIT
    if event in (e.SET_B0, e.SET_B1):
        return (a, event - e.SET_B0), e.WAIT
    if event == e.RESET:
        return EMPTY, e.WAIT
    if event == e.QUERY_A:
        value = a
    elif event == e.QUERY_B:
        value = b
    elif event == e.QUERY_XOR:
        value = None if a is None or b is None else a ^ b
    else:  # Drafts and distractors never commit a write.
        return slots, e.WAIT
    return slots, e.UNKNOWN if value is None else (e.LEFT, e.RIGHT)[value]
