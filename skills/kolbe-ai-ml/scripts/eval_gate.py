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

Enforces zero-regression promotion: rejects any skill/prompt/model candidate
that drops below baseline overall, violates a per-case regression veto, or
exceeds the token overhead budget without measured lift.
"""

from __future__ import annotations

import argparse
import json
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


def evaluate(
    cases: list[dict[str, object]],
    *,
    min_lift: float = 0.0,
    veto_regression: bool = True,
    max_case_drop: float = 0.0,
    max_token_overhead_pct: float | None = None,
) -> dict[str, object]:
    if not cases:
        raise ValueError("cases list must be non-empty")

    b_scores: list[float] = []
    c_scores: list[float] = []
    diffs: list[float] = []
    wins = losses = ties = 0
    regressions: list[dict[str, object]] = []
    b_toks = c_toks = 0
    tok_pairs = 0

    for idx, row in enumerate(cases):
        cid = str(row.get("id") or f"case-{idx + 1}")
        bs = float(row["baseline_score"])
        cs = float(row["candidate_score"])
        d = cs - bs
        b_scores.append(bs)
        c_scores.append(cs)
        diffs.append(d)
        if d > 1e-9:
            wins += 1
        elif d < -1e-9:
            losses += 1
            if -d > max_case_drop + 1e-9:
                regressions.append({
                    "id": cid,
                    "baseline_score": bs,
                    "candidate_score": cs,
                    "drop": round(-d, 5),
                    "critical": bool(row.get("critical", False)),
                })
        else:
            ties += 1
        if "baseline_tokens" in row and "candidate_tokens" in row:
            b_toks += int(row["baseline_tokens"])
            c_toks += int(row["candidate_tokens"])
            tok_pairs += 1

    mean_b = statistics.fmean(b_scores)
    mean_c = statistics.fmean(c_scores)
    mean_lift = mean_c - mean_b
    med_lift = statistics.median(diffs)
    ci_lo, ci_hi = bootstrap_mean_ci(diffs)
    token_overhead_pct = ((c_toks - b_toks) / b_toks * 100.0) if (tok_pairs and b_toks > 0) else None

    reasons: list[str] = []
    if mean_lift < min_lift - 1e-9:
        reasons.append(f"mean lift {mean_lift:+.4f} below minimum required {min_lift:+.4f}")
    if veto_regression and regressions:
        ids = ", ".join(r["id"] for r in regressions[:5])
        reasons.append(f"{len(regressions)} per-case regression(s) vetoed promotion ({ids})")
    elif any(r["critical"] for r in regressions):
        ids = ", ".join(r["id"] for r in regressions if r["critical"])
        reasons.append(f"critical case regression(s) vetoed promotion ({ids})")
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
    parser.add_argument("--veto-regression", action="store_true", help="Veto promotion if any case regresses past --max-case-drop")
    parser.add_argument("--max-case-drop", type=float, default=0.0, help="Allowed per-case drop tolerance")
    parser.add_argument("--max-token-overhead-pct", type=float, default=None, help="Max allowed token overhead percentage")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    raw = json.loads(args.results.read_text(encoding="utf-8"))
    cases = raw["cases"] if isinstance(raw, dict) else raw
    report = evaluate(
        cases,
        min_lift=args.min_lift,
        veto_regression=args.veto_regression,
        max_case_drop=args.max_case_drop,
        max_token_overhead_pct=args.max_token_overhead_pct,
    )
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
