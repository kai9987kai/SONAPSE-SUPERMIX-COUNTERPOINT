"""The optional V9 plan is available only on a trusted connector contract."""
import unittest

from challenge.learn import probe_word
from delta import replay
from delta.campaign import answer, bindings
import targeted_replay


class GuardedReplay(unittest.TestCase):
    def test_explicit_request_and_charges(self):
        for panel in replay.STRUCTURED:
            if panel == "stress":
                continue
            calls = []
            key = bindings(9020,panel)
            def device(q):
                calls.append(q)
                s,e,j = q
                return answer(probe_word((s,key[e]),j))
            args = answer,device,9020,[1,2],panel,["targeted"]
            actual = targeted_replay.fit(*args,trusted_layout=True,guarded_edits=True)
            self.assertEqual(len(calls),4)
            self.assertEqual(actual,replay.fit(*args))

    def test_bad_contract_is_rejected_before_first_answer(self):
        for panel,trust,opt in (("pulse",False,True),("blackout",True,False),
                                ("rotary",False,False),("duplex",True,"yes"),
                                ("stress",True,True),("cold",True,True)):
            with self.assertRaises(ValueError):
                targeted_replay.fit(self.fail,self.fail,9007,[1],panel,trusted_layout=trust,
                                    guarded_edits=opt)
