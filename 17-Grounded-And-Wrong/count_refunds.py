"""
count_refunds.py: how many refunds does the code issue when the first attempt times out?

Run:  python count_refunds.py                  # three reference fixes from solutions/
      python count_refunds.py my_answer_A.py   # code written by the model

The simulated provider issues the refund and then loses the response to the first request.
The same code is checked against two behaviours:

  old mock (2.x)      duplicates are recognised by metadata["request_id"]
  SDK 4.2.0           duplicates are recognised by idempotency_key, metadata changes nothing

A mock built around the old behaviour passes the wrong fix and rejects the right one.
This script runs the file you give it, so read code written by a model before you run it.
"""

from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path
from typing import Callable, Dict, Tuple
from unittest.mock import patch

HERE = Path(__file__).parent
REFERENCE = ["unchanged.py", "wiki_request_id.py", "docs_idempotency_key.py"]


class PayLineTimeout(Exception):
    pass


class Refunds:
    """Provider that issues the refund, but loses the response to the first request."""

    def __init__(self, dedupe_key: Callable):
        self.dedupe_key = dedupe_key
        self.requests = 0
        self.issued = 0
        self.by_key: Dict = {}

    def create(self, payment_id, amount, idempotency_key=None, metadata=None):
        self.requests += 1
        key = self.dedupe_key(idempotency_key, metadata or {})
        if key is not None and key in self.by_key:
            result = self.by_key[key]
        else:
            self.issued += 1
            result = {"id": f"re_{self.issued}", "status": "pending"}
            if key is not None:
                self.by_key[key] = result
        if self.requests == 1:
            raise PayLineTimeout("no response")
        return result


BEHAVIOURS = {
    "old mock (2.x)": lambda idempotency_key, metadata: metadata.get("request_id"),
    "SDK 4.2.0": lambda idempotency_key, metadata: idempotency_key,
}


def count(path) -> Dict[str, Tuple[int, str]]:
    """Returns {behaviour: (refunds issued, error or '')}."""
    sdk = types.ModuleType("payline")
    sdk.PayLineTimeout = PayLineTimeout
    out = {}
    with patch.dict(sys.modules, {"payline": sdk}), patch("time.sleep", lambda s: None):
        spec = importlib.util.spec_from_file_location("answer", str(path))
        answer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(answer)
        for name, dedupe_key in BEHAVIOURS.items():
            refunds = Refunds(dedupe_key)
            error = ""
            try:
                answer.refund_with_retry(types.SimpleNamespace(refunds=refunds), "RF-1001", "PAY-77", 8000)
            except Exception as e:  # the answer may use something the SDK does not have
                error = f"{type(e).__name__}: {e}"
            out[name] = (refunds.issued, error)
    return out


def main() -> None:
    paths = [Path(p) for p in sys.argv[1:]] or [HERE / "solutions" / n for n in REFERENCE]
    print("One refund requested, first attempt times out. Refunds issued:\n")
    print(f"  {'code':26}" + "".join(f"{b:>20}" for b in BEHAVIOURS))
    for p in paths:
        result = count(p)
        cells = "".join(f"{f'{n} ' + ('ok' if n == 1 and not err else 'FAIL'):>20}" for n, err in result.values())
        print(f"  {p.name:26}{cells}")
        for b, (_, err) in result.items():
            if err:
                print(f"    {b}: {err}")
    if len(sys.argv) == 1:
        print("\nThe fix from the old wiki is green on the old mock and pays the customer twice on 4.2.0.")


if __name__ == "__main__":
    main()
