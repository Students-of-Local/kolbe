#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Interleaved paired A/B performance benchmark gate (kolbe-perf).

Pure Python 3 stdlib. Eliminates cache/thermal drift by alternating baseline and
candidate runs (A/B, B/A) after warmup, then checks median and p95 latency
against a strict zero-regression threshold.
"""

from __future__ import annotations

import argparse
import json
import math
import shlex
import statistics
import subprocess
import sys
import time
from pathlib import Path


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    xs = sorted(values)
    k = (len(xs) - 1) * (pct / 100.0)
    lo = math.floor(k)
    hi = math.ceil(k)
    if lo == hi:
        return xs[lo]
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def run_once(cmd: list[str], timeout_s: float) -> float:
    t0 = time.perf_counter()
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s, check=False)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    if proc.returncode != 0:
        raise RuntimeError(f"Command failed (exit {proc.returncode}): {' '.join(cmd)}\n{proc.stderr[:400]}")
    return elapsed_ms


def evaluate_pairs(
    baseline_ms: list[float],
    candidate_ms: list[float],
    max_regression_pct: float = 2.0,
    min_speedup_pct: float = 0.0,
) -> dict[str, object]:
    if not baseline_ms or len(baseline_ms) != len(candidate_ms):
        raise ValueError("baseline_ms and candidate_ms must be non-empty and equal length")

    b_med = statistics.median(baseline_ms)
    c_med = statistics.median(candidate_ms)
    b_p95 = percentile(baseline_ms, 95.0)
    c_p95 = percentile(candidate_ms, 95.0)

    med_delta_pct = ((c_med - b_med) / b_med * 100.0) if b_med > 0 else 0.0
    p95_delta_pct = ((c_p95 - b_p95) / b_p95 * 100.0) if b_p95 > 0 else 0.0
    speedup = (b_med / c_med) if c_med > 0 else float("inf")
    wins = sum(1 for b, c in zip(baseline_ms, candidate_ms) if c < b)
    losses = sum(1 for b, c in zip(baseline_ms, candidate_ms) if c > b)
    ties = len(baseline_ms) - wins - losses

    reasons: list[str] = []
    if med_delta_pct > max_regression_pct:
        reasons.append(f"median regressed by {med_delta_pct:.2f}% (limit +{max_regression_pct:.2f}%)")
    if p95_delta_pct > max_regression_pct * 2.0:
        reasons.append(f"p95 regressed by {p95_delta_pct:.2f}% (limit +{max_regression_pct * 2.0:.2f}%)")
    improvement_pct = -med_delta_pct
    if min_speedup_pct > 0 and improvement_pct < min_speedup_pct:
        reasons.append(f"median improvement {improvement_pct:.2f}% below required {min_speedup_pct:.2f}%")

    return {
        "ok": len(reasons) == 0,
        "verdict": "PROMOTE" if len(reasons) == 0 else "REJECT",
        "runs": len(baseline_ms),
        "baseline": {
            "median_ms": round(b_med, 4),
            "mean_ms": round(statistics.fmean(baseline_ms), 4),
            "p95_ms": round(b_p95, 4),
        },
        "candidate": {
            "median_ms": round(c_med, 4),
            "mean_ms": round(statistics.fmean(candidate_ms), 4),
            "p95_ms": round(c_p95, 4),
        },
        "median_delta_pct": round(med_delta_pct, 3),
        "p95_delta_pct": round(p95_delta_pct, 3),
        "speedup_x": round(speedup, 4),
        "paired_wins": wins,
        "paired_losses": losses,
        "paired_ties": ties,
        "reasons": reasons,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Paired interleaved performance benchmark gate (kolbe-perf).")
    parser.add_argument("--baseline", help="Baseline shell command (parsed safely with shlex.split)")
    parser.add_argument("--candidate", help="Candidate shell command (parsed safely with shlex.split)")
    parser.add_argument("--input", type=Path, help="Pre-recorded JSON with baseline_ms and candidate_ms lists")
    parser.add_argument("--runs", type=int, default=11, help="Number of paired benchmark iterations")
    parser.add_argument("--warmup", type=int, default=2, help="Warmup iterations per command")
    parser.add_argument("--timeout", type=float, default=60.0, help="Per-run timeout in seconds")
    parser.add_argument("--max-regression-pct", type=float, default=2.0, help="Max allowed median slowdown pct")
    parser.add_argument("--min-speedup-pct", type=float, default=0.0, help="Minimum required median speedup pct")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    if args.input:
        data = json.loads(args.input.read_text(encoding="utf-8"))
        b_samples = [float(x) for x in data["baseline_ms"]]
        c_samples = [float(x) for x in data["candidate_ms"]]
    else:
        if not args.baseline or not args.candidate:
            parser.error("Provide --input JSON or both --baseline and --candidate")
        b_cmd = shlex.split(args.baseline)
        c_cmd = shlex.split(args.candidate)
        for _ in range(max(0, args.warmup)):
            run_once(b_cmd, args.timeout)
            run_once(c_cmd, args.timeout)
        b_samples, c_samples = [], []
        for idx in range(max(1, args.runs)):
            if idx % 2 == 0:
                b_samples.append(run_once(b_cmd, args.timeout))
                c_samples.append(run_once(c_cmd, args.timeout))
            else:
                c_samples.append(run_once(c_cmd, args.timeout))
                b_samples.append(run_once(b_cmd, args.timeout))

    report = evaluate_pairs(
        b_samples,
        c_samples,
        max_regression_pct=args.max_regression_pct,
        min_speedup_pct=args.min_speedup_pct,
    )
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(
            f"{report['verdict']} bench_gate: baseline_med={report['baseline']['median_ms']:.2f}ms "
            f"candidate_med={report['candidate']['median_ms']:.2f}ms "
            f"delta={report['median_delta_pct']:+.2f}% speedup={report['speedup_x']:.2f}x "
            f"pairs={report['paired_wins']}W/{report['paired_losses']}L/{report['paired_ties']}T"
        )
        for reason in report["reasons"]:
            print(f"  - {reason}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
