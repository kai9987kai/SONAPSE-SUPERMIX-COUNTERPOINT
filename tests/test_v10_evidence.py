"""V10 post-run checks. Never create or update a campaign or its reports."""
from collections import Counter
import csv
import unittest

from counterpoint.io import ROOT, read, unpack
from tools.balance_cost import DEV, measure
from tools.balance_mounts import add, values
from tools.balance_overlap import compare, paths


class Evidence(unittest.TestCase):
    def test_hypotheses_keep_losses_and_ties(self):
        a,b = Counter(),Counter()
        add(a,-3,1,0)
        add(a,0,0,0)
        add(b,1,2,1)
        b.update(a)
        summary = values(b)
        self.assertEqual(summary["gain"],-2/3)
        self.assertEqual(summary["branches"],3)
        self.assertEqual(summary["exact_repairs"],1)
        self.assertEqual(summary["opposite_sign"],1)
        self.assertEqual(summary["net_practice_change"],1)
        self.assertEqual([summary[k] for k in ("wins","ties","losses")],[1]*3)

    def test_seed_pairing_and_length_checks(self):
        # The same marginal tallies can describe disjoint winning seeds.
        x = [1, 0, 0, -1]
        self.assertEqual(paths([x, x]), {"LL": 1, "TT": 2, "WW": 1})
        self.assertEqual(paths([x, x[::-1]]), {"LW": 1, "TT": 2, "WL": 1})
        with self.assertRaises(ValueError):
            paths([x, x[:-1]])
        row = dict(per_seed=x, wins=1, ties=2, losses=1, gain=0)
        costs = [(3,4), (4,4), (5,5), (4,4)]
        groups = compare(row, costs)
        self.assertEqual(groups["equal"], dict(seeds=3, gain=-1/3, wins=0, ties=2, losses=1))
        self.assertIsNone(groups["longer"]["gain"])
        with self.assertRaises(ValueError):
            compare(row, costs[1:])
        with self.assertRaisesRegex(ValueError,"disagree"):
            compare(dict(row, losses=0), costs)

    @unittest.skipUnless((ROOT/"docs/v10/overlap.json").exists(),"requires the V10 overlap report")
    def test_paired_paths_across_budgets_and_suites(self):
        data = read(ROOT/"docs/v10/overlap.json")
        gains = {}
        for suite, name in (("two-jobs","contrast"), ("replication","replication-contrast")):
            sealed = read(ROOT/f"runs/v10/{name}.json")
            for panel, group in data["suites"][suite].items():
                for budget in ("1","2"):
                    ref = sealed[panel][budget]["local"]
                    rows = list(group["by_input_length"][budget].values())
                    self.assertEqual(sum(x["seeds"] for x in rows), data["seeds"])
                    for field in ("wins","ties","losses"):
                        self.assertEqual(sum(x[field] for x in rows), ref[field])
                    self.assertAlmostEqual(sum(x["seeds"]*(x["gain"] or 0) for x in rows),
                                           data["seeds"]*ref["gain"])
                    gains[panel+" "+suite+" "+budget] = ref["per_seed"]
        # Reassemble all eight columns in the advertised order.
        joint = Counter()
        for i in range(data["seeds"]):
            diffs = [gains[key][i] for key in data["all_eight_order"]]
            joint["".join("W" if d>0 else "L" if d<0 else "T" for d in diffs)] += 1
        self.assertEqual(dict(joint),data["all_eight"])
        for p, part in (("pulse",slice(4)),("blackout",slice(4,8))):
            grouped = Counter()
            for k,n in joint.items():
                grouped[k[part]] += n
            self.assertEqual(dict(grouped),data["both_suites"][p])

    def test_standalone_timing_checks_the_transcript(self):
        p = "pulse"
        log = unpack(DEV/"11001/labels.json.gz")[p]
        tables = (DEV/"tables.bin").read_bytes()
        k = read(DEV/"ids.json")[p]["11001"]["1"]["local"]
        expected = tables[k*476:(k+1)*476]
        wall,_ = measure(log,11001,p,"local",1,expected)
        self.assertGreater(wall,0)
        with self.assertRaisesRegex(ValueError,"deployment"):
            measure(log,11001,p,"local",1,b"not the table")
        log["arms"]["local"]["order"][0][0] = -1
        with self.assertRaisesRegex(ValueError,"purchase"):
            measure(log,11001,p,"local",1,expected)

    @staticmethod
    def rows(name):
        with (ROOT/"docs/v10"/name).open(encoding="utf-8",newline="") as f:
            return list(csv.DictReader(f))

    @unittest.skipUnless((ROOT/"docs/v10/jobs.csv").exists(),"requires the V10 job report")
    def test_job_accounting(self):
        curve = {(r["panel"],r["budget"],r["method"]):r for r in self.rows("curve.csv")}
        jobs = self.rows("jobs.csv")
        self.assertEqual(len(jobs),len(curve))
        for row in jobs:
            match = curve.pop((row["panel"],row["budget"],row["policy"]))
            self.assertEqual(match["clean_pairs"],row["both_clean"])
            self.assertEqual(match["seed_pair_count"],row["pairs"])
            self.assertAlmostEqual(float(row["second_rate"])-float(row["both_rate"]),
                                   float(row["penalty"]))
            self.assertEqual(int(row["only_first_failed"])+int(row["both_clean"]),
                             int(row["second_clean"]))
            self.assertEqual(int(row["only_second_failed"])+int(row["both_clean"]),
                             int(row["first_clean"]))

    @unittest.skipUnless((ROOT/"docs/v10/guarded.csv").exists(),"requires the V9 comparison")
    def test_same_devices_across_reports(self):
        def key(r):
            return (r["suite"],r["panel"],r["budget"])
        results = {(key(r),r["peer"]):r for r in self.rows("consistency.csv")}
        older = {key(r):r for r in self.rows("guarded.csv")}
        self.assertEqual(len(older),60)
        self.assertEqual(len(results),360)
        self.assertEqual({k for k,peer in results},set(older))
        self.assertEqual({k[0] for k in older},{"two-jobs","replication"})
        for k,row in older.items():
            local = results[k,"local"]
            previous = results[k,"guarded"]
            self.assertEqual(row["guarded"],previous["control"])
            self.assertEqual(row["local"],local["control"])
            self.assertEqual(row["v10_gain"],local["gain"])
            self.assertEqual(row["v10_consistent"],local["consistent"])
            self.assertEqual(float(row["guarded_gain"]),float(local["gain"])-float(previous["gain"]))
            self.assertEqual(sum(int(row[x]) for x in ("wins","ties","losses")),4096)
        self.assertTrue(all(key(r) in older for r in self.rows("mounts.csv")))

    @unittest.skipUnless((ROOT/"docs/v10/mounts.csv").exists(),"requires the mount sensitivity report")
    def test_sensitivity_totals(self):
        rows = self.rows("mounts.csv")
        self.assertEqual(len(rows),7*2*2*97)
        for total in (r for r in rows if r["order"]=="all"):
            sample = [r for r in rows if r["order"]!="all" and
                      all(r[k]==total[k] for k in ("panel","budget","suite"))]
            self.assertEqual(len(set((r["order"],r["truth"]) for r in sample)),96)
            self.assertEqual(len(set(r["truth"] for r in sample)),24)
            self.assertEqual(int(total["branches"]),4*int(total["sampled_seeds"]))
            for col in ("branches","wins","ties","losses","sampled_seeds","opposite_sign","exact_repairs"):
                self.assertEqual(sum(int(r[col]) for r in sample),int(total[col]))
            for col in ("gain","net_practice_change"):
                self.assertAlmostEqual(sum(int(r["branches"])*float(r[col]) for r in sample),
                                       int(total["branches"])*float(total[col]))
