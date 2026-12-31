# SPDX-License-Identifier: AGPL-3.0-only
"""Check a mobile/desktop pair or a repeatable series of cold navigations."""
import argparse
import json
import math
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from sys import float_info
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


def number(value):
    if type(value) is int:
        return abs(value) <= float_info.max
    return type(value) is float and math.isfinite(value)


def median(samples):
    ordered = sorted(samples)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    total = ordered[mid-1] + ordered[mid]
    return total / 2 if number(total) else None


def preset(report, profile):
    """Lighthouse core/config/constants.js and core/config/desktop-config.js."""
    cfg, env = report["configSettings"], report["environment"]
    mobile = profile == "mobile"
    display = (412, 823, 1.75) if mobile else (1350, 940, 1)
    network = (150, 1638.4, 4, 562.5, 1474.56, 675) if mobile else (40, 10240, 1, 0, 0, 0)
    for group, keys, expected in (
        ("screenEmulation", ("width", "height", "deviceScaleFactor"), display),
        ("throttling", ("rttMs", "throughputKbps", "cpuSlowdownMultiplier", "requestLatencyMs",
                        "downloadThroughputKbps", "uploadThroughputKbps"), network),
    ):
        for key, want in zip(keys, expected):
            value = cfg[group][key]
            require(number(value) and math.isclose(value, want, rel_tol=1e-12), f"nonstandard {profile} {key}")
    # Lighthouse replaces the Chrome milestone in the configured agent with the host's.
    platform = "Linux; Android 11; moto g power (2022)" if mobile else "Macintosh; Intel Mac OS X 10_15_7"
    agent = (f"Mozilla/5.0 ({platform}) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/"
             + "{}.0.0.0" + (" Mobile" if mobile else "") + " Safari/537.36")
    host = re.search(r"Chrome/([1-9][0-9]*)[.]", env["hostUserAgent"])
    configured = re.search(r"Chrome/([1-9][0-9]*)[.]", cfg["emulatedUserAgent"])
    require(host and configured and cfg["emulatedUserAgent"] == agent.format(configured[1])
            and env["networkUserAgent"] == agent.format(host[1]), "unexpected user agent")


def weights(groups):
    return {key: weight for weight, names in groups.items() for key in names.split()}


# Resolved mobile and desktop navigation categories from Lighthouse
# core/config/config.js initializeConfig and core/config/default-config.js.
# Reference identities and nominal weights come from the tool, never the reports.
STOCK = {
    "performance": weights({
        30: ("total-blocking-time"),
        25: ("cumulative-layout-shift largest-contentful-paint"),
        10: ("first-contentful-paint speed-index"),
        0: ("bf-cache bootup-time cache-insight cls-culprits-insight diagnostics document-latency-insight "
            "dom-size-insight duplicated-javascript-insight final-screenshot font-display-insight "
            "forced-reflow-insight image-delivery-insight inp-breakdown-insight interactive layout-shifts "
            "lcp-breakdown-insight lcp-discovery-insight legacy-javascript-insight long-tasks main-thread-tasks "
            "mainthread-work-breakdown max-potential-fid metrics modern-http-insight "
            "network-dependency-tree-insight network-requests network-rtt network-server-latency "
            "non-composited-animations redirects render-blocking-insight resource-summary screenshot-thumbnails "
            "script-treemap-data server-response-time third-parties-insight total-byte-weight unminified-css "
            "unminified-javascript unsized-images unused-css-rules unused-javascript user-timings "
            "viewport-insight"),
    }),
    "accessibility": weights({
        10: ("aria-allowed-attr aria-hidden-body aria-required-attr aria-required-children aria-required-parent "
            "aria-roles aria-valid-attr aria-valid-attr-value button-name duplicate-id-aria image-alt "
            "input-button-name input-image-alt label meta-refresh meta-viewport select-name video-caption"),
        7: ("accesskeys aria-command-name aria-conditional-attr aria-dialog-name aria-hidden-focus "
            "aria-input-field-name aria-meter-name aria-progressbar-name aria-prohibited-attr aria-text "
            "aria-toggle-field-name aria-tooltip-name aria-treeitem-name bypass color-contrast definition-list "
            "dlitem document-title frame-title html-has-lang html-lang-valid link-in-text-block link-name list "
            "listitem object-alt tabindex target-size td-headers-attr th-has-data-cells valid-lang"),
        3: ("form-field-multiple-labels heading-order html-xml-lang-mismatch landmark-one-main skip-link"),
        1: ("aria-deprecated-role"),
        0: ("aria-allowed-role custom-controls-labels custom-controls-roles empty-heading focus-traps "
            "focusable-controls identical-links-same-purpose image-redundant-alt interactive-element-affordance "
            "label-content-name-mismatch logical-tab-order managed-focus offscreen-content-hidden "
            "table-duplicate-name table-fake-caption td-has-header use-landmarks visual-order-follows-dom"),
    }),
    "best-practices": weights({
        5: ("deprecations is-on-https third-party-cookies"),
        3: ("paste-preventing-inputs"),
        1: ("charset doctype errors-in-console geolocation-on-start image-aspect-ratio image-size-responsive "
            "inspector-issues notification-on-start redirects-http"),
        0: ("clickjacking-mitigation csp-xss has-hsts js-libraries origin-isolation trusted-types-xss "
            "valid-source-maps"),
    }),
    "seo": weights({
        4.043478260869565: ("is-crawlable"),
        1: ("canonical crawlable-anchors document-title hreflang http-status-code image-alt link-text "
            "meta-description robots-txt"),
        0: ("structured-data"),
    }),
}


