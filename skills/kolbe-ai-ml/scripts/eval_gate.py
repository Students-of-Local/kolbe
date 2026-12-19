#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Paired baseline-vs-candidate zero-regression evaluation gate (kolbe-ai-ml).

Pure Python 3 stdlib. Evaluates paired held-out cases where each entry records:
  {
    "id": "case-1",
    "baseline_score": 0.70,
    "candidate_score": 0.90,
    "baseline_tokens": 1200,      // optional
    "candidate_tokens": 1350,     // optional
    "critical": true              // optional
  }

Promote only a measured win with no individual losses and within budget.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import re
import statistics
import sys
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path


def bootstrap_mean_ci(diffs: list[float], n_boot: int = 1000, seed: int = 42) -> tuple[float, float]:
    if not diffs:
        return (0.0, 0.0)
    rng = random.Random(seed)
    n = len(diffs)
    means = sorted(
        sum(diffs[rng.randrange(n)] for _ in range(n)) / n
        for _ in range(n_boot)
    )
    lo = means[int(0.025 * n_boot)]
    hi = means[min(n_boot - 1, int(0.975 * n_boot))]
    return (round(lo, 5), round(hi, 5))


def number(value: object, label: str) -> Fraction:
    if type(value) not in (int, float, Decimal):
        raise ValueError(f"{label} must be a number")
    decimal = Decimal(str(value))
    if not decimal.is_finite() or not -300 <= decimal.adjusted() <= 300:
        raise ValueError(f"{label} must be finite with decimal exponent in [-300, 300]")
    return Fraction(decimal)


def threshold(text: str) -> Decimal:
    if not re.fullmatch(r"[+-]?(?:[0-9]+(?:[.][0-9]*)?|[.][0-9]+)(?:[eE][+-]?[0-9]+)?", text):
        raise argparse.ArgumentTypeError("expected a decimal threshold")
    return Decimal(text)


def unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON field in evaluation input")
    return result


def reject_constant(value: str):
    raise ValueError(f"invalid JSON constant {value}")


