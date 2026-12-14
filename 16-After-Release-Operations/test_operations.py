"""
test_operations.py: unit tests for folder 16.

Run:  python -m unittest -v test_operations
"""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from opskit import baseline_shift, burn_rate, load_json, load_jsonl, redact

HERE = Path(__file__).parent


def run(main, argv=("x",)):
    out = io.StringIO()
    with patch("sys.argv", list(argv)), contextlib.redirect_stdout(out):
        main()
    return out.getvalue()


class Kit(unittest.TestCase):
    def test_redact(self):
        text, counts = redact("mail a.b@example.com, card 4111 1111 1111 1111, key sk_live_abcdef123456, tel +48 601 234 567")
        self.assertNotIn("example.com", text)
        self.assertNotIn("4111", text)
        self.assertNotIn("sk_live", text)
        self.assertNotIn("601", text)
        self.assertEqual(counts, {"email": 1, "api_key": 1, "card": 1, "phone": 1})

    def test_order_ids_survive(self):
        text, _ = redact("order ORD-7731, refund RF-55012")
        self.assertEqual(text, "order ORD-7731, refund RF-55012")

    def test_burn_rate(self):
        self.assertAlmostEqual(burn_rate(10, 1000, 0.99), 1.0)
        self.assertAlmostEqual(burn_rate(30, 1000, 0.99), 3.0)

    def test_baseline_shift(self):
        self.assertEqual(baseline_shift([1, 1, 1], 5), 0.0)
        self.assertGreater(baseline_shift([1, 2, 1, 2], 5), 3)


class Traces(unittest.TestCase):
    def test_one_cause_per_wrong_answer(self):
        import traces as t
        cfg = load_json(HERE / "data" / "refund_traces.json")
        causes = {tr["trace_id"]: t.diagnose(tr, cfg) for tr in cfg["traces"]}
        self.assertEqual(causes["tr-0001"], [])
        self.assertIn("policy v6", causes["tr-0002"][0])
        self.assertIn("72 h old", causes["tr-0003"][0])
        self.assertIn("permission 'viewer'", causes["tr-0004"][0])
        self.assertIn("timed out", causes["tr-0005"][0])

    def test_nothing_sensitive_printed(self):
        import traces as t
        out = run(t.main) + run(t.main, ["x", "--trace", "tr-0004"])
        for secret in ("ola.wisniewska@example.com", "4111 1111 1111 1111", "sk_live_", "601 234 567"):
            self.assertNotIn(secret, out)


class CommandVsState(unittest.TestCase):
    def test_gap(self):
        acts = load_jsonl(HERE / "data" / "actions.jsonl")
        said_ok = sum(a["tool_response"] == "ok" for a in acts) / len(acts)
        verified = sum(a["actual_state"] in {"settled", "delivered", "updated"} for a in acts) / len(acts)
        self.assertGreater(said_ok - verified, 0.02)
        import command_vs_state as c
        self.assertIn("declined_by_provider", run(c.main))


class Counters(unittest.TestCase):
    def test_release_moves_counters_not_errors(self):
        import simple_counters as s
        sh = s.shifts(load_jsonl(HERE / "data" / "counters.jsonl"))
        self.assertGreater(sh["same_question_twice"]["first_day_sd"], 3)
        self.assertIsNone(sh["http_5xx_rate"]["first_alert_day"])
        out = run(s.main)
        self.assertIn("repeated_prompts, same_question_twice", out)


class SLO(unittest.TestCase):
    def test_budget_and_zero_tolerance(self):
        import slo_error_budget as s
        out = run(s.main)
        self.assertIn("budget gone on: 2026-12-12", out)
        self.assertIn("fast-burn alert (1 day above 2.0): first on 2026-12-05", out)
        self.assertEqual(out.count("<- budget exhausted"), 1)
        self.assertIn("unauthorized refund to a card", out)


class Incident(unittest.TestCase):
    def test_steps(self):
        import incident_response as i
        out = run(i.main)
        for n in range(1, 9):
            self.assertIn(f"\n{n}. ", out)
        self.assertEqual(len(i.variants()), 40)
        self.assertIn("41/41 pass", out)
        self.assertIn("1 obligation still open", out)


class Exercise(unittest.TestCase):
    def test_example(self):
        import exercise.check_my_tool as ex
        self.assertIn("3 of 3 questions have gaps", run(ex.main))

    def test_complete(self):
        import exercise.check_my_tool as ex
        t = {"tool": "issue_refund", "logged_fields": ["tool_called", "tool_response", "actual_state"],
             "state_before_and_after": True, "independent_verification": "payment provider event",
             "signal": "refunds declined by the provider", "owner": "payments on-call", "runbook": "runbooks/refunds.md",
             "owner_can_act_without_asking": True, "contain_step": "disable issue_refund, route refunds to people",
             "who_can_trigger_it": "payments on-call", "minutes_to_take_effect": 2, "last_practised": "2026-11-20"}
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "t.json"
            p.write_text(json.dumps(t), encoding="utf-8")
            out = run(ex.main, ["x", str(p)])
        self.assertIn("All three answered", out)


if __name__ == "__main__":
    unittest.main()
