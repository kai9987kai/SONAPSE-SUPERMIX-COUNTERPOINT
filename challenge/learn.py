"""Learn Mealy tables from terminal labels only. No reference or test imports."""
from collections import Counter
from functools import lru_cache
from random import Random

# Access order is a spanning prefix tree, not the simulator's state ordering.
CLEAN = [(), (0,), (1,), (2,), (3,), (0, 2), (0, 3), (1, 2), (1, 3)]
ACCESS = CLEAN + [p + (4,) for p in CLEAN]
PROBES = ((9,), (10,), (0, 7, 9))
TREE = {(ACCESS.index(p[:-1]), p[-1]): i for i, p in enumerate(ACCESS) if p}
ARMS = ("targeted", "predictive", "shortest", "adaptive", "coverage", "original",
        "uniform", "plain")
EDGES = [(s, e) for s in range(len(ACCESS)) for e in range(9)]


def probe_word(edge, j):
    return ACCESS[edge[0]] + (edge[1],) + PROBES[j]


@lru_cache(None)
def hypotheses(signatures, j, family):
    """Enumerate distinct predictions over all access words, simplest first."""
    src = tuple(zip(*signatures))
    if family == "identity":
        return (src[j],)
    values = sorted(set(src[j]))
    base = [src[j]] + [(v,) * len(signatures) for v in values]
    if family == "original":
        return tuple(base)
    # Learn which channel governs the condition, and the two response rules.
    for col in src:
        if set(col) <= set(values):
            base.append(col)
            base.append(tuple({1: 2, 2: 1, 3: 3}[x] for x in col))
    result = dict.fromkeys(base)
    for guard in src:
        for threshold in sorted(set(guard)):
            for on in base:
                for off in base:
                    if on != off:
                        result[tuple(a if x == threshold else b
                                     for a, b, x in zip(on, off, guard))] = None
    return tuple(result)


@lru_cache(maxsize=8192)
def estimate(signatures, j, family, samples):
    """Minimum training error and disagreement of *distinct* tied hypotheses."""
    rules = hypotheses(signatures, j, family)
    loss = [sum(rule[i] != y for i, y in samples) for rule in rules]
    best = min(loss)
    tied = [rule for rule, cost in zip(rules, loss) if cost == best]
    pred = list(tied[0])
    for i, y in samples:
        pred[i] = y  # Recorded answers override completion.
    gini = []
    for column in zip(*tied):
        n = len(column)
        gini.append(1 - sum(c*c for c in Counter(column).values()) / (n*n))
    return tuple(pred), tuple(gini)


def predict(signatures, evidence, family="conditional"):
    out = {}
    for e in range(9):
        estimates = []
        for j in range(3):
            samples = tuple((s, evidence[s, e][j]) for s in range(len(ACCESS))
                            if (s, e) in evidence and j in evidence[s, e])
            estimates.append(estimate(signatures, j, family, samples))
        for s in range(len(ACCESS)):
            out[s, e] = (tuple(p[s] for p, _ in estimates), tuple(g[s] for _, g in estimates))
    return out


def compile_rows(signatures, actions, proposals):
    ids = {key: i for i, key in enumerate(signatures)}
    if len(ids) != len(ACCESS):
        raise ValueError("access histories were not separated")
    return [[(ids[proposals[i, e][0]], 0) for e in range(9)] +
            [(i, y) for y in actions[i]] + [(0, 0)] for i in range(len(ACCESS))]


def plan(seed):
    rng = Random(seed)
    base, pool, screen = [], [], {}
    for e in range(9):
        choices = [edge for edge in EDGES if edge[1] == e and edge not in TREE]
        rng.shuffle(choices)
        base.append(choices[0])
        for edge in choices[1:7]:
            screen[edge] = rng.randrange(3)
            pool.append(edge)
    rng.shuffle(pool)
    return base, pool, screen


def learn(answer, seed, budgets):
    """One nested acquisition path per method. answer(word) only returns a terminal action."""
    base, pool, screen = plan(seed)
    common = []

    def ask(word, ledger):
        value = answer(word)
        if value not in (1, 2, 3):
            raise ValueError("invalid answer")
        ledger.append([list(word), value])
        return value

    labels = [[ask(p + q, common) for q in (*PROBES, (11,))] for p in ACCESS]
    signatures = tuple(tuple(row[:3]) for row in labels)
    actions = [(a, b, xor) for a, b, _, xor in labels]
    initial = {edge: dict(enumerate(signatures[target])) for edge, target in TREE.items()}
    for edge in base:
        initial[edge] = {j: ask(probe_word(edge, j), common) for j in range(3)}
    prior = predict(signatures, initial)
    evidence = dict(initial)
    residual = {}
    for edge in pool:
        j = screen[edge]
        y = ask(probe_word(edge, j), common)
        evidence[edge] = {j: y}
        if y != prior[edge][0][j]:
            residual[edge] = [list(probe_word(edge, j)), prior[edge][0][j], y]

    if not budgets or min(budgets) < 1 or max(budgets) > len(pool):
        raise ValueError("budget outside screened pool")
    artifacts = {b: {} for b in budgets}
    receipt = {"common": common, "base": base, "screen": [[*e, screen[e]] for e in pool],
               "residual": [[*edge, *v] for edge, v in residual.items()], "arms": {}}
    for arm in ARMS:
        ledger, order = [], []
        seen = dict(evidence)
        remaining = sorted(pool) if arm == "plain" else pool[:]
        family = {"plain": "identity", "uniform": "identity", "original": "original"}.get(
            arm, "conditional")
        for count in range(1, max(budgets)+1):
            if arm in ("adaptive", "targeted"):
                model = predict(signatures, seen)

                def priority(edge):
                    uncertainty = sum(g for j, g in enumerate(model[edge][1]) if j != screen[edge])
                    return (int(arm == "targeted" and edge in residual), round(uncertainty, 12),
                            -len(probe_word(edge, screen[edge])))
                edge = max(remaining, key=priority)
            elif arm == "shortest":
                edge = min(remaining, key=lambda e: (e not in residual,
                           len(residual[e][0]) if e in residual else 0))
            elif arm == "coverage":
                usage = Counter(x for _, x in order)
                edge = min(remaining, key=lambda e: usage[e[1]])
            else:
                edge = remaining[0]
            order.append(edge)
            remaining.remove(edge)
            seen[edge] = {j: seen[edge][j] if j == screen[edge]
                          else ask(probe_word(edge, j), ledger) for j in range(3)}
            if count in budgets:
                artifacts[count][arm] = compile_rows(signatures, actions,
                                                     predict(signatures, seen, family))
        receipt["arms"][arm] = {"order": order, "labels": ledger}
    return artifacts, receipt
