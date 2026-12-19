"""Bounded replay of probe-labelled transitions, without access to true state."""
from collections import Counter, defaultdict
from random import Random

from .baselines import execute

ACCESS = [(), (0,), (1,), (2,), (3,), (0, 2), (0, 3), (1, 2), (1, 3)]
EXTENSIONS = [(i, x) for i in range(len(ACCESS)) for x in range(9)]
TREE = [edge for edge in EXTENSIONS if ACCESS[edge[0]] + (edge[1],) in ACCESS]
ARMS = ("plain", "uniform", "predictive", "targeted", "all_edges")


def probes():
    return ([bytes(p + (x,)) for p in ACCESS for x in (9, 10, 11)] +
            [bytes(ACCESS[i] + (x, q)) for i, x in EXTENSIONS for q in (9, 10)])


def vote(answers):
    return Counter(answers).most_common(1)[0][0]


class Proposals:
    def __init__(self, labels):
        if len(labels) != len(probes()) or any(y not in range(4) for y in labels):
            raise ValueError("expected one action for each probe")
        anchors = [tuple(labels[k:k + 3]) for k in range(0, 27, 3)]
        # Noisy teacher answers can collapse anchors or miss the anchor set.
        # Ties are always broken by access order, including for the initial ID.
        self.signatures = list(dict.fromkeys(a[:2] for a in anchors))
        self.state = [self.nearest(a[:2]) for a in anchors]
        self.outputs = []
        for s in range(len(self.signatures)):
            rows = [a for a, sid in zip(anchors, self.state) if sid == s]
            self.outputs.append(tuple(vote(column) for column in zip(*rows)))
        self.observed = {edge: tuple(labels[k:k+2])
                         for edge, k in zip(EXTENSIONS, range(27, len(labels), 2), strict=True)}

    def nearest(self, pair):
        return min(range(len(self.signatures)),
                   key=lambda s: sum(a != b for a, b in zip(self.signatures[s], pair)))

    def fit(self, edges, predictive=False):
        evidence = defaultdict(list)
        for i, x in edges:
            evidence[self.state[i], x].append(self.nearest(self.observed[i, x]))
        chosen = {edge: vote(v) for edge, v in evidence.items()}
        if predictive:
            # Initialize unseen cells from a constrained predictor of each next
            # elementary answer. Scores are empirical mistakes on fitted edges.
            for x in range(9):
                samples = [(self.signatures[s], self.signatures[d])
                           for (s, event), d in chosen.items() if x == event]
                preds = []
                for j in range(2):
                    def errors(c):
                        return sum((src[j] if c is None else c) != dst[j] for src, dst in samples)
                    preds.append(min([None, 0, 1, 2, 3], key=errors))
                for s, old in enumerate(self.signatures):
                    guess = tuple(a if c is None else c for a, c in zip(old, preds))
                    chosen.setdefault((s, x), self.nearest(guess))
        return [[(chosen.get((s, x), s), 0) for x in range(9)] +
                [(s, y) for y in outputs] + [(0, 0)] for s, outputs in enumerate(self.outputs)]

    def screen(self, rows, pool):
        # Replay actual access words, never enter a state by its privileged ID.
        bad = []
        for i, x in pool:
            for j, label in enumerate(self.observed[i, x]):
                w = bytes(ACCESS[i] + (x, 9 + j))
                pred = execute(rows, w)[-1]
                if pred != label:
                    bad.append((len(w), j, (i, x), list(w), pred, label))
        return bad


def select(bad, pool, n):
    """Shortest disagreements in this finite development pool, round-robin by probe."""
    result = []
    for length in sorted(set(b[0] for b in bad)):
        queues = [[b[2] for b in bad if b[0] == length and b[1] == slot] for slot in range(2)]
        while any(queues):
            for queue in queues:
                if queue:
                    edge = queue.pop(0)
                    if edge not in result:
                        result.append(edge)
    return (result + [e for e in pool if e not in result])[:n]


def extract(labels, seed, initial=12, budget=20):
    proposal = Proposals(labels)
    rng = Random(seed)
    order = [e for e in EXTENSIONS if e not in TREE]
    rng.shuffle(order)
    shared, pool = TREE + order[:initial], order[initial:]
    if initial < 0 or not 0 < budget <= len(pool):
        raise ValueError("invalid fit budget")
    initial_table = proposal.fit(shared)
    bad = proposal.screen(initial_table, pool)
    batches = {"plain": pool[:budget], "uniform": rng.choices(pool, k=budget),
               "predictive": pool[:budget], "targeted": select(bad, pool, budget),
               "all_edges": pool}
    tables = {name: proposal.fit(shared + batch, name == "predictive")
              for name, batch in batches.items()}
    log = {"charged_labels": len(labels), "labels": list(labels),
           "anchor_states": proposal.state, "signatures": proposal.signatures,
           "base": shared, "mismatches": sorted(bad), "replays": batches,
           "residual": {a: len(proposal.screen(rows, EXTENSIONS)) for a, rows in tables.items()}}
    return tables, log


def compress(rows, sizes=(6, 4)):
    """Greedy row merging against the fitted program, never against true labels."""
    from .witness import merge
    words = probes()
    targets = [execute(rows, w)[-1] for w in words]

    def cost(candidate):
        return sum(execute(candidate, w)[-1] != t for w, t in zip(words, targets))

    out = {}
    while len(rows) > min(sizes):
        rows = min((merge(rows, i, j) for i in range(len(rows))
                    for j in range(1, len(rows)) if i != j), key=cost)
        if len(rows) in sizes:
            out[len(rows)] = rows
    return out