def evaluate(
    cases: list[dict[str, object]],
    *,
    min_lift: float = 0.0,
    veto_regression: bool = True,
    max_case_drop: float = 0.0,
    max_token_overhead_pct: float | None = None,
) -> dict[str, object]:
    if not isinstance(cases, list) or not cases:
        raise ValueError("cases list must be non-empty")

    if number(max_case_drop, "max_case_drop") != 0:
        raise ValueError("max_case_drop must be zero, every case is protected")
    minimum = number(min_lift, "min_lift")
    if minimum < 0:
        raise ValueError("min_lift must be nonnegative")
    if max_token_overhead_pct is not None:
        budget = number(max_token_overhead_pct, "max_token_overhead_pct")

    seen: set[str] = set()
    b_scores: list[float] = []
    c_scores: list[float] = []
    diffs: list[float] = []
    total_lift = Fraction(0)
    wins = losses = ties = 0
    regressions: list[dict[str, object]] = []
    b_toks = c_toks = 0
    tok_pairs = 0
    over_budget: list[str] = []

    for idx, row in enumerate(cases):
        if not isinstance(row, dict):
            raise ValueError(f"case {idx + 1} must be an object")
        cid = row.get("id")
        if not isinstance(cid, str) or not cid.isprintable() or not cid.strip() or cid.strip() in seen:
            raise ValueError(f"case {idx + 1} requires a unique nonblank string id")
        seen.add(cid.strip())
        bs = number(row.get("baseline_score"), "baseline_score")
        cs = number(row.get("candidate_score"), "candidate_score")
        # Decimal spellings preserve thresholds like 0.7 - 0.6. For mixed
        # Python numeric types, preserve native ordering if conversion changes it.
        before, after = row["baseline_score"], row["candidate_score"]
        if (cs < bs, cs > bs) != (after < before, after > before):
            bs, cs = Fraction(before), Fraction(after)
        d = cs - bs
        total_lift += d
        b_scores.append(float(bs))
        c_scores.append(float(cs))
        diffs.append(float(d))
        if d > 0:
            wins += 1
        elif d < 0:
            losses += 1
            regressions.append({
                "id": cid,
                "baseline_score": float(bs),
                "candidate_score": float(cs),
                "drop": float(-d),
                "critical": bool(row.get("critical", False)),
            })
        else:
            ties += 1
        if "baseline_tokens" in row or "candidate_tokens" in row:
            bt, ct = row.get("baseline_tokens"), row.get("candidate_tokens")
            if type(bt) is not int or type(ct) is not int or min(bt, ct) < 0:
                raise ValueError("token counts must be paired nonnegative integers")
            b_toks += bt
            c_toks += ct
            tok_pairs += 1
            if max_token_overhead_pct is not None and (ct - bt) * 100 > budget * bt:
                over_budget.append(cid)

    if tok_pairs and tok_pairs != len(cases):
        raise ValueError("token comparison requires all pairs")
    if max_token_overhead_pct is not None and not b_toks:
        raise ValueError("percentage budget requires a positive baseline token total")

    mean_b = statistics.fmean(b_scores)
    mean_c = statistics.fmean(c_scores)
    mean_lift = float(total_lift / len(cases))
    med_lift = statistics.median(diffs)
    ci_lo, ci_hi = bootstrap_mean_ci(diffs)
    token_overhead_pct = ((c_toks - b_toks) / b_toks * 100.0) if (tok_pairs and b_toks > 0) else None

    if token_overhead_pct is not None and not math.isfinite(token_overhead_pct):
        raise ValueError("token overhead cannot be represented as a finite percentage")

    reasons: list[str] = []
    if wins == 0 and not (ties == len(cases) and c_toks < b_toks):
        reasons.append("no score gain or equal-score token saving")
    if total_lift < minimum * len(cases):
        reasons.append(f"mean lift {mean_lift:+.4f} below minimum required {min_lift:+.4f}")
    # Keep the old argument for callers, but never let False disable the veto.
    if regressions:
        ids = ", ".join(r["id"] for r in regressions[:5])
        reasons.append(f"{len(regressions)} per-case regression(s) vetoed promotion ({ids})")
    # Bounding every pair also bounds the sum. A zero baseline cannot grow.
    if over_budget:
        reasons.append(f"token overhead exceeds budget on {len(over_budget)} case(s) ({', '.join(over_budget[:5])})")

    return {
        "ok": len(reasons) == 0,
        "verdict": "PROMOTE" if len(reasons) == 0 else "REJECT",
        "cases": len(cases),
        "baseline_mean": round(mean_b, 5),
        "candidate_mean": round(mean_c, 5),
        "mean_lift": round(mean_lift, 5),
        "median_lift": round(med_lift, 5),
        "bootstrap_95ci": [ci_lo, ci_hi],
        "wins": wins,
        "losses": losses,
        "ties": ties,
        "token_overhead_pct": round(token_overhead_pct, 2) if token_overhead_pct is not None else None,
        "regressions": regressions,
        "reasons": reasons,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Paired zero-regression eval gate (kolbe-ai-ml).")
    parser.add_argument("--results", required=True, type=Path, help="JSON file containing list of paired cases or {cases: [...]}")
    parser.add_argument("--min-lift", type=threshold, default=0.0, help="Minimum required mean score lift")
    parser.add_argument("--veto-regression", action="store_true", help="Compatibility flag, every regression is vetoed")
    parser.add_argument("--max-case-drop", type=threshold, default=0.0, help="Must be zero")
    parser.add_argument("--max-token-overhead-pct", type=threshold, default=None, help="Max token overhead percentage for each pair and the total")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    try:
        args = parser.parse_args(argv)
        raw = json.loads(args.results.read_text(encoding="utf-8"), parse_float=Decimal,
                         parse_constant=reject_constant, object_pairs_hook=unique_fields)
        cases = raw.get("cases") if isinstance(raw, dict) else raw
        report = evaluate(
            cases,
            min_lift=args.min_lift,
            veto_regression=args.veto_regression,
            max_case_drop=args.max_case_drop,
            max_token_overhead_pct=args.max_token_overhead_pct,
        )
    except (OSError, ValueError, InvalidOperation, OverflowError, RecursionError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(report, indent=2, allow_nan=False))
    else:
        print(
            f"{report['verdict']} eval_gate: n={report['cases']} baseline={report['baseline_mean']:.4f} "
            f"candidate={report['candidate_mean']:.4f} lift={report['mean_lift']:+.4f} "
            f"95%CI={report['bootstrap_95ci']} ({report['wins']}W/{report['losses']}L/{report['ties']}T)"
        )
        for reason in report["reasons"]:
            print(f"  - {reason}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
