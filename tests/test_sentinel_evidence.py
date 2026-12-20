"""V11 evidence tools use the development sample exclusively in tests."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from counterpoint.io import ROOT, digest, read, unpack
from sentinel import practice
from tools.audit_sentinel import ARMS, BUDGETS, COMMON, SUITES, collect
from tools.report_sentinel import absolute, comparisons, costs, overlap, failures
from tools.sentinel_case import extract, transcript
from tools.sentinel_parts import inspection_records
from tools.sentinel_robustness import outcomes, profiles, paired, slices
from tools.verify_v2 import decode

DEV = ROOT/"runs/v11-dev"


class Export(unittest.TestCase):
    def test_both_sides_with_16_bit_offsets_and_costed_probes(self):
        with TemporaryDirectory() as parent:
            for side,number,good,bad,tick in (
                    ("win",8803,"targeted","guarded",125),("loss",8802,"guarded","targeted",130)):
                out = Path(parent)/side
                info = extract(DEV,out,27007,outcome=side)
                self.assertEqual(info["pair"],number)
                self.assertGreater(info["ticks"],256)
                self.assertEqual(info["first_error_tick"],{good:None,bad:tick})
                payload = read(out/"pair.json")
                self.assertEqual(payload["receipt"],digest(DEV/"receipt.json"))
                self.assertEqual(payload["tick"],tick-1)
                self.assertEqual(payload["seed"],"27007")
                for name,code in payload["tables"].items():
                    self.assertEqual(len(code),476)
                    self.assertEqual((out/(name+".cpt")).read_bytes(),bytes(code))
                with (out/"trace.csv").open() as f:
                    actions = list(csv.DictReader(f))
                self.assertEqual(len(actions),2*info["ticks"])
                self.assertEqual(min(int(x["tick"]) for x in actions if x[bad+"_correct"]=="0"),tick)
                self.assertEqual({x[good+"_correct"] for x in actions},{"1"})
                with (out/"questions.csv").open() as f:
                    calls = list(csv.DictReader(f))
                self.assertEqual(len(calls),148)
                self.assertEqual(sum(x["phase"]=="replay" for x in calls),4)
                for name,pin in info["sha256"].items():
                    self.assertEqual(pin,digest(out/name))

    def test_global_index_and_standard_alias(self):
        with TemporaryDirectory() as parent:
            out = Path(parent)/"result"
            a = extract(DEV,out,27058,budget=2,suite="double",peer="inspected",number=7681)
            self.assertEqual(a["candidate"],"standard")
            self.assertEqual(a["peer"],"targeted")
            self.assertEqual(a["first_error_tick"],{"standard":None,"targeted":244})
            payload = read(out/"pair.json")
            self.assertEqual(payload["peer"],"inspected")
            self.assertEqual(bytes(payload["tables"]["targeted"]),(out/"standard.cpt").read_bytes())
            self.assertEqual(bytes(payload["tables"]["inspected"]),(out/"targeted.cpt").read_bytes())
            with self.assertRaises(ValueError):
                extract(DEV,out,27058,budget=2)

    def test_rejections_and_ordinal(self):
        with TemporaryDirectory() as parent:
            path = Path(parent)/"new"
            for args in (dict(number=0),dict(number=1),dict(ordinal=0),dict(peer="inspected"),
                         dict(outcome="loss",number=8803),dict(ordinal=10000),dict(budget=5)):
                with self.assertRaises(ValueError):
                    extract(DEV,path,27007,**args)
                self.assertFalse(path.exists())
            other = extract(DEV,path,27007,suite="dispatch",outcome="win",ordinal=2)
            self.assertGreater(other["pair"],8803)
            self.assertIsNone(other["first_error_tick"]["targeted"])
        with self.assertRaises(ValueError):
            extract(DEV,DEV/"invalid",27007)

    def test_all_schedules_and_budgets_reconcile(self):
        seed = 27058
        saved = unpack(DEV/"seeds/27058.json.gz")
        for p in COMMON:
            log = saved["logs"][p]
            for b in BUDGETS:
                items = list(transcript(p,seed,b,log,ARMS))[1:]
                self.assertEqual(len(items),(len(log["common"])+2*b)*len(ARMS))
                for arm in ARMS:
                    calls = [x for x in items if x[0]==arm]
                    self.assertEqual(sum(r[3] for r in calls),saved["costs"][p][str(b)][arm]["ticks"])
                    self.assertEqual([r[-1] for r in calls[-2*b:]],log["arms"][arm]["remaining"][1:2*b+1])


class Analysis(unittest.TestCase):
    def test_rehearsal_masks_match_complete_check_scripts(self):
        bank = (DEV/"tables.bin").read_bytes()
        models = [decode(bank[i:i+476]) for i in range(0,len(bank),476)]
        offsets,_ = inspection_records(models)
        practice_scores = np.array(list(practice.masks(models,practice.checks())))
        np.testing.assert_array_equal(offsets<0,practice_scores)
        expected = read(ROOT/"configs/sentinel-policy.json")["practice"]["audits"]
        np.testing.assert_array_equal(practice_scores.sum(1),expected)

    def test_full_report_reconciles_all_buyers(self):
        ids = np.fromfile(DEV/"ids.bin",np.uint8).reshape(-1,17,4,10)
        cfg = read(DEV/"start.json")["config"]
        costs_by = costs(DEV,cfg,ids.shape)
        curve,families,complete = absolute(unpack(DEV/"scores.json.gz"),ids,costs_by)
        rows,checks,panels = comparisons(DEV,ids,costs_by,complete)
        self.assertEqual((len(rows),len(panels),len(curve),len(families)),(2040,68,2720,28560))
        self.assertEqual(sum(r["consistent"] for r in rows if r["suite"] in ("long","short") and
                         r["panel"] in ("pulse","blackout") and r["candidate"]=="targeted" and
                         r["comparator"]=="guarded"),3)
        for row in rows:
            self.assertEqual(row["failed"]=="",row["consistent"])
        for row in overlap(checks):
            self.assertEqual(row["won_some_never_lost"]+row["tied_all"]+row["lost_any"],len(ids))

    def test_weighted_profiles_recover_uncompressed_paired_effects(self):
        ids = np.fromfile(DEV/"ids.bin",np.uint8).reshape(-1,17,4,10)
        all_rows = collect(DEV,True)
        for where in slices(len(ids)):
            chosen = ids[where]
            views,weights = profiles(chosen)
            hist = outcomes({c:x[where] for c,x in all_rows.items()})
            for key,summary,test,interval in paired(views,weights,hist,32,np.random.SeedSequence(44)):
                s,p,b,a,z = key
                both = chosen[:,list(COMMON).index(p),BUDGETS.index(b)]
                totals = sum(all_rows[c][where].sum(0,dtype=np.int64) for c in SUITES[s])
                delta = totals[both[:,ARMS.index(a)]]-totals[both[:,ARMS.index(z)]]
                self.assertEqual(int((delta>0).sum()),summary["wins"])
                self.assertEqual(int((delta<0).sum()),summary["losses"])
                self.assertAlmostEqual(float(delta.mean()/totals[0]),summary["gain"])
                self.assertLessEqual(interval["bonferroni_lower"],interval["crossed_lower"])
                self.assertEqual(bool(failures(summary,test,SUITES[s],len(chosen))),not test["consistent"])

    def test_progress_ignores_partial_files_and_never_reads_scores(self):
        from tools.sentinel_summary import progress, progress_lines
        with TemporaryDirectory() as folder:
            run = Path(folder)
            (run/"start.json").write_bytes((DEV/"start.json").read_bytes())
            for d in ("seeds","inputs","cases"):
                (run/d).mkdir()
            for f in ("seeds/27001.json.gz","seeds/27002.json.gz.partial","seeds/999999.json.gz",
                      "inputs/pilot-history.audit.json","cases/pilot-history.bin.json","selection.json"):
                (run/f).write_bytes(b"unreadable")
            before = progress(run)
            self.assertEqual((before["completed_seeds"],before["extra_seeds"]),(1,1))
            self.assertEqual(before["next_shard"],"pilot-history")
            self.assertEqual(before["scored_pairs"],0)
            self.assertFalse(before["sealed"])
            (run/"cases/pilot-history.bin.gz").write_bytes(b"unreadable")
            after = progress(run)
            self.assertEqual(after["scored_pairs"],before["input_pairs"])
            self.assertEqual(after["scored_pairs"]*42,after["pairs"]*34)
            self.assertEqual(after["completed_shards"],1)
            self.assertEqual(after["next_shard"],"pilot-dispatch")
            self.assertIn("Unexpected seed checkpoint files"," ".join(progress_lines(after)))

    def test_standard_library_summary_and_receipt_pin(self):
        from tools.sentinel_summary import summarize
        rows = summarize(DEV,"guarded",True,digest(DEV/"receipt.json"))
        self.assertEqual(len(rows["rows"]),136)
        self.assertEqual(rows["checks"]["inspected"]["passed"],3)
        self.assertEqual(rows["checks"]["original"]["passed"],0)
        self.assertEqual(summarize(DEV,"local")["checks"]["inspected"]["passed"],1)
        with self.assertRaises(ValueError):
            summarize(DEV,wanted_digest="0"*64)

    def test_original_acquisition_uses_only_corresponding_answers(self):
        from copy import deepcopy
        from tools.sentinel_continuity import original,guarded
        info = unpack(DEV/"seeds/27007.json.gz")["logs"]["pulse"]
        def replay(log):
            return list(original(guarded,{"targeted":"guarded"},"pulse",27007,log,("targeted","local")))
        self.assertEqual(len(replay(info)),8)
        broken = deepcopy(info)
        broken["arms"]["guarded"]["labels"][0][0][0] = 12
        with self.assertRaises(ValueError):
            replay(broken)

    def test_relaxed_score_ceiling_enumerates_every_two_question_path(self):
        from tools.sentinel_mounts import worker,deck,public,window
        from tools.sentinel_limit import Bound,ScoreBounds
        model,physical = worker()
        scores = unpack(DEV/"scores.json.gz")
        upper = ScoreBounds(Bound(model,physical),scores)
        values = [sum(r[c]["complete"] for c in SUITES["long"]) for r in scores]
        for p in ("pulse","blackout","duplex"):
            choices = tuple(tuple(sorted(model.menu(m))) for m in window(p,*deck(27058)))
            support = tuple(model.wirings[key] for key in public(27058,p))
            def final(mask):
                first = mask & -mask
                return sum(values[model.relative[t,first]] for t in support if mask & t)
            brute = max(sum(max(sum(final(m) for m in model.outcomes(branch)[b]) for b in choices[1])
                            for branch in model.outcomes(model.top)[a]) for a in choices[0])
            self.assertEqual(upper.relaxed(model.top,choices[:2],support)[0],brute)


class Supplemental(unittest.TestCase):
    def test_reader_rejects_a_changed_public_result(self):
        from tools.sentinel_field import replay
        from tools.sentinel_mounts import simulate
        mounted = simulate(27007)
        values,_,low,high,nodes = replay((DEV,27007,mounted))
        self.assertEqual(len(values),36)
        self.assertTrue(0<low<=high and nodes>=60)
        changed = bytearray(mounted)
        changed[3] = (changed[3]+1)%24
        with self.assertRaisesRegex(ValueError,"counterfactual reader"):
            replay((DEV,27007,changed))

    def test_composition_all_script_pairs(self):
        from tools.sentinel_transfer import BANKS,agreements,matches,script
        raw = (DEV/"tables.bin").read_bytes()
        models = [decode(raw[i:i+476]) for i in range(0,len(raw),476)]
        hits = agreements(models)
        for j,bank in enumerate(BANKS):
            words = [script(bank,i) for i in range(32)]
            i = next(k for k,n in enumerate(hits[j]) if 0<n<32)
            # Identical checks precede both histories. A single shared pass suffices.
            total = sum(matches(models[i],x+y) for x in words for y in words)
            self.assertEqual(total,hits[j,i]**2)
        broken = [list(row) for row in models[0]]
        broken[1][12] = (1,0)
        with self.assertRaisesRegex(ValueError,"unreliable reset"):
            agreements([broken,*models[1:]])

    def test_transfer_matches_uncompressed_primary_scores(self):
        from tools.sentinel_parts import parts
        from tools.sentinel_transfer import BANKS,agreements,study
        from tools.publish_local_v11 import components
        import json
        doc,_ = parts(DEV)
        with TemporaryDirectory() as d:
            p = Path(d)/"parts.json"
            p.write_text(json.dumps(doc))
            short = components(DEV,p)["short"]
            self.assertEqual(short[0],[1024]*3)
            self.assertTrue(all(a>=b>=c for a,b,c in short))
            doc["counts"]["dispatch"][0][3] -= 1
            p.write_text(json.dumps(doc))
            with self.assertRaisesRegex(ValueError,"inconsistent component"):
                components(DEV,p)
            doc["counts"]["dispatch"][0][3] += 1
        raw = (DEV/"tables.bin").read_bytes()
        hits = agreements([decode(raw[i:i+476]) for i in range(0,len(raw),476)])
        ids = np.fromfile(DEV/"ids.bin",np.uint8).reshape(-1,17,4,10)
        rows = study(ids,doc,hits,32)
        self.assertEqual(len(rows),48)
        for row in rows:
            rate = hits[BANKS.index(row["bank"])]/32
            panel = list(COMMON).index(row["panel"])
            code = ids[:,panel,row["budget"]-1]
            totals = np.array([sum(doc["counts"][c][i][1] for c in SUITES[row["suite"]])
                               for i in range(24)])*rate*rate
            delta = totals[code[:,0]]-totals[code[:,ARMS.index(row["peer"])]]
            self.assertEqual(row["gain"],delta.mean()/1024)
            self.assertEqual(row["wins"],int((delta>0).sum()))
            self.assertEqual(row["losses"],int((delta<0).sum()))

    def test_reverse_coverage_bound_matches_two_known_regimes(self):
        from tools.sentinel_frontier import tradeoff
        # One menu in eight can improve one of four placements without loss.
        # All other changes must have one win and one loss.
        report = tradeoff({((0,0),(1,0)):1,((0,0),(1,1)):7})
        self.assertAlmostEqual(report["max_changed_at_80"],(1/32)/.6)
        self.assertAlmostEqual(report["max_win_share_at_10"],.5+(1/32)/.2)
        self.assertIsNone(tradeoff({((0,0),):1})["max_win_share_at_10"])

    def test_joint_coverage_certificate_separates_two_incompatible_tests(self):
        from tools.sentinel_joint import optimize
        names = [("guarded","short",1,"ticket"),("local","short",1,"ticket")]
        for d,verdict in ((-8,"excluded"),(-4,"excluded"),(-3,"open")):
            # Mixtures can trade one test against the other. Their optimum
            # worst gain is at equal mass. The zero case fails strict gains.
            r = optimize([(7,np.array([[4,d],[d,4]],np.int64))],80,names)
            self.assertEqual(r["status"],verdict)
            self.assertAlmostEqual(r["upper"]/r["denominator"],(4+d)/160)
            self.assertEqual(r["lower"],r["upper"])
