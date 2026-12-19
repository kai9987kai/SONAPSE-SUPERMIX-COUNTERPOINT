"""Pending edits. Its event bytes have a different meaning from v1."""
from itertools import product
from operator import index

EVENTS = (
    "SET_A0", "SET_A1", "SET_B0", "SET_B1", "ARM", "CANCEL", "SWAP",
    "FLIP_A", "IDLE", "QUERY_A", "QUERY_B", "QUERY_XOR", "RESET",
)
ACTIONS = ("WAIT", "LEFT", "RIGHT", "UNKNOWN")
(SET_A0, SET_A1, SET_B0, SET_B1, ARM, CANCEL, SWAP, FLIP_A, IDLE,
 QUERY_A, QUERY_B, QUERY_XOR, RESET) = range(len(EVENTS))
WAIT, LEFT, RIGHT, UNKNOWN = range(len(ACTIONS))
STATES = tuple(product((False, True), (None, 0, 1), (None, 0, 1)))


def _cell(flag, a, b, event):
    if event in (SET_A0, SET_A1):
        a = event - SET_A0
    elif event in (SET_B0, SET_B1):
        b = event - SET_B0
    elif event in (ARM, CANCEL):
        flag = event == ARM
    elif event in (SWAP, FLIP_A):
        if flag and event == SWAP:
            a, b = b, a
        elif flag and a is not None:
            a ^= 1
        flag = False
    elif event == RESET:
        return 0, WAIT
    state = STATES.index((flag, a, b))
    if event in (QUERY_A, QUERY_B, QUERY_XOR):
        parity = None if a is None or b is None else a ^ b
        bit = (a, b, parity)[event - QUERY_A]
        return state, UNKNOWN if bit is None else (LEFT, RIGHT)[bit]
    return state, WAIT


_ROWS = tuple(tuple(_cell(*state, x) for x in range(len(EVENTS))) for state in STATES)


def _id(x, limit):
    try:
        n = index(x)
    except TypeError:
        raise ValueError("expected an integer ID") from None
    if isinstance(x, bool) or not 0 <= n < limit:
        raise ValueError("invalid pending-edit ID")
    return n


def step(state, event):
    return _ROWS[_id(state, len(STATES))][_id(event, len(EVENTS))]


def table():
    return [list(row) for row in _ROWS]


def trace(word):
    state = 0
    actions = bytearray()
    for x in word:
        state, y = step(state, x)
        actions.append(y)
    return bytes(actions)
