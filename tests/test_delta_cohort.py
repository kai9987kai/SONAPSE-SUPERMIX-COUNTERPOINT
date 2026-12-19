"""Synthetic negative-key V9 tests. No registered run or acquisition inputs."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
import random
import unittest

from apex import cohort as previous
from challenge import domain as d, measure
from delta import cohort


def inspect(word):
    states, active, spent = [], [], []
    state = 0
    for j,event in enumerate(word):
        if event in (d.SWAP,d.FLIP_A):
            (active if d.STATES[state][0] else spent).append(j)
        state,_ = d.step(state,event)
        states.append(d.STATES[state])
    return states,active,spent


class DeltaCohort(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups = cohort.generate("locked",-95749,32)

    def test_reproduction_and_separation(self):
        state = random.getstate()
        seen = set()
        for split in ("development","validation","locked"):
            groups = cohort.generate(split,-95749,32)
            self.assertEqual(groups,cohort.generate(split,-95749,32))
            words = [bytes(w) for g in groups for w in g["words"]]
            self.assertTrue(seen.isdisjoint(words))
            old = previous.generate(split,-95749,32)
            self.assertTrue(set(words).isdisjoint(bytes(w) for g in old for w in g["words"]))
            info = cohort.audit(groups,split,32)
            json.dumps(info)
            cells = cohort.CELLS if split == "locked" else ("id","unknown")
            self.assertEqual(info["counts"],{cell:32 for cell in cells})
            self.assertEqual(info["episodes"],len(set(words)))
            self.assertEqual(info["ticks"],sum(map(len,words)))
            self.assertEqual(info["sha256"],sha256(b"".join(bytes([len(w)])+w for w in words)).hexdigest())
            seen.update(words)
        self.assertEqual(random.getstate(),state)
        for split,n in (("invalid",32),("validation",-32),("locked",33)):
            with self.assertRaises(ValueError):
                cohort.generate(split,-95749,n)

    def test_state_and_exposure(self):
        self.assertEqual(cohort.CELLS,previous.CELLS+cohort.PRIMARY)
        self.assertEqual(len(set(cohort.CELLS)),30)
        for cell in cohort.PRIMARY:
            axes = Counter()
            for i in range(64):
                g = cohort._draw(-658329,cell,i)
                x,y = g["words"]
                self.assertTrue(120 <= len(x) == len(y) <= 127)
                delay = g["delay"]
                self.assertEqual(x[-delay-1:],y[-delay-1:])
                self.assertEqual(x[-delay-1:-1],[d.IDLE]*delay)
                cue, = [j for j in range(len(x)) if x[j]!=y[j]]
                a,b = d.trace(x),d.trace(y)
                self.assertEqual(a[:-1],b[:-1])
                self.assertEqual(a[0],d.UNKNOWN)
                labels = sorted((a[-1],b[-1]))
                self.assertIn(labels,([1,3],[2,3]) if cell=="phantom" else ([1,2],))
                axes[delay,i//4%4,d.CANCEL in x,x[-1]==d.QUERY_XOR] += 1
                histories = []
                for w in (x,y):
                    states,active,spent = inspect(w)
                    histories.append(states)
                    self.assertGreaterEqual(min(len(active),len(spent)),12)
                    self.assertGreaterEqual(sum(w[j-1] in (d.SWAP,d.FLIP_A) for j in spent),12)
                    repertoire = ({d.FLIP_A},{d.SWAP},{d.SWAP,d.FLIP_A},{d.SWAP,d.FLIP_A})[i//4%4]
                    self.assertEqual(set(w).intersection((d.SWAP,d.FLIP_A)),repertoire)
                    self.assertEqual({w[j] for j in active},repertoire)
                    cancelled = sum(w[j-2:j]==[d.ARM,d.CANCEL] for j in spent)
                    if i//16%2:
                        self.assertGreaterEqual(cancelled,3)
                    else:
                        self.assertNotIn(d.CANCEL,w)
                left,right = histories
                self.assertEqual(left[:cue],right[:cue])
                self.assertTrue(all(u!=v for u,v in zip(left[cue:],right[cue:])))
                if cell in ("curtain","phantom"):
                    fill = len(x)-delay-3
                    for u,v in zip(left[cue:fill],right[cue:fill]):
                        self.assertEqual(u[1:].count(None),1)
                        self.assertEqual(v[1:].count(None),1)
                        self.assertEqual(u[1:].index(None)==v[1:].index(None),cell=="curtain")
                    self.assertTrue(set(a[:fill]) <= {d.UNKNOWN,d.WAIT})
                elif cell=="hinge":
                    self.assertEqual(cue,len(x)-delay-4)
                    self.assertEqual(left[cue][1:],right[cue][1:])
                    self.assertNotEqual(left[cue+1][1],right[cue+1][1])
                else:
                    self.assertEqual(x[cue-1],d.ARM)
                    self.assertEqual(left[cue+1][1],right[cue+1][1])
                    self.assertNotEqual(left[cue+2][1],right[cue+2][1])
                    self.assertEqual(left[cue+3][2],right[cue+3][2])
            self.assertEqual(len(axes),64)

    def test_tampering(self):
        for mutate in (
            lambda g: g.pop(),
            lambda g: g[-1].update(index=True),
            lambda g: g[-2].update(cell="hinge"),
            lambda g: g[-3]["words"].reverse(),
            lambda g: g[-4]["words"][0].pop(),
            lambda g: g[-5]["words"][1].__setitem__(3,15),
            lambda g: [w.__setitem__(-2,d.CANCEL) for w in g[-33]["words"]],
            lambda g: [w.__setitem__(0,d.ARM) for w in g[-65]["words"]],
            lambda g: g[-97]["words"].__setitem__(1,g[-97]["words"][0]),
        ):
            changed = deepcopy(self.groups)
            mutate(changed)
            with self.assertRaises(ValueError):
                cohort.audit(changed,"locked",32)

    def test_fast_scorer(self):
        self.assertIs(cohort.Batch,previous.Batch)
        fast, direct = cohort.Batch(self.groups),measure.Batch(self.groups)
        faulty = d.table()
        for row in faulty:
            row[d.CANCEL] = row[d.IDLE]
        for table in (d.table(),faulty):
            scores,cases = fast.score(table)
            self.assertEqual((scores,cases.tolist()),direct.score(table))
