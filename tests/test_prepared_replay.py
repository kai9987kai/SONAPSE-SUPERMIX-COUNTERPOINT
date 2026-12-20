"""V10 offline question plans. All test data comes from development."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from counterpoint.export import decode, encode
from counterpoint.io import ROOT, read, unpack
from horizon.campaign import translate
from prepared_replay import Plan, prepare

SAMPLE = ROOT/"examples/v10/prepared-pulse-11004.json"
HASH = "6ed241170a7a3d83ba7010394f857d1029984a51626cbc8a3d7596e925e2a098"
DEV = ROOT/"runs/v10-dev"


def sample():
    return Plan(SAMPLE.read_bytes(), HASH, 11004, "pulse", trusted_layout=True)


class PreparedReplay(unittest.TestCase):
    def test_pay_setup_once_and_ask_only_the_selected_path(self):
        log = unpack(DEV/"11004/labels.json.gz")["pulse"]
        setup = iter(log["common"])

        def anchor(word):
            expected, y = next(setup)
            self.assertEqual(list(word), expected)
            return y

        raw = prepare(anchor, 11004, "pulse", trusted_layout=True)
        self.assertIsNone(next(setup, None))
        self.assertEqual(raw, SAMPLE.read_bytes())
        plan = sample()
        self.assertEqual(list(plan.order), log["layout"])
        self.assertEqual(list(plan.setup), [y for _, y in log["common"]])
        arm = log["arms"]["targeted"]
        tables = (DEV/"tables.bin").read_bytes()
        ids = read(DEV/"ids.json")["pulse"]["11004"]
        paid = []
        for k in range(5):
            step = plan.step(paid)
            self.assertEqual(step.remaining,arm["remaining"][k])
            if k in (2,4):
                i = ids[str(k//2)]["targeted"]
                canonical = translate(decode(step.cpt1),log["bindings"])
                self.assertEqual(encode(canonical), tables[476*i:476*(i+1)])
            else:
                self.assertIsNone(step.cpt1)
            if k < 4:
                self.assertEqual(list(step.coordinate), arm["order"][k])
                self.assertEqual(list(step.word), arm["labels"][k][0])
                self.assertEqual(step.word[step.device_tick-1], step.coordinate[1])
                paid.append(arm["labels"][k][1])
            else:
                self.assertIsNone(step.coordinate)
        self.assertEqual(paid, [2,2,1,1])

    def test_no_device_reads_or_fallback_on_untrusted_input(self):
        with self.assertRaises(ValueError):
            prepare(self.fail,11004,"pulse")
        for p in ("stress","cold","unrecognized"):
            with self.assertRaises(ValueError):
                prepare(self.fail,11004,p,trusted_layout=True)
        for bad in (0, True, 1.5, 4):
            with self.assertRaises(ValueError):
                prepare(lambda word: bad,11004,"pulse",trusted_layout=True)
        with self.assertRaises(ValueError):
            prepare(lambda word: 1,11004,"pulse",trusted_layout=True)

    def test_receipt_and_diagram(self):
        raw = SAMPLE.read_bytes()
        for data, seed, panel, trust in ((raw+b" ",11004,"pulse",True),
                                         (raw,11004,"pulse",False),
                                         (raw,11004,"blackout",True),
                                         (raw,11005,"pulse",True),
                                         (raw,11004,"stress",True)):
            with self.assertRaises(ValueError):
                Plan(data,HASH,seed,panel,trusted_layout=trust)
        for attr, key, value in (("nodes","2",None), ("nodes","22",[[1,5,2],100,None]),
                                 ("nodes","2211",[[1,8,0],1,0]), ("tables",0,"invalid")):
            body = json.loads(raw)
            if value is None:
                del body[attr][key]
            else:
                body[attr][key] = value
            altered = json.dumps(body).encode()
            with self.assertRaises(ValueError):
                Plan(altered,sha256(altered).hexdigest(),11004,"pulse",trusted_layout=True)

    def test_resume_and_rejection(self):
        plan = sample()
        self.assertNotEqual(plan.step((1,1)).coordinate,plan.step((2,2)).coordinate)
        for invalid in ((3,), (2,1), (2,2,1,2), (2,2,1,1,1), (True,), ("2",)):
            with self.assertRaises(ValueError):
                plan.step(invalid)
        self.assertEqual(plan.step([2,2,1]),sample().step((2,2,1)))
        self.assertEqual(len(plan.step((2,2,1,1)).cpt1),476)

    def test_reader_without_site_packages(self):
        with TemporaryDirectory() as tmp:
            target = Path(tmp)/"demo.cpt"

            def cli(answers):
                return subprocess.run([sys.executable,"-B","-S","-m","prepared_replay",
                                       str(SAMPLE),"--sha256",HASH,"--panel","pulse","--seed","11004",
                                       "--trusted-layout","--answers",answers,"--out",str(target)],
                                      cwd=ROOT, capture_output=True, text=True)

            self.assertNotEqual(cli("2").returncode,0)
            self.assertFalse(target.exists())
            one = cli("22")
            self.assertEqual(one.returncode,0,one.stderr)
            self.assertEqual(json.loads(one.stdout)["next_coordinate"],[4,5,2])
            self.assertEqual(target.read_bytes(),sample().step((2,2)).cpt1)
            self.assertNotEqual(cli("2211").returncode,0)
            self.assertEqual(target.read_bytes(),sample().step((2,2)).cpt1)


if __name__ == "__main__":
    unittest.main()
