"""Integration checks for the opt-in adapter against sealed pilot data."""
import gzip
import json
from unittest import TestCase

import targeted_replay
from counterpoint.io import ROOT
from tools.pooled_adapter import ALIASES, RECORD, confirm


class ConnectedPooled(TestCase):
    @classmethod
    def setUpClass(cls):
        run = ROOT/"runs/pooled-dev"
        cls.setup = json.loads((run/"setup.json").read_bytes())
        cls.tables = (run/"tables.bin").read_bytes()
        cls.width = RECORD.size*len(ALIASES)
        cls.raw = gzip.decompress((run/"answers/31001.bin.gz").read_bytes())

    def test_all_trials_and_reordered_subset(self):
        for i,panel in enumerate(("pulse","blackout")):
            seed = 31001+i
            start = (2*i+i)*self.width
            records = self.raw[start:start+self.width]
            args = (seed,panel,records,self.setup,self.tables)
            both = confirm(*args)
            self.assertEqual(len(both),14)
            self.assertEqual(confirm(*args,(1,),("targeted",)),both[:1])
            self.assertEqual(confirm(*args,(2,),("guarded","inspected","targeted")),
                             bytearray((both[7],both[3],both[1])))

    def test_different_request_or_table_fails(self):
        row = bytearray(self.raw[:self.width])
        row[0] ^= 1
        with self.assertRaisesRegex(ValueError,"charged question"):
            confirm(31001,"pulse",row,self.setup,self.tables)
        row[0] ^= 1
        with self.assertRaisesRegex(ValueError,"deployed bytes"):
            confirm(31001,"pulse",row,self.setup,bytes(len(self.tables)))

    def test_reject_setup_before_buying(self):
        answers = [y for _,y in self.setup]
        answers[-1] = (answers[-1]+1)%3
        stream = iter(answers)
        with self.assertRaisesRegex(ValueError,"registered setup"):
            targeted_replay.fit(lambda word:next(stream),self.fail,31001,(1,),"pulse",
                                workload="pooled",trusted_layout=True)
        self.assertIsNone(next(stream,None))

    def test_bad_configuration_never_contacts_device(self):
        options = dict(seed=31001,budgets=(1,2),panel="pulse",trusted_layout=True,workload="pooled")
        for wrong in (dict(trusted_layout=False),dict(trusted_layout=1),dict(panel="rotary"),
                      dict(panel="cold"),dict(seed=True),dict(budgets=[True]),dict(budgets=[]),
                      dict(budgets=(1,4)),dict(arms=[]),dict(arms=["targeted","targeted"]),
                      dict(arms=["unknown"]),dict(balanced=True),dict(guarded_edits=True)):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                targeted_replay.fit(self.fail,self.fail,**(options|wrong))
