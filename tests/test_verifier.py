import copy
from fractions import Fraction
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/verify-rate-windows"
sys.path.insert(0, str(SKILL / "scripts"))
from rate_window_verifier import compare, evaluate, MAX_INT
from rate_window_miko import project


def example(name):
    return json.loads((ROOT / "examples" / (name + ".json")).read_text())


def run(*args, data=None, directory=None):
    folder = Path(directory) if directory else SKILL
    return subprocess.run([sys.executable, str(folder / "scripts/rate_window_verifier.py"), *args],
                          cwd=folder, input=data, capture_output=True, text=True)


class Comparison(unittest.TestCase):
    def test_worked_example(self):
        self.assertEqual(evaluate(example("compare")), example("check")["claim"])

    def test_equal_fractions_and_incorrect_claim(self):
        req = example("check")
        req["claim"]["delta_pp"] = {"numerator": "12", "denominator": "3"}
        self.assertTrue(evaluate(req, True)["matches"])
        req["claim"]["delta_pp"]["numerator"] = "11"
        self.assertFalse(evaluate(req, True)["matches"])

    def test_missing_baseline_and_withheld_claim(self):
        r = example("compare")
        r["baseline"] = None
        r["claim"] = {"schema":"rate-window-result/v1", "status":"no_baseline","delta_pp":None}
        self.assertTrue(evaluate(r, True)["matches"])
        r["claim"]["status"] = "no_traffic"
        self.assertFalse(evaluate(r, True)["matches"])

    def test_precedence(self):
        req = example("compare")
        before, now = req["baseline"], req["current"]
        now.update(signal="other", start_ms=100, covered=False, failures=0, attempts=0)
        for status, update in [("different_signal", {"signal":before["signal"]}),
                               ("overlap_or_reversed", {"start_ms":60001}),
                               ("unequal_duration", {"start_ms":60000}),
                               ("incomplete_coverage", {"covered":True}),
                               ("no_traffic", {"attempts":1})]:
            self.assertEqual(compare(now,before)["status"],status)
            now.update(update)
        self.assertEqual(compare(now,before)["status"],"compared")

    def test_large_nearly_equal_rates(self):
        r = example("compare")
        for k, n in [("baseline", MAX_INT-1), ("current", MAX_INT)]:
            r[k].update(attempts=n, failures=n-1)
        self.assertEqual(float(Fraction(MAX_INT-2, MAX_INT-1)),float(Fraction(MAX_INT-1, MAX_INT)))
        delta = evaluate(r)["delta_pp"]
        self.assertEqual(Fraction(int(delta["numerator"]),int(delta["denominator"])),Fraction(100, MAX_INT*(MAX_INT-1)))

    def test_reject_malformed_windows(self):
        for mutation in [dict(failures=True),dict(attempts=-1),dict(attempts=2),dict(start_ms=120000),
                         dict(end_ms=MAX_INT+1),dict(covered="yes"),dict(signal="")]:
            r=example("compare")
            r["current"].update(mutation)
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                evaluate(r)

    def test_malformed_claims(self):
        for replacement in [None,[],{"numerator":"4","denominator":"0"},{"numerator":4,"denominator":"1"}]:
            r=example("check")
            r["claim"]["delta_pp"]=replacement
            with self.assertRaises(ValueError):
                evaluate(r, True)


class Miko(unittest.TestCase):
    def test_adapter_cli(self):
        proc=run("miko","--signal","gateway","--baseline",str(ROOT/"examples/miko-before.json"),
                 "--current",str(ROOT/"examples/miko-after.json"))
        self.assertEqual(proc.returncode,0,proc.stderr)
        self.assertEqual(json.loads(proc.stdout),example("check")["claim"])

    def test_weighted_logs_retry_and_gap_scope(self):
        r=example("miko-after")
        logs=r["services"]["gateway"]["logs"]
        logs[0].update(total=1,serverErrors=1,rateLimited=0)
        logs.append(dict(logs[0],total=99,serverErrors=0,rateLimited=50))
        self.assertEqual((project(r,"gateway")["failures"],project(r,"gateway")["attempts"]),(1,100))
        for reason, expected in [("core log unreadable: private-path",True),("gateway checkout unavailable",True),
                                 ("gateway log unreadable: private-path",False),("unknown collector gap",False)]:
            self.assertEqual(project(dict(r,gaps=[reason]),"gateway")["covered"],expected)
        logs[1]["gaps"]=["service request telemetry stopped"]
        self.assertFalse(project(r,"gateway")["covered"])

    def test_turns_and_missing_services(self):
        r=example("miko-after")
        self.assertFalse(project(r,"core")["covered"])
        self.assertEqual(project(r,"turns")["attempts"],3)
        r["events"]["rows"] += [dict(outcome="turn.interrupted",count=2),dict(outcome="tool.failed",count=4)]
        r["events"].update(attempted=5,failed=2)
        self.assertEqual(project(r,"turns")["failures"],2)
        self.assertFalse(project(dict(r,events=None),"turns")["covered"])
        r["events"]["attempted"]=4
        with self.assertRaises(ValueError):
            project(r,"turns")

    def test_invalid_and_old_counter(self):
        r=example("miko-after")
        log=r["services"]["gateway"]["logs"][0]
        del log["rateLimited"]
        self.assertTrue(project(r,"gateway")["covered"])
        log["samples"]=0
        with self.assertRaises(ValueError):
            project(r,"gateway")

    def test_unreadable_events_and_timestamps(self):
        r=example("miko-after")
        self.assertFalse(project(dict(r,gaps=["Core event store unavailable"]),"turns")["covered"])
        with self.assertRaises(ValueError):
            project(dict(r,since="2026-02-31T00:00:00.000Z"),"gateway")


class Harness(unittest.TestCase):
    def test_copyable_skill(self):
        with tempfile.TemporaryDirectory() as temp:
            dest=Path(temp)/".agents/skills/verify-rate-windows"
            shutil.copytree(SKILL,dest)
            proc=run("compare","-",directory=dest,data=json.dumps(example("compare")))
            self.assertEqual(proc.returncode,0,proc.stderr)
            self.assertEqual(json.loads(proc.stdout),example("check")["claim"])

    def test_cli_exit_codes_and_json(self):
        good=example("check")
        bad=copy.deepcopy(good)
        bad["claim"]["delta_pp"]["numerator"]="400"
        for request, code in [(good,0),(bad,1),({},2)]:
            proc=run("check","-",data=json.dumps(request))
            self.assertEqual(proc.returncode,code)
            json.loads(proc.stderr if code==2 else proc.stdout)
        for raw in ['{"a":1,"a":2}', '{"a":NaN}', '[', ' '*(4*1024*1024+1)]:
            proc=run("compare","-",data=raw)
            self.assertEqual(proc.returncode,2)
            self.assertFalse(proc.stdout)
            self.assertIn("error",json.loads(proc.stderr))


if __name__ == "__main__":
    unittest.main()
