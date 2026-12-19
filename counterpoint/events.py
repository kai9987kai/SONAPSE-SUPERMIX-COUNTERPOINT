"""COUNTERPOINT v1 wire vocabulary. Indices are stable unsigned bytes."""

from operator import index

EVENTS = (
    "SET_A0", "SET_A1", "SET_B0", "SET_B1",
    "DRAFT_A0", "DRAFT_A1", "DRAFT_B0", "DRAFT_B1",
    "DISTRACTOR", "QUERY_A", "QUERY_B", "QUERY_XOR", "RESET",
)
ACTIONS = ("WAIT", "LEFT", "RIGHT", "UNKNOWN")
(
    SET_A0, SET_A1, SET_B0, SET_B1,
    DRAFT_A0, DRAFT_A1, DRAFT_B0, DRAFT_B1,
    DISTRACTOR, QUERY_A, QUERY_B, QUERY_XOR, RESET,
) = range(len(EVENTS))
WAIT, LEFT, RIGHT, UNKNOWN = range(len(ACTIONS))


def checked_id(value, count: int) -> int:
    """Accept integer indices, including NumPy integers, never negative indexing."""
    try:
        n = index(value)
    except TypeError:
        raise ValueError("expected an integer ID") from None
    if isinstance(value, bool) or not 0 <= n < count:
        raise ValueError(f"expected an ID in 0..{count - 1}")
    return n
