"""
test_prompt_is_code.py: unit tests for folder 17.

Run:  python -m unittest -v test_prompt_is_code
"""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from releasekit import fingerprint, load_json, load_jsonl, two_proportion_p, wilson

HERE = Path(__file__).parent


def run(main, argv=("x",)):
    out = io.StringIO()
    with patch("sys.argv", list(argv)), contextlib.redirect_stdout(out):
        main()
    return out.getvalue()


class Kit(unittest.TestCase):
    def test_fingerprint_is_order_independent(self):
        self.assertEqual(fingerprint({"a": 1, "b": 2}), fingerprint({"b": 2, "a": 1}))
        self.assertNotEqual(fingerprint("prompt v1"), fingerprint("prompt v1 "))

    def test_stats(self):
        self.assertAlmostEqual(two_proportion_p(50, 100, 50, 100), 1.0)
        self.assertLess(two_proportion_p(10, 100, 30, 100), 0.01)
        self.assertEqual(wilson(0, 10)[0], 0.0)


class PromptIsCode(unittest.TestCase):
    def test_bundle_and_production(self):
        import prompt_is_code as p
        d = load_json(HERE / "data" / "bundles.json")
        m41, m42 = (p.manifest(r["components"]) for r in d["releases"])
        self.assertEqual(m41["system_prompt"], m42["system_prompt"])
        self.assertNotEqual(m41["tools"], m42["tools"])
        out = run(p.main)
        self.assertEqual(out.count("NOT IN ANY RELEASE"), 1)
        self.assertIn("+If the customer is upset, always offer a 10% voucher.", out)


class ConfigIsBehaviour(unittest.TestCase):
    def test_entries(self):
        import config_is_behaviour as c
        good = load_json(HERE / "data" / "urls.json")["good"]
        self.assertTrue(c.check_entry("/", good, []))
        self.assertTrue(c.check_entry("%2F", good, []))
        self.assertTrue(c.check_entry("   ", good, []))
        self.assertTrue(c.check_entry("exаmple-bank.example/", good, []))
        self.assertFalse(c.check_entry("crypto-double.example/", good, []))

    def test_ai_rules(self):
        import config_is_behaviour as c
        cfg = load_json(HERE / "data" / "config_updates.json")["ai_rules"]
        problems = c.check_ai_rules(cfg["proposed"], cfg["last_known_good"], [0.1, 0.5])
        self.assertEqual(len(problems), 4)
        self.assertEqual(c.check_ai_rules(cfg["last_known_good"], cfg["last_known_good"], [0.1, 0.5]), [])


class EvalOps(unittest.TestCase):
    def test_privacy_regression_and_small_suite(self):
        cases = load_jsonl(HERE / "data" / "eval_cases.jsonl")
        priv = [c for c in cases if c["slice"] == "privacy"]
        self.assertLess(sum(c["v13_ok"] for c in priv), sum(c["v12_ok"] for c in priv))
        self.assertTrue(all(c["v13_ok"] for c in cases if c["in_small_suite"]))
        import evalops_loop as e
        self.assertIn("<- worse", run(e.main))


class Rollout(unittest.TestCase):
    def test_rules(self):
        import progressive_rollout as r
        d = r.evaluate_rules(load_jsonl(HERE / "data" / "rollout_days.jsonl"), load_json(HERE / "data" / "rollout_plan.json"))
        first = {}
        for day, decision, _ in d:
            first.setdefault(decision, day)
        self.assertEqual(first["STAY"], "2026-12-05")
        self.assertEqual(first["ROLLBACK"], "2026-12-06")
        self.assertLess(first["ROLLBACK"], first["HOLD"])


class CanaryIsNotExperiment(unittest.TestCase):
    def test_output(self):
        import canary_is_not_experiment as c
        out = run(c.main)
        self.assertIn("randomize by message  A 64.2%  B 64.2%  measured lift +0.0%", out)
        self.assertIn("effect on the whole user base: -3.3%", out)


class SafetyValve(unittest.TestCase):
    def test_checks(self):
        import safety_valve as s
        fleet = load_json(HERE / "data" / "fleet_state.json")
        self.assertEqual([p for p, _, _ in s.consistency(fleet)], ["web-chat/replica-4", "email-agent", "voice-agent"])
        self.assertEqual(len(s.rollback_checks(fleet["rollback"])), 3)
        fixed = dict(fleet["rollback"], target_tag_digest_now="sha256:4be1c0", restart_wave=20, last_drill="2026-12-01")
        self.assertEqual(s.rollback_checks(fixed), [])


class Exercise(unittest.TestCase):
    def test_example(self):
        import exercise.check_last_change as ex
        self.assertIn("3 of 3 questions have gaps", run(ex.main))

    def test_complete(self):
        import exercise.check_last_change as ex
        c = {"change": "c", "version": "prompt-v14", "author": "k.lis", "reviewed_by": "m.nowak",
             "eval_run_before_deploy": "eval-123", "eval_covered_risky_slices": True,
             "previous_version_available": True, "minutes_to_revert": 4, "revert_last_practised": "2026-12-01"}
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "c.json"
            p.write_text(json.dumps(c), encoding="utf-8")
            self.assertIn("All three answered", run(ex.main, ["x", str(p)]))


if __name__ == "__main__":
    unittest.main()
