# SPDX-License-Identifier: AGPL-3.0-only
"""Check a mobile and desktop Lighthouse navigation report for one page."""
import json
import re
import sys
from pathlib import Path

scores = {"performance": .95, "accessibility": 1, "best-practices": 1, "seo": 1}
limits = {"largest-contentful-paint": 2000, "cumulative-layout-shift": .05, "total-blocking-time": 200}
if len(sys.argv) != 3:
    sys.exit("Usage: python3 check_lighthouse.py mobile.json desktop.json")

page = None
for profile, path in zip(("mobile", "desktop"), sys.argv[1:]):
    try:
        report = json.loads(Path(path).read_text(encoding="utf-8"))
        if report.get("runtimeError") is not None or report["configSettings"]["formFactor"] != profile:
            sys.exit(f"{path}: rerun Lighthouse successfully in {profile} mode")
        route = tuple(report.get(k, report["finalUrl"]) for k in ("requestedUrl", "finalUrl", "finalDisplayedUrl"))
        if (page and page != route) or any(not isinstance(u, str) or not re.match(r"https?://[^/?#\s]+", u) for u in route):
            sys.exit(f"{path}: both reports must reach the same URL")
        page = route
        for group, key, budgets in (("categories", "score", scores), ("audits", "numericValue", limits)):
            for name, limit in budgets.items():
                value = report[group][name][key]
                low, high = (limit, 1) if group == "categories" else (0, limit)
                if type(value) not in (float, int) or not low <= value <= high:
                    sys.exit(f"{profile}: {name} = {value!r}, expected {low} to {high}. Inspect {path}")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        sys.exit(f"{path}: incomplete Lighthouse report ({error})")
    print(f"OK {profile} Lighthouse budgets")
