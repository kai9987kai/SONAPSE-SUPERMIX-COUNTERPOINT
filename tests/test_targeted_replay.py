"""The application adapter cannot replace V7 without explicit diagram trust."""
import unittest

from apex import replay as apex
from apex.campaign import bindings
from challenge.learn import probe_word
from frontier.campaign import answer
from prism import replay as prism
import targeted_replay


class PreservedReplay(unittest.TestCase):
    def test_old_paths_and_explicit_opt_in(self):
        seed = 8017
        for panel in apex.COMMON:
            key = bindings(seed,panel)
            def device(coord):
                s,e,j = coord
                return answer(probe_word((s,key[e]),j))
            args = answer,device,seed,[1,2,4,8]
            old = panel if panel in prism.COMMON else "cold"
            self.assertEqual(targeted_replay.fit(*args,panel),prism.fit(*args,old))
            if panel in ("ring","tile","paired"):
                self.assertEqual(targeted_replay.fit(*args,panel,trusted_layout=True),
                                 apex.fit(*args,panel))
            else:
                with self.assertRaises(ValueError):
                    targeted_replay.fit(*args,panel,trusted_layout=True)
        with self.assertRaises(ValueError):
            targeted_replay.fit(*args,"ring",trusted_layout="false")

    def test_single_policy_charges(self):
        def device(coord):
            s,e,j = coord
            return answer(probe_word((s,e),j))
        for trust in (False,True):
            models,log = targeted_replay.fit(answer,device,8005,[1,2],"tile",["targeted"],
                                             trusted_layout=trust)
            self.assertEqual(set(models),{1,2})
            self.assertEqual(set(log["arms"]),{"targeted"})
            self.assertEqual(len(log["common"]),72)
            self.assertEqual(len(log["arms"]["targeted"]["labels"]),4)