def stock_profile(version):
    require(version in ("13.0.1", "12.6.1"), "unsupported Lighthouse navigation profile")
    if version == "13.0.1":
        return STOCK
    # The older version drops three audits and changes both membership and weighting.
    profile = {name: dict(refs) for name, refs in STOCK.items()}
    del profile["performance"]["inp-breakdown-insight"]
    del profile["performance"]["lcp-breakdown-insight"]
    profile["performance"].update(weights({
        0: ("critical-request-chains dom-size duplicated-javascript efficient-animated-content "
            "first-meaningful-paint font-display interaction-to-next-paint-insight "
            "largest-contentful-paint-element lcp-lazy-loaded lcp-phases-insight legacy-javascript "
            "modern-image-formats no-document-write offscreen-images prioritize-lcp-image "
            "render-blocking-resources third-party-facades third-party-summary uses-http2 uses-long-cache-ttl "
            "uses-optimized-images uses-passive-event-listeners uses-rel-preconnect uses-responsive-images "
            "uses-text-compression viewport"),
    }))
    profile["accessibility"].update(weights({
        7: ("aria-roles label select-name"),
        1: ("aria-allowed-role image-redundant-alt table-duplicate-name"),
        0: ("landmark-one-main"),
    }))
    del profile["best-practices"]["trusted-types-xss"]
    profile["best-practices"].update(weights({
        1: ("font-size viewport"),
    }))
    return profile


def scored_mode(name, key):
    # The nominally weighted Axe checks marked informative never add points.
    if key in {"bypass", "duplicate-id-aria", "form-field-multiple-labels", "th-has-data-cells", "video-caption"}:
        return "informative"
    if name == "performance":
        return "numeric"
    return "metricSavings" if key == "viewport" else "binary"


def audit_coverage(report):
    profile = stock_profile(report["lighthouseVersion"])
    for key, result in report["audits"].items():
        require(result.get("scoreDisplayMode") != "error" and not result.get("errorMessage"),
                f"audit {key!a} failed")
        if result.get("scoreDisplayMode") == "binary":
            value = result.get("score")
            require(number(value) and value in (0, 1), f"invalid binary score for {key!a}")
    absent = set().union(*profile.values()) - report["audits"].keys()
    require(not absent, f"missing stock audit results {sorted(absent)!a}")
    coverage = []
    for name, expected in profile.items():
        category = report["categories"][name]
        seen = set()
        points = total = 0
        for ref in category["auditRefs"]:
            key, weight = ref["id"], ref["weight"]
            require(isinstance(key, str) and key and key not in seen and number(weight),
                    f"invalid {name} audit reference")
            seen.add(key)
            audit = report["audits"][key]
            mode, score = audit["scoreDisplayMode"], audit["score"]
            require(audit.get("id", key) == key, f"{name} audit ID mismatch")
            reason = f"invalid {name} audit {key!a} mode, score or weight"
            # Extra inert annotations cannot replace a stock reference or earn credit.
            require(key in expected or mode == "notApplicable", reason)
            nominal = expected.get(key, 0)
            if mode == "notApplicable":
                require(score is None and weight == 0 and (
                    not nominal or name == "accessibility" or key in {
                        "redirects-http", "font-size", "robots-txt", "canonical", "image-alt", "document-title"
                    }), reason)
                continue
            if nominal:
                require(mode == scored_mode(name, key), reason)
            # core/scoring.js and core/audits/audit.js normalize non-scoring outcomes.
            if mode in ("manual", "informative"):
                require(weight == 0 and (score is None if mode == "manual" else number(score) and score == 1),
                        reason)
                continue
            require(weight == nominal and mode in ("binary", "numeric", "metricSavings")
                    and number(score) and 0 <= score <= 1, reason)
            total += weight
            points += score * weight
        missing = expected.keys() - seen
        require(not missing, f"missing {name} stock audits {sorted(missing)!a}")
        require(total > 0 and category["score"] <= math.floor(points / total * 100 + .5) / 100,
                f"{name} score unsupported by audits")
        coverage.append(frozenset(seen))
    return coverage


