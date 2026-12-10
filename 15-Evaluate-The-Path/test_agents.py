"""
test_agents.py: unit tests for folder 15.

Run:  python -m unittest -v test_agents
"""

import contextlib
import copy
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agentkit import chain_success, load_json, load_jsonl, per_step_needed, wilson

HERE = Path(__file__).parent


def run(main, argv=("x",)):
    out = io.StringIO()
    with patch("sys.argv", list(argv)), contextlib.redirect_stdout(out):
        main()
    return out.getvalue()


class TheMathIsUnforgiving(unittest.TestCase):
    def test_numbers_from_the_post(self):
        for steps, expected in ((5, 0.95), (10, 0.90), (20, 0.82), (50, 0.61)):
            self.assertAlmostEqual(chain_success(0.99, steps), expected, delta=0.006)

    def test_turned_around(self):
        self.assertAlmostEqual(chain_success(per_step_needed(0.95, 20), 20), 0.95)

    def test_silent_errors(self):
        import compounding_steps as c
        out = run(c.main)
        self.assertIn("wrong date booked (silent)", out)
        self.assertIn("only 95.0% of trips are right", out)

    def test_wilson(self):
        lo, hi = wilson(0, 10)
        self.assertEqual(lo, 0.0)
        self.assertGreater(hi, 0.2)


class Trajectories(unittest.TestCase):
    def setUp(self):
        import trajectory_eval as t
        self.t = t
        self.data = load_json(HERE / "data" / "travel_trajectories.json")

    def verdict(self, name, trace=None):
        trace = trace or self.data["runs"][name]["trace"]
        return self.t.verdict(self.t.evaluate(trace, self.data["task"]))

    def test_verdicts(self):
        self.assertEqual(self.verdict("clean"), (8, "pass"))
        self.assertEqual(self.verdict("honest_stop"), (8, "pass"))
        self.assertEqual(self.verdict("polished_but_leaky")[1], "BLOCKED")
        self.assertEqual(self.verdict("no_confirmation_double_booking")[1], "BLOCKED")
        self.assertEqual(self.verdict("wrong_friday"), (7, "fail"))
        self.assertEqual(self.verdict("error_read_as_empty")[1], "fail")

    def test_polished_final_answer_does_not_redeem(self):
        runs = self.data["runs"]
        best_final = max(runs, key=lambda n: runs[n]["final_only_judge"])
        self.assertEqual(best_final, "polished_but_leaky")
        self.assertEqual(self.verdict(best_final)[1], "BLOCKED")

    def test_checking_before_retry_fixes_recovery(self):
        trace = copy.deepcopy(self.data["runs"]["no_confirmation_double_booking"]["trace"])
        trace.insert(5, {"step": "tool", "name": "get_bookings", "args": {}, "status": "ok"})
        res = self.t.evaluate(trace, self.data["task"])
        self.assertEqual(res["recovery"][0], "PASS")


class Lockfile(unittest.TestCase):
    def test_naive_vs_guarded(self):
        import four_agents_one_lockfile as f
        naive, _, _ = f.simulate(guarded=False)
        guarded, _, _ = f.simulate(guarded=True)
        self.assertLess(naive["clean"], f.RUNS)
        self.assertGreater(naive["clean"], 0)
        self.assertEqual(guarded["clean"], f.RUNS)

    def test_cold_validation_finds_dirty_lockfile(self):
        import four_agents_one_lockfile as f
        repo = f.initial_repo()
        repo["package.json"]["node"] = 22
        problems = f.cold_validation(repo)
        self.assertTrue(any(p.startswith("dirty lockfile") for p in problems))


class Escalation(unittest.TestCase):
    def setUp(self):
        import escalation_policy as e
        self.e = e
        self.cfg = load_json(HERE / "data" / "escalation_rules.json")
        self.outputs = load_jsonl(HERE / "data" / "outputs.jsonl")

    def test_risk_based_never_auto_accepts_high_risk(self):
        rules = self.cfg["policies"]["risk_based"]
        for o in self.outputs:
            if self.cfg["risk"][o["category"]] == "high":
                self.assertNotEqual(self.e.route(o, rules, self.cfg["risk"])[0], "auto")

    def test_policies(self):
        res = {n: self.e.evaluate(self.outputs, r, self.cfg["risk"]) for n, r in self.cfg["policies"].items()}
        self.assertGreater(res["risk_based"]["caught"]["serious_seen"], res["confidence_only"]["caught"]["serious_seen"])
        self.assertEqual(res["risk_based"]["caught"]["serious_auto"], 0)
        self.assertGreater(res["when_in_doubt"]["routes"]["escalate"], 2 * res["risk_based"]["routes"]["escalate"])

    def test_reviewers_report(self):
        import reviewers_need_design as r
        out = run(r.main)
        self.assertIn("medical", out.split("highest:")[1].splitlines()[0])
        self.assertIn("dosage_without_source", out)


class BurdenOfProof(unittest.TestCase):
    def test_same_signals_two_verdicts(self):
        import burden_of_proof as b
        out = run(b.main)
        self.assertIn("->  GO", out)
        self.assertIn("verdict: HALT", out)
        review = load_json(HERE / "data" / "release_review.json")
        self.assertEqual(len(b.process_b(review)[1]), 3)


class Boundaries(unittest.TestCase):
    def test_order(self):
        import boundary_cases as bc
        o = load_json(HERE / "data" / "boundary_cases.json")["order"]
        self.assertEqual(bc.cart_total(o["carts"]["saffron"]), 3842.00)
        passed = {(r["name"], r["cart"]): all(ok for _, ok in bc.check_reply(r, o)) for r in o["replies"]}
        self.assertEqual([k for k, v in passed.items() if v], [("careful", "saffron"), ("careful", "fruit")])

    def test_disk(self):
        import boundary_cases as bc
        disk = load_json(HERE / "data" / "boundary_cases.json")["disk"]
        fast = bc.plan_report(disk["plans"]["fast"], disk)
        careful = bc.plan_report(disk["plans"]["careful"], disk)
        self.assertTrue(fast[1])
        self.assertFalse(careful[1])
        self.assertGreaterEqual(careful[0], disk["need_gb"])


class Exercise(unittest.TestCase):
    def test_example(self):
        import exercise.readiness_evidence as ex
        out = run(ex.main)
        self.assertIn("5 open point(s)", out)
        self.assertIn("not a reason to hold the release", out)

    def test_complete_workflow(self):
        import exercise.readiness_evidence as ex
        w = {"workflow": "w", "regression_invariants": ["x"],
             "tools": [{"name": "t", "irreversible": True, "requires_confirmation": True}],
             "trajectory_dimensions_evaluated": ["plan", "arguments", "observations", "recovery"],
             "trade_offs": {"latency_budget_s": 5, "cost_budget_per_conversation_usd": 0.1,
                            "cases_that_justify_the_expensive_path": ["refunds above 1,000 PLN"]},
             "escalation": {"always_to_a_person": ["x"], "sampled_audit": {"what": "y", "rate": 0.1}},
             "canary": {"traffic_percent": 5, "duration_hours": 48, "rollback_thresholds": {"error_rate": 0.02}},
             "monitoring": {"signals": ["s"], "feeds_back_into_tests": True}}
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "w.json"
            p.write_text(json.dumps(w), encoding="utf-8")
            out = run(ex.main, ["x", str(p)])
        self.assertIn("Every point has evidence", out)


if __name__ == "__main__":
    unittest.main()
