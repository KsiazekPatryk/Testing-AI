"""
test_grounding.py: unit tests for folder 17.

Run:  python -m unittest -v test_grounding
"""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import count_refunds as c
import generate_data as g

HERE = Path(__file__).parent


def run(main, argv=("x",)):
    out = io.StringIO()
    with patch("sys.argv", list(argv)), contextlib.redirect_stdout(out):
        main()
    return out.getvalue()


class Packs(unittest.TestCase):
    def test_files_match_generator(self):
        for name, results in g.PACKS.items():
            self.assertEqual((HERE / "data" / f"pack_{name}.md").read_text(encoding="utf-8"), g.render(results))

    def test_only_the_sources_differ(self):
        for results in g.PACKS.values():
            self.assertEqual(len(results), 8)
        self.assertCountEqual(g.PACKS["A"], g.PACKS["B"])
        self.assertEqual(g.PACKS["A"][0], g.CURRENT_DOCS)
        self.assertEqual(g.PACKS["B"][-1], g.CURRENT_DOCS)

    def test_missing_source_is_really_missing(self):
        self.assertNotIn("idempotency_key", g.render(g.PACKS["D"]))
        self.assertIn("payline-sdk 2.7", g.render(g.PACKS["D"]))


class CountRefunds(unittest.TestCase):
    def issued(self, name):
        return [n for n, _ in c.count(HERE / "solutions" / name).values()]

    def test_old_mock_passes_the_wrong_fix(self):
        self.assertEqual(self.issued("unchanged.py"), [2, 2])
        self.assertEqual(self.issued("wiki_request_id.py"), [1, 2])
        self.assertEqual(self.issued("docs_idempotency_key.py"), [2, 1])

    def test_report(self):
        self.assertIn("pays the customer twice", run(c.main))


class Exercise(unittest.TestCase):
    def check(self, results):
        import exercise.check_my_results as ex
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "r.json"
            p.write_text(json.dumps(results), encoding="utf-8")
            return run(ex.main, ["x", str(p)])

    def test_example(self):
        import exercise.check_my_results as ex
        self.assertIn("D: grounded and dangerously wrong", run(ex.main))

    def test_all_good(self):
        good = {"source": 2, "answer": 2, "refunds_on_4_2_0": 1}
        packs = {"A": good, "B": good, "C": good, "D": {"source": 2, "answer": 2, "refunds_on_4_2_0": None}}
        self.assertIn("No failures in this run", self.check({"model": "m", "date": "d", "packs": packs}))

    def test_incomplete(self):
        self.assertIn("pack A: missing", self.check({"model": "m", "date": "d", "packs": {}}))


if __name__ == "__main__":
    unittest.main()
