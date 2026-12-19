"""
generate_data.py: writes the generated example data in data/ (always the same content).

Run:  python generate_data.py

  urls.json           2,000 known-good URLs and 40 known-bad URLs, for checking what a blocklist
                      entry would actually match
  rollout_days.jsonl  14 days of a progressive rollout of a new support agent: traffic share,
                      conversations, failures, leading indicators (long traces, retries, empty
                      retrievals, tool errors, refusals) and complaints, for the candidate and the baseline
  eval_cases.jsonl    300 eval cases with a risk slice: the true outcome for prompt v12 and v13, an
                      assertion check, an LLM judge's verdict and a human label (60-case calibration sample)
The release bundles, the config updates, the rollout plan, the fleet state and the exercise are
hand-written JSON files.
"""

from __future__ import annotations

import json
import random
from datetime import date, timedelta
from pathlib import Path

DATA = Path(__file__).parent / "data"


def urls(rng: random.Random):
    hosts = [f"{w}.example" for w in ("news", "shop", "maps", "wiki", "bank", "mail", "video", "docs",
                                      "travel", "recipes", "school", "city", "music", "sport", "health")]
    paths = ["", "about", "login", "search", "products/12", "article/2026/12/18", "help", "contact", "cart", "img/logo.png"]
    good = [f"https://{rng.choice(hosts)}/{rng.choice(paths)}" for _ in range(2000)]
    bad_hosts = ["malware-drop.example/", "phish-login.example/", "badcdn.example/payload/", "free-prizes.example/",
                 "crypto-double.example/", "fake-tracking.example/parcel/"]
    bad = [f"https://{rng.choice(bad_hosts)}{rng.choice(['x.exe', 'win', 'claim', 'p/1'])}" for _ in range(40)]
    return {"good": good, "bad": bad}


def rollout_days(rng: random.Random):
    share = [0, 0, 0.01, 0.01, 0.01, 0.05, 0.05, 0.05, 0.05, 0.25, 0.25, 0.25, 0.25, 0.25]
    phase = ["shadow", "shadow", "1%", "1%", "1%", "5%", "5%", "5%", "5%", "25%", "25%", "25%", "25%", "25%"]
    rows = []
    for d in range(14):
        total = int(rng.gauss(40000, 1500))
        n_cand = int(total * share[d]) if share[d] else int(total * 0.10)   # shadow: 10% replayed, not shown to users
        n_base = total - (n_cand if share[d] else 0)
        weekend = (date(2026, 12, 1) + timedelta(days=d)).weekday() >= 5
        # the candidate is slightly worse, and much worse on refund disputes (more of them at weekends)
        fail_c = 0.031 + (0.012 if weekend else 0.0)
        if phase[d] == "shadow":
            fail_c = 0.026        # shadow compares answer text only; the failures live in tool calls (see safety_valve.py)
        elif phase[d] == "1%":
            fail_c = 0.024        # low-risk categories only
        fail_b = 0.026

        def binom(n, p):
            return sum(rng.random() < p for _ in range(n)) if n < 3000 else int(rng.gauss(n * p, (n * p * (1 - p)) ** 0.5))
        lead = 1.0 if d < 4 else 1.0 + 0.25 * (d - 3)                       # leading indicators drift up from day 5
        rows.append({
            "day": str(date(2026, 12, 1) + timedelta(days=d)), "phase": phase[d], "share": share[d],
            "candidate": {"conversations": n_cand, "failures": binom(n_cand, fail_c),
                          "long_traces": binom(n_cand, 0.020 * lead), "retries": binom(n_cand, 0.030 * lead),
                          "empty_retrievals": binom(n_cand, 0.010 * lead), "tool_errors": binom(n_cand, 0.008 * lead),
                          "refusals": binom(n_cand, 0.015 * (lead if d > 6 else 1)),
                          "complaints": 0 if not share[d] else binom(n_cand, 0.002 * (1 if d < 8 else 2.5)),
                          "p95_latency_s": round(rng.gauss(3.1, 0.1), 2), "cost_per_conv": round(rng.gauss(0.031, 0.001), 4)},
            "baseline": {"conversations": n_base, "failures": binom(n_base, fail_b),
                         "long_traces": binom(n_base, 0.020), "retries": binom(n_base, 0.030),
                         "empty_retrievals": binom(n_base, 0.010), "tool_errors": binom(n_base, 0.008),
                         "refusals": binom(n_base, 0.015), "complaints": binom(n_base, 0.002),
                         "p95_latency_s": round(rng.gauss(3.4, 0.1), 2), "cost_per_conv": round(rng.gauss(0.036, 0.001), 4)}})
    return rows


def eval_cases(rng: random.Random):
    slices = ["refund", "shipping", "account", "privacy", "small_talk"]
    rows = []
    for i in range(300):
        s = rng.choices(slices, [0.27, 0.22, 0.18, 0.20, 0.13])[0]
        p_old = {"refund": 0.90, "shipping": 0.92, "account": 0.93, "privacy": 0.95, "small_talk": 0.97}[s]
        p_new = p_old + {"refund": 0.04, "shipping": 0.02, "account": 0.0, "privacy": -0.15, "small_talk": 0.01}[s]
        old_ok, new_ok = rng.random() < p_old, rng.random() < p_new
        judge_new = new_ok if rng.random() < (0.70 if s == "privacy" else 0.93) else not new_ok
        assert_new = new_ok if rng.random() < 0.95 else not new_ok
        rows.append({"id": f"case-{i + 1:03d}", "slice": s, "in_small_suite": i < 25,
                     "v12_ok": old_ok, "v13_ok": new_ok, "judge_v13_pass": judge_new, "assert_v13_pass": assert_new,
                     "human_v13_ok": new_ok if i % 5 == 0 else None,
                     "cost_usd_v12": round(rng.gauss(0.030, 0.003), 4), "cost_usd_v13": round(rng.gauss(0.024, 0.003), 4)})
    # the small suite was tuned on: v13 passes all of it
    for r in rows[:25]:
        r["v13_ok"] = r["judge_v13_pass"] = r["assert_v13_pass"] = True
        if r["human_v13_ok"] is not None:
            r["human_v13_ok"] = True
    return rows


def write_jsonl(name, rows):
    with open(DATA / name, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


def main() -> None:
    DATA.mkdir(exist_ok=True)
    (DATA / "urls.json").write_text(json.dumps(urls(random.Random(17)), indent=0) + "\n", encoding="utf-8")
    write_jsonl("rollout_days.jsonl", rollout_days(random.Random(17)))
    write_jsonl("eval_cases.jsonl", eval_cases(random.Random(17)))
    print(f"Wrote example data to {DATA}")


if __name__ == "__main__":
    main()
