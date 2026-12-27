# SPDX-License-Identifier: AGPL-3.0-only
"""Check a mobile/desktop pair or a repeatable series of cold navigations."""
import argparse
import json
import math
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import median
from urllib.parse import urlsplit

scores = {"performance": .95, "accessibility": 1, "best-practices": 1, "seo": 1}
limits = {"largest-contentful-paint": 2000, "cumulative-layout-shift": .05, "total-blocking-time": 200}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    fields = dict(pairs)
    require(len(fields) == len(pairs), "duplicate report key")
    return fields


def invalid_constant(value):
    raise ValueError("non-finite JSON value")


def valid_url(url):
    p = urlsplit(url)
    return (p.scheme in ("http", "https") and p.hostname and p.username is None and p.password is None
            and p.port != 0 and not re.search(r"[\s\\\x00-\x1f]", url))


def positive(value):
    return type(value) in (float, int) and math.isfinite(value) and value > 0


def capture(report, profile, now):
    cfg = report["configSettings"]
    screen, net = cfg["screenEmulation"], cfg["throttling"]
    require(report["gatherMode"] == "navigation" and cfg["disableStorageReset"] is False
            and cfg["throttlingMethod"] == "simulate" and screen["disabled"] is False
            and screen["mobile"] is (profile == "mobile"), "need a cold simulated navigation")
    require(all(positive(screen[k]) for k in ("width", "height", "deviceScaleFactor"))
            and all(positive(net[k]) for k in ("rttMs", "throughputKbps", "cpuSlowdownMultiplier")),
            "missing display or throttling settings")
    require(all(cfg.get(key) is None for key in (
        "extraHeaders", "onlyAudits", "onlyCategories", "skipAudits", "precomputedLanternData"
    )), "use full audit coverage and unmodified requests")
    status = report["audits"]["http-status-code"]["score"]
    require(not cfg.get("blockedUrlPatterns") and not cfg.get("ignoreStatusCode")
            and report.get("runWarnings") == [] and positive(status) and status == 1,
            "resolve page errors, blocked resources or warnings")
    stamp = report["fetchTime"]
    require(isinstance(stamp, str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?Z", stamp),
            "expected a UTC navigation time")
    at = datetime.fromisoformat(stamp[:-1] + "+00:00")
    require(-timedelta(minutes=1) <= now-at <= timedelta(hours=24), "stale capture or clock skew")
    # These are the only differences in a standard desktop vs mobile preset.
    per_device = {"screenEmulation", "formFactor", "throttling", "emulatedUserAgent"}
    common = {key: val for key, val in cfg.items() if key not in per_device}
    tool = (report["lighthouseVersion"], report["environment"]["hostUserAgent"], cfg["locale"],
            json.dumps(common, sort_keys=True, allow_nan=False))
    require(all(isinstance(v, str) and v.strip() for v in tool), "missing test environment")
    return at, tool, json.dumps(cfg, sort_keys=True, allow_nan=False)


def check(paths, requested=None, target=None, now=None):
    now = now or datetime.now(timezone.utc)
    paired = requested is None
    require((paired and len(paths) == 2 and target is None) or
            (not paired and len(paths) >= 6 and len(paths) % 2 == 0), "use one pair or at least three series pairs")
    route = None if paired else (requested, target or requested, target or requested)
    stamps, settings, observations, failures = set(), {}, {}, []
    environment = None
    for i, path in enumerate(paths):
        profile = ("mobile", "desktop")[i % 2]
        report = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique, parse_constant=invalid_constant)
        require(report.get("runtimeError") is None and report["configSettings"]["formFactor"] == profile,
                f"report {i+1} must be a successful {profile} run")
        urls = tuple(report.get(k, report["finalUrl"]) if paired else report[k]
                     for k in ("requestedUrl", "finalUrl", "finalDisplayedUrl"))
        require(all(map(valid_url, urls)) and (route is None or route == urls), "unexpected page or redirect")
        route = urls
        if not paired:
            when, tool, cfg = capture(report, profile, now)
            require(when not in stamps and tool == (environment or tool)
                    and settings.setdefault(profile, cfg) == cfg, "repeated capture or changed environment")
            stamps.add(when)
            environment = tool
        for group, key, budgets in (("categories", "score", scores), ("audits", "numericValue", limits)):
            for name, limit in budgets.items():
                value = report[group][name][key]
                low, high = (limit, 1) if group == "categories" else (0, limit)
                require(type(value) in (float, int) and math.isfinite(value), "missing numeric " + name)
                if not low <= value <= high:
                    failures.append(f"{profile} report {i+1} {name} = {value}, expected {low} to {high}")
                observations.setdefault((profile, name), []).append(value)
    if stamps:
        require(max(stamps)-min(stamps) <= timedelta(minutes=30), "recapture within one 30 minute window")
    return observations, failures


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", type=Path, nargs="+")
    parser.add_argument("--series", metavar="REQUESTED_URL")
    parser.add_argument("--final", metavar="EXPECTED_FINAL_URL")
    args = parser.parse_args()
    try:
        values, errors = check(args.reports, args.series, args.final)
        for (device, metric), samples in values.items():
            print(device, metric, "median", median(samples), "range", min(samples), max(samples))
        if errors:
            raise SystemExit("\n".join(errors))
        for device in ("mobile", "desktop"):
            print(f"OK {device} Lighthouse budgets")
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError, RecursionError) as exc:
        raise SystemExit(f"Invalid Lighthouse evidence ({exc})")
