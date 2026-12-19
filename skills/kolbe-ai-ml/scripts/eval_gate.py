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
import statistics
import sys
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


def number(value: object, label: str) -> float:
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"{label} must be a finite number")
    return float(value)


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
    if number(min_lift, "min_lift") < 0:
        raise ValueError("min_lift must be nonnegative")
    if max_token_overhead_pct is not None:
        number(max_token_overhead_pct, "max_token_overhead_pct")

    seen: set[str] = set()
    b_scores: list[float] = []
    c_scores: list[float] = []
    diffs: list[float] = []
    wins = losses = ties = 0
    regressions: list[dict[str, object]] = []
    b_toks = c_toks = 0
    tok_pairs = 0

    for idx, row in enumerate(cases):
        if not isinstance(row, dict):
            raise ValueError(f"case {idx + 1} must be an object")
        cid = row.get("id")
        if not isinstance(cid, str) or not cid.strip() or cid.strip() in seen:
            raise ValueError(f"case {idx + 1} requires a unique nonblank string id")
        seen.add(cid.strip())
        bs = number(row.get("baseline_score"), "baseline_score")
        cs = number(row.get("candidate_score"), "candidate_score")
        d = number(cs - bs, "score difference")
        b_scores.append(bs)
        c_scores.append(cs)
        diffs.append(d)
        if d > 0:
            wins += 1
        elif d < 0:
            losses += 1
            regressions.append({
                "id": cid,
                "baseline_score": bs,
                "candidate_score": cs,
                "drop": round(-d, 5),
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

    if tok_pairs or max_token_overhead_pct is not None:
        if tok_pairs != len(cases) or b_toks == 0:
            raise ValueError("token comparison requires all pairs and a positive baseline total")

    mean_b = statistics.fmean(b_scores)
    mean_c = statistics.fmean(c_scores)
    mean_lift = statistics.fmean(diffs)
    med_lift = statistics.median(diffs)
    ci_lo, ci_hi = bootstrap_mean_ci(diffs)
    token_overhead_pct = ((c_toks - b_toks) / b_toks * 100.0) if (tok_pairs and b_toks > 0) else None

    reasons: list[str] = []
    if wins == 0 and not (ties == len(cases) and c_toks < b_toks):
        reasons.append("no score gain or equal-score token saving")
    if mean_lift < min_lift:
        reasons.append(f"mean lift {mean_lift:+.4f} below minimum required {min_lift:+.4f}")
    # Keep the old argument for callers, but never let False disable the veto.
    if regressions:
        ids = ", ".join(r["id"] for r in regressions[:5])
        reasons.append(f"{len(regressions)} per-case regression(s) vetoed promotion ({ids})")
    if max_token_overhead_pct is not None and token_overhead_pct is not None and token_overhead_pct > max_token_overhead_pct:
        reasons.append(
            f"token overhead +{token_overhead_pct:.1f}% exceeds budget +{max_token_overhead_pct:.1f}%"
        )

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
    parser.add_argument("--min-lift", type=float, default=0.0, help="Minimum required mean score lift")
    parser.add_argument("--veto-regression", action="store_true", help="Compatibility flag, every regression is vetoed")
    parser.add_argument("--max-case-drop", type=float, default=0.0, help="Must be zero")
    parser.add_argument("--max-token-overhead-pct", type=float, default=None, help="Max allowed token overhead percentage")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    try:
        raw = json.loads(args.results.read_text(encoding="utf-8"))
        cases = raw.get("cases") if isinstance(raw, dict) else raw
        report = evaluate(
            cases,
            min_lift=args.min_lift,
            veto_regression=args.veto_regression,
            max_case_drop=args.max_case_drop,
            max_token_overhead_pct=args.max_token_overhead_pct,
        )
    except (OSError, ValueError, OverflowError, RecursionError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(report, indent=2))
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