def capture(report, profile, now):
    cfg = report["configSettings"]
    screen = cfg["screenEmulation"]
    require(report["gatherMode"] == "navigation" and cfg["disableStorageReset"] is False
            and cfg["throttlingMethod"] == "simulate" and screen["disabled"] is False
            and screen["mobile"] is (profile == "mobile"), "need a cold simulated navigation")
    preset(report, profile)
    coverage = audit_coverage(report)
    require(all(cfg.get(key) is None for key in (
        "extraHeaders", "onlyAudits", "onlyCategories", "skipAudits", "precomputedLanternData"
    )), "use full audit coverage and unmodified requests")
    status = report["audits"]["http-status-code"]["score"]
    require(not cfg.get("blockedUrlPatterns") and not cfg.get("ignoreStatusCode")
            and report.get("runWarnings") == [] and number(status) and status == 1,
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
    return at, (tool, coverage), json.dumps(cfg, sort_keys=True, allow_nan=False)


def measure(paths, requested, target, now=None):
    now = now or datetime.now(timezone.utc)
    paired = requested is None
    require((paired and len(paths) == 2 and target is None) or
            (not paired and len(paths) >= 6 and len(paths) % 2 == 0), "use one pair or at least three series pairs")
    route = None if paired else (requested, target or requested, target or requested)
    stamps, settings, observations, failures = set(), {}, {}, []
    invalid = []
    environment = None
    for i, path in enumerate(paths):
        profile = ("mobile", "desktop")[i % 2]
        label = f"report {i+1} (expected {profile})"
        try:
            report = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique, parse_constant=invalid_constant)
            cfg = report.get("configSettings") if isinstance(report, dict) else None
            declared = cfg.get("formFactor") if isinstance(cfg, dict) else None
            if declared == profile:
                bucket, label = profile, f"{profile} report {i+1}"
            else:
                device = declared if declared in ("mobile", "desktop") else "unknown"
                bucket = label = f"unassigned report {i+1} ({device})"
            # Budget observations are evidence even if this capture later proves ineligible.
            for group, key, budgets in (("categories", "score", scores), ("audits", "numericValue", limits)):
                for name, limit in budgets.items():
                    try:
                        value = report[group][name].get(key)
                        require(number(value), "missing numeric " + name)
                    except (KeyError, TypeError, AttributeError, OverflowError, ValueError):
                        invalid.append(f"Invalid Lighthouse evidence in {label} (missing numeric {name})")
                        continue
                    low, high = (limit, 1) if group == "categories" else (0, limit)
                    if not low <= value <= high:
                        failures.append(f"{label} {name} = {value}, expected {low} to {high}")
                    observations.setdefault((bucket, name), []).append(value)
            require(declared == profile and report.get("runtimeError") is None,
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
        except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError, RecursionError) as exc:
            invalid.append(f"Invalid Lighthouse evidence in {label} ({exc})")
    if stamps and max(stamps)-min(stamps) > timedelta(minutes=30):
        invalid.append("Invalid Lighthouse evidence (recapture within one 30 minute window)")
    return observations, failures, invalid


def check(paths, requested=None, target=None, now=None):
    observations, failures, invalid = measure(paths, requested, target, now)
    if invalid:
        raise ValueError("\n".join(failures + invalid))
    return observations, failures


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", type=Path, nargs="+")
    parser.add_argument("--series", metavar="REQUESTED_URL")
    parser.add_argument("--final", metavar="EXPECTED_FINAL_URL")
    args = parser.parse_args()
    try:
        values, errors, invalid = measure(args.reports, args.series, args.final)
    except ValueError as exc:
        raise SystemExit(f"Invalid Lighthouse evidence ({exc})")
    for (device, metric), samples in values.items():
        center = median(samples)
        if center is None:
            invalid.append(f"Invalid Lighthouse evidence in {device} {metric} (unsafe median total)")
            center = "unavailable"
        print(device, metric, "median", center, "range", min(samples), max(samples))
    if errors or invalid:
        raise SystemExit("\n".join(errors + invalid))
    for device in ("mobile", "desktop"):
        print(f"OK {device} Lighthouse budgets")
