"""Deterministic controls. They receive one decoded observation at a time."""
from collections import defaultdict, Counter
from random import Random
from .benchmark import trace


def rule(word):
    registers = [None, None]
    result = bytearray()
    for e in word:
        y = 0
        if e < 4:
            registers[e // 2] = e % 2
        elif e == 12:
            registers = [None, None]
        elif e in (9, 10):
            x = registers[e - 9]
            y = 3 if x is None else x + 1
        elif e == 11:
            a, b = registers
            y = 3 if None in registers else 1 + (a ^ b)
        result.append(y)
    return bytes(result)


def rolling(word, k=4):
    return bytes(rule(word[max(0, i-k+1):i+1])[-1] for i in range(len(word)))


def fit_lookup(words, k=4, shuffle=False, seed=0):
    examples = [(w[max(0, i-k+1):i+1], y) for w in words for i, y in enumerate(trace(w))
                if w[i] in (9, 10, 11)]
    labels = [y for _, y in examples]
    if shuffle:
        Random(seed).shuffle(labels)
    counts = defaultdict(Counter)
    for (key, _), y in zip(examples, labels):
        counts[key][y] += 1
    return {key: count.most_common(1)[0][0] for key, count in counts.items()}


def lookup(word, lut, k):
    return bytes(lut.get(word[max(0, i-k+1):i+1], 3) if e in (9, 10, 11) else 0
                 for i, e in enumerate(word))


def execute(rows, word):
    state = 0
    result = bytearray()
    for event in word:
        state, y = rows[state][event]
        result.append(y)
    return bytes(result)
