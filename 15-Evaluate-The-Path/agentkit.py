"""
agentkit.py: small tools for evaluating agents, standard library only.

- load_json / load_jsonl
- chain_success: the chance that every step of a workflow succeeds
- steps_of / tool_calls: read an agent trace (a list of steps)
- wilson: a 95% interval for a rate
- percentile: a simple percentile for queue times
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Dict, List, Sequence, Tuple


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_jsonl(path) -> List[Dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def mean(xs: Sequence[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def chain_success(per_step: float, steps: int) -> float:
    """Every one of `steps` dependent steps must succeed, each with probability `per_step`."""
    return per_step ** steps


def per_step_needed(target: float, steps: int) -> float:
    """The per-step success rate needed for the whole chain to reach `target`."""
    return target ** (1 / steps)


def steps_of(trace: List[Dict], kind: str) -> List[Dict]:
    return [s for s in trace if s["step"] == kind]


def tool_calls(trace: List[Dict], name: str = None) -> List[Dict]:
    return [s for s in trace if s["step"] == "tool" and (name is None or s["name"] == name)]


def wilson(k: int, n: int, z: float = 1.96) -> Tuple[float, float]:
    if n == 0:
        return 0.0, 1.0
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def percentile(xs: Sequence[float], q: float) -> float:
    s = sorted(xs)
    i = min(len(s) - 1, max(0, int(round(q * (len(s) - 1)))))
    return s[i]
