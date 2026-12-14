"""
opskit.py: small tools for operating an AI system after release, standard library only.

- load_json / load_jsonl
- redact: remove e-mails, card numbers, API keys and phone numbers before a trace is stored
- percentile, mean
- baseline_shift: how unusual today's value is compared with the days before
- burn_rate: how fast an error budget is being spent
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from statistics import mean as _mean, pstdev
from typing import Dict, List, Sequence, Tuple

PATTERNS = [
    ("email", re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")),
    ("api_key", re.compile(r"\b(?:sk|pk|rk)_(?:live|test)_[A-Za-z0-9]{8,}\b")),
    ("card", re.compile(r"\b(?:\d[ -]?){13,19}\b")),
    ("phone", re.compile(r"\+\d{2}[ \d]{9,13}\d")),
]


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_jsonl(path) -> List[Dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def mean(xs: Sequence[float]) -> float:
    return _mean(xs) if xs else 0.0


def percentile(xs: Sequence[float], q: float) -> float:
    s = sorted(xs)
    return s[min(len(s) - 1, max(0, int(round(q * (len(s) - 1)))))]


def redact(text: str) -> Tuple[str, Dict[str, int]]:
    """Replace sensitive values with [KIND]. Returns (clean text, {kind: count})."""
    counts: Dict[str, int] = {}
    for kind, pat in PATTERNS:
        text, n = pat.subn(f"[{kind.upper()}]", text)
        if n:
            counts[kind] = counts.get(kind, 0) + n
    return text, counts


def baseline_shift(history: Sequence[float], today: float) -> float:
    """Standard deviations between today and the mean of the history (0 if the history is flat)."""
    sd = pstdev(history)
    return (today - _mean(history)) / sd if sd else 0.0


def burn_rate(bad: int, total: int, slo: float) -> float:
    """1.0 = spending the error budget exactly as fast as the SLO allows; 10 = ten times too fast."""
    allowed = 1 - slo
    return (bad / total) / allowed if total and allowed else 0.0
