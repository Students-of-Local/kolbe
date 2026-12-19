#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Interleaved paired A/B performance benchmark gate (kolbe-perf).

Pure Python 3 stdlib. Reduces cache/thermal bias by alternating baseline and
candidate runs (A/B, B/A) after warmup, then checks median and p95 latency
against a strict zero-regression threshold.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import shlex
import statistics
import subprocess
import sys
import time
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path


def quantiles(values, exact):
    """Sort once. Interpolate integer readings before any conversion to float."""
    xs = sorted(values)
    n = len(xs) - 1

    def at(pct):
        if exact:
            i, part = divmod(n * pct, 100)
            lo, hi = Fraction(xs[i]), Fraction(xs[min(i + 1, n)])
            return lo + (hi - lo) * part / 100
        if pct == 50:
            return xs[n // 2] if n % 2 == 0 else (xs[n // 2] + xs[n // 2 + 1]) / 2
        k = n * (pct / 100)
        i = math.floor(k)
        return xs[i] + (xs[math.ceil(k)] - xs[i]) * (k - i)

    return at(50), at(95)


def report_ms(value):
    if isinstance(value, Fraction) and value.denominator == 1:
        return value.numerator
    return round(float(value), 4)


def run_once(cmd: list[str], timeout_s: float) -> tuple[float, bytes]:
    t0 = time.perf_counter()
    proc = subprocess.run(cmd, capture_output=True, timeout=timeout_s, check=False)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace")[:400]
        raise RuntimeError(f"Command failed (exit {proc.returncode}): {' '.join(cmd)}\n{err}")
    return elapsed_ms, proc.stdout


def output_digest(raw: bytes, sort_lines: bool = False) -> tuple[str, int]:
    if sort_lines:
        lines = sorted(raw.splitlines())
        normalized = b"\n".join(lines) + (b"\n" if raw.endswith(b"\n") and lines else b"")
    else:
        normalized = raw
    return hashlib.sha256(normalized).hexdigest(), len(raw)


def pair(b_cmd, c_cmd, timeout_s, *, reverse, verify, sort_lines):
    """Keep each time with its own output. Compare only after both timers stop."""
    def sample(cmd):
        elapsed, output = run_once(cmd, timeout_s)
        return elapsed, output if verify else None

    first = sample(c_cmd if reverse else b_cmd)
    second = sample(b_cmd if reverse else c_cmd)
    (b_ms, b_out), (c_ms, c_out) = (second, first) if reverse else (first, second)
    parity = compare_output(b_out, c_out, sort_lines) if verify else None
    return b_ms, c_ms, parity


def check_parity(
    b_cmd: list[str],
    c_cmd: list[str],
    timeout_s: float,
    sort_lines: bool = False,
) -> dict[str, object]:
    return pair(b_cmd, c_cmd, timeout_s, reverse=False, verify=True, sort_lines=sort_lines)[2]


def compare_output(b_out: bytes, c_out: bytes, sort_lines: bool) -> dict[str, object]:
    b_hash, b_bytes = output_digest(b_out, sort_lines=sort_lines)
    c_hash, c_bytes = output_digest(c_out, sort_lines=sort_lines)
    return {
        "ok": b_hash == c_hash,
        "sorted": sort_lines,
        "baseline_sha256": b_hash,
        "candidate_sha256": c_hash,
        "baseline_bytes": b_bytes,
        "candidate_bytes": c_bytes,
    }


def samples(values, label: str) -> list[float]:
    if not isinstance(values, list) or not values:
        raise ValueError(f"{label} must be a non-empty list")
    result = []
    for i, value in enumerate(values):
        try:
            ms = value
            if isinstance(value, str):
                ms = float(value)
                if ms.is_integer() and ms > 0:
                    decimal = Decimal(value)
                    if decimal == decimal.to_integral_value():
                        ms = int(decimal)
        except (ValueError, OverflowError, InvalidOperation):
            ms = math.nan
        if type(ms) not in (int, float) or not 0 < ms <= sys.float_info.max:
            raise ValueError(f"{label}[{i}] must be positive and finite")
        result.append(ms)
    return result


def percentage(text: str) -> Fraction:
    try:
        limit = float(text)
        decimal = Decimal(text)
        if not math.isfinite(limit) or (limit == 0 and decimal != 0):
            raise ValueError
        return Fraction(decimal) if limit else Fraction(0)
    except (InvalidOperation, OverflowError, ValueError):
        raise argparse.ArgumentTypeError("invalid or unrepresentable percentage") from None


def recording_object(pairs):
    record = dict(pairs)
    if len(record) != len(pairs):
        raise ValueError("duplicate key in timing recording")
    return record


def check_limits(regression: float, speedup: float) -> None:
    for limit in (regression, speedup):
        if type(limit) not in (int, float, Fraction) or not 0 <= limit <= sys.float_info.max:
            raise ValueError("percentage limits must be finite and nonnegative")
    if regression > sys.float_info.max / 2:
        raise ValueError("p95 limit exceeds the supported range")


def evaluate_pairs(
    baseline_ms: list[float],
    candidate_ms: list[float],
    max_regression_pct: float = 2.0,
    min_speedup_pct: float = 0.0,
) -> dict[str, object]:
    check_limits(max_regression_pct, min_speedup_pct)
    baseline_ms = samples(baseline_ms, "baseline_ms")
    candidate_ms = samples(candidate_ms, "candidate_ms")
    if len(baseline_ms) != len(candidate_ms):
        raise ValueError("baseline_ms and candidate_ms must be non-empty and equal length")

    exact = any(type(t) is int for side in (baseline_ms, candidate_ms) for t in side)
    b_med, b_p95 = quantiles(baseline_ms, exact)
    c_med, c_p95 = quantiles(candidate_ms, exact)
    med_delta_pct = (c_med - b_med) / b_med * 100
    p95_delta_pct = (c_p95 - b_p95) / b_p95 * 100
    speedup = b_med / c_med
    try:
        b_mean, c_mean = statistics.fmean(baseline_ms), statistics.fmean(candidate_ms)
        if not all(map(math.isfinite, (med_delta_pct, p95_delta_pct, speedup, b_mean, c_mean))):
            raise ValueError("nonfinite benchmark summary")
    except OverflowError as exc:
        raise ValueError("benchmark summary exceeds the supported range") from exc
    wins = sum(1 for b, c in zip(baseline_ms, candidate_ms) if c < b)
    losses = sum(1 for b, c in zip(baseline_ms, candidate_ms) if c > b)
    ties = len(baseline_ms) - wins - losses

    reasons: list[str] = []
    # Compare integer ratios with the decimal spelling of the configured limit.
    def threshold(value):
        if not exact:
            return float(value)
        return Fraction(str(value)) if type(value) is float else value

    limit, goal = threshold(max_regression_pct), threshold(min_speedup_pct)
    if med_delta_pct > limit:
        reasons.append(f"median regressed by {float(med_delta_pct):.2f}% (limit +{float(limit):.2f}%)")
    if p95_delta_pct > limit * 2:
        reasons.append(f"p95 regressed by {float(p95_delta_pct):.2f}% (limit +{float(limit * 2):.2f}%)")
    improvement_pct = -med_delta_pct
    if goal > 0 and improvement_pct < goal:
        reasons.append(f"median improvement {float(improvement_pct):.2f}% below required {float(goal):.2f}%")

    return {
        "ok": len(reasons) == 0,
        "verdict": "PROMOTE" if len(reasons) == 0 else "REJECT",
        "runs": len(baseline_ms),
        "baseline": {
            "median_ms": report_ms(b_med),
            "mean_ms": round(b_mean, 4),
            "p95_ms": report_ms(b_p95),
        },
        "candidate": {
            "median_ms": report_ms(c_med),
            "mean_ms": round(c_mean, 4),
            "p95_ms": report_ms(c_p95),
        },
        "median_delta_pct": round(float(med_delta_pct), 3),
        "p95_delta_pct": round(float(p95_delta_pct), 3),
        "speedup_x": round(float(speedup), 4),
        "paired_wins": wins,
        "paired_losses": losses,
        "paired_ties": ties,
        "reasons": reasons,
    }


def parity_failure(as_json, result, phase, index):
    reason = (f"{phase} pair {index}: stdout sha256 mismatch: "
              f"baseline={result['baseline_sha256'][:12]} ({result['baseline_bytes']}B) vs "
              f"candidate={result['candidate_sha256'][:12]} ({result['candidate_bytes']}B)")
    if as_json:
        print(json.dumps({"ok": False, "verdict": "PARITY_FAIL", "phase": phase,
                          "pair": index, "parity": result, "reasons": [reason]}, indent=2))
    else:
        print(f"PARITY_FAIL bench_gate: {reason}")
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Paired interleaved performance benchmark gate (kolbe-perf).")
    parser.add_argument("--baseline", help="Baseline shell command (parsed safely with shlex.split)")
    parser.add_argument("--candidate", help="Candidate shell command (parsed safely with shlex.split)")
    parser.add_argument("--input", type=Path, help="Pre-recorded JSON with baseline_ms and candidate_ms lists")
    parser.add_argument("--runs", type=int, default=11, help="Number of paired benchmark iterations")
    parser.add_argument("--warmup", type=int, default=2, help="Warmup iterations per command")
    parser.add_argument("--timeout", type=float, default=60.0, help="Per-run timeout in seconds")
    parser.add_argument("--max-regression-pct", type=percentage, default=2.0, help="Max allowed median slowdown pct")
    parser.add_argument("--min-speedup-pct", type=percentage, default=0.0, help="Minimum required median speedup pct")
    parser.add_argument("--check-parity", action="store_true", help="Compare stdout before timing and for every warmup and measured pair")
    parser.add_argument("--parity-sort", action="store_true", help="Sort stdout lines before hashing parity")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    try:
        check_limits(args.max_regression_pct, args.min_speedup_pct)
        if args.runs < 1 or args.warmup < 0 or not (0 < args.timeout < math.inf):
            parser.error("need positive runs, nonnegative warmup and a positive finite timeout")
        if args.parity_sort and not args.check_parity:
            parser.error("--parity-sort requires --check-parity")
        parity = None
        if args.input:
            if args.check_parity:
                parser.error("recorded timings cannot prove stdout parity")
            try:
                data = json.loads(args.input.read_text(encoding="utf-8"), object_pairs_hook=recording_object)
            except RecursionError:
                parser.error("recording nested too deeply")
            if not isinstance(data, dict):
                parser.error("expected an object with baseline_ms and candidate_ms")
            b_samples, c_samples = data.get("baseline_ms"), data.get("candidate_ms")
        else:
            b_cmd, c_cmd = shlex.split(args.baseline or ""), shlex.split(args.candidate or "")
            if not b_cmd or not c_cmd:
                parser.error("provide --input JSON or both --baseline and --candidate")
            b_samples, c_samples = [], []
            phases = (("preflight", int(args.check_parity)), ("warmup", args.warmup), ("measurement", args.runs))
            for phase, count in phases:
                for i in range(count):
                    b_ms, c_ms, result = pair(
                        b_cmd, c_cmd, args.timeout, reverse=phase == "measurement" and i % 2 == 1,
                        verify=args.check_parity, sort_lines=args.parity_sort,
                    )
                    if result is not None and not result["ok"]:
                        return parity_failure(args.json, result, phase, i + 1)
                    if phase == "preflight":
                        parity = result
                    if phase == "measurement":
                        b_samples.append(b_ms)
                        c_samples.append(c_ms)
        report = evaluate_pairs(b_samples, c_samples, args.max_regression_pct, args.min_speedup_pct)
    except (ValueError, OverflowError, OSError) as exc:
        parser.error(str(exc))
    if parity is not None:
        report["parity"] = parity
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
