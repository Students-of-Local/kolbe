# SPDX-License-Identifier: MIT
"""Exercise the page audit at exact CSS viewport widths in isolated headless Chrome."""
import html
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

AUDIT = Path(__file__).resolve().parents[1] / "skills/kolbe-web/scripts/review_web.js"


class ReviewWebTests(unittest.TestCase):
    @patch.dict(os.environ, CHROME_BIN="test-browser")
    @patch.object(subprocess, "run")
    def test_keychain_isolation_for_mac_test_profiles(self, run):
        run.return_value.stdout = '<body>[{"width":390},{"width":1280}]</body>'
        for platform in ("darwin", "linux"):
            with self.subTest(platform=platform), patch.object(sys, "platform", platform):
                self.review("<p>Fixture</p>")
                args = run.call_args.args[0]
                self.assertEqual("--use-mock-keychain" in args, platform == "darwin")
                self.assertTrue(any(arg.startswith("--user-data-dir=") for arg in args))

    def test_glyph_rotation_precedes_screen_scaling(self):
        phone, desktop = self.review("""<svg width="360" height="470">
          <g transform="scale(.5 2)" font-size="10">
            <text x="36" y="24" id="turn" rotate="90">Coast</text>
            <text x="36" y="51" id="list" rotate="0 90 0">East</text>
            <text x="36" y="77" rotate="-90"><tspan id="inherited">Hill</tspan></text>
            <text x="36" y="100" id="vertical" writing-mode="vertical-rl">Route</text>
            <text x="36" y="153" rotate="0 90">A<tspan id="child">B</tspan></text>
            <text x="36" y="178" rotate="90"><tspan rotate="0">Upright</tspan></text>
            <text x="36" y="202">A<tspan id="spaced" rotate="0 90"> B</tspan></text>
            <text x="210" y="202">A<tspan rotate="90 0"> C</tspan></text>
          </g>
          <text x="100" y="50" font-size="10" rotate="90" transform="scale(2 .5)">Wide</text>
          <text id="lean" font-size="16" rotate="45" transform="matrix(1 0 .6 .8 165 135)">Bank</text>
          <text id="css" font-size="18" rotate="90" style="transform:translate(190px,240px) scale(.5,1)">Tree</text>
        </svg>""")
        self.assertEqual(phone["smallCount"], 8)
        self.assertEqual([f["what"] for f in phone["small"]],
                         ["text#turn", "text#list", "tspan#inherited", "text#vertical",
                          "tspan#child", "tspan#spaced", "text#lean", "text#css"])
        for finding, px in zip(phone["small"], [5, 5, 5, 5, 5, 5, 16 * (0.4 ** .5), 9]):
            self.assertAlmostEqual(finding["px"], px, places=5)
        self.assertEqual(desktop["smallCount"], 0)

    def test_preserved_svg_spaces_keep_their_rotation_indexes(self):
        phone, desktop = self.review("""<svg width="360" height="180">
          <g transform="scale(.5 2)" font-size="10">
            <text x="30" y="24" id="after" style="white-space:break-spaces" rotate="0 0 0 90">A  B</text>
            <text x="30" y="52" id="space" style="white-space:break-spaces" rotate="0 0 90 0">A  B</text>
          </g>
        </svg>""")
        self.assertEqual([(f["what"], f["px"]) for f in phone["small"]], [("text#after", 5)])
        self.assertEqual(desktop["smallCount"], 0)

    def test_collapsed_space_run_before_rotated_span(self):
        phone, desktop = self.review("""<svg width="360" height="190">
          <text font-size="10" transform="scale(.5 2)">A   <tspan rotate="90">B</tspan></text>
          <g font-size="10" transform="scale(.5 2)">
            <text y="35" rotate="0 0 90 0 0">A <!--split-->  <tspan id="short">B</tspan></text>
            <text y="60" rotate="0 0 90 0 0" xml:space="preserve">A <!--split-->  <tspan>B</tspan></text>
          </g>
        </svg>""")
        self.assertEqual([(f["what"], f["px"]) for f in phone["small"]], [("tspan", 5), ("tspan#short", 5)])
        self.assertEqual(desktop["smallCount"], 0)

    def test_reused_text_whitespace_in_both_orders(self):
        uses = ['<use href="#label" id="short" y="20"/>',
                '<use href="#label" style="white-space:pre" y="40"/>']
        for order in (uses, uses[::-1]):
            phone, desktop = self.review("""<svg width="360" height="220">
              <defs display="none">
                <text id="label" style="white-space:inherit" rotate="0 0 90 0 0">A   B</text>
                <text id="plain" rotate="0 0 90 0 0">A   B</text>
              </defs>
              <g transform="scale(.5 2)" font-size="10">
                <use href="#plain" id="default" y="60" style="white-space:pre"/>
              """ + "".join(order) + "</g></svg>")
            self.assertEqual([(f["what"], f["px"]) for f in phone["small"]], [("use#default", 5), ("use#short", 5)])
            self.assertEqual(desktop["smallCount"], 0)

    def test_direct_svg_text_instances(self):
        phone, desktop = self.review("""<svg width="360" height="320">
          <defs font-size="28" fill="none">
            <text id="label" font-size="20" y="30">Revenue</text>
            <text id="plain" y="30">Unit</text>
            <text id="turned" transform="rotate(90)" font-size="18" y="0">Axis</text>
            <text id="blank" fill="none" font-size="8" y="30">Blank</text>
            <text id="unused" font-size="7" y="30">Hidden</text>
            <text id="half" style="scale: .5" font-size="20">Local</text>
            <text id="side" style="rotate: 90deg" font-size="18">Top</text>
            <text id="ink" visibility="visible" font-size="9">Key</text>
          </defs>
          <defs display="none">
            <text id="glyph" font-size="10" rotate="90">Axis</text>
          </defs>
          <use id="first" href="#label" transform="scale(.5)"/>
          <use id="second" href="#label" transform="translate(140 50) scale(.5)"/>
          <use href="#label" y="60" font-size="8"/>
          <use id="third" href="#plain" font-size="9" y="100"/>
          <use id="axis" href="#turned" transform="translate(210 140) scale(.5 2)"/>
          <use href="#blank" fill="black"/><use href="#plain" font-size="9" fill="none"/>
          <use href="#label" transform="scale(.5)" opacity="0"/>
          <use id="scale" href="#half" x="10" y="180"/>
          <use id="rotate" href="#side" transform="translate(90 180) scale(.5 2)"/>
          <use id="angle" href="#glyph" transform="translate(140 180) scale(.5 2)"/>
          <use href="#glyph" transform="translate(140 270) scale(2 .5)"/>
          <use id="shown" href="#ink" y="290" visibility="hidden"/>
          <use href="#plain" font-size="9" y="310" visibility="hidden"/>
        </svg>""")
        self.assertEqual([(f["what"], f["px"]) for f in phone["small"]],
                         [("use#first", 10), ("use#second", 10), ("use#third", 9), ("use#axis", 9),
                          ("use#scale", 10), ("use#rotate", 9), ("use#angle", 5), ("use#shown", 9)])
        self.assertEqual(phone["smallCount"], 8)
        first, second = (f["box"] for f in phone["small"][:2])
        self.assertEqual([b - a for a, b in zip(first, second)], [140, 50, 0, 0])
        self.assertEqual(desktop["smallCount"], 0)

    def test_rendered_svg_labels(self):
        phone, desktop = self.review("""
          <svg width="100%" viewBox="0 0 780 400">
            <title>Overview</title><desc>Routes by rail</desc>
            <defs><text font-size="8">Unused</text>
              <linearGradient id="ink"><stop stop-color="navy"/><stop offset="1" stop-color="teal"/></linearGradient>
              <linearGradient id="blank"><stop stop-opacity="0"/><stop offset="1" stop-color="transparent"/></linearGradient>
            </defs>
            <text x="10" y="30" id="stop" font-size="18" aria-hidden="true">Depot</text>
            <text x="10" y="60" font-size="24">West <tspan id="bay" font-size="20">Bay</tspan></text>
            <g transform="translate(100 90) scale(.5 1)">
              <text id="east" font-size="32" transform="rotate(90)">East</text>
            </g>
            <g transform="translate(200 90) rotate(90)">
              <text font-size="32" transform="scale(.5 1)">North</text>
            </g>
            <text x="300" y="90" id="dock" font-size="16" fill="none" stroke="black">Dock</text>
            <text x="10" y="120" font-size="8" transform="scale(3)">Gate</text>
            <g font-size="8" transform="translate(120 240)">
              <text fill="none" font-family="AuditGhost" color="white">Unpainted</text><text fill-opacity="0">Transparent</text>
              <text fill="url(#missing) transparent">Missing</text><text fill="url(#blank) black">Blank</text>
              <text opacity="0">Hidden</text><text visibility="hidden">Invisible</text>
              <text fill="transparent">Empty</text>
              <text fill="oklch(50% 0.1 30 / 0)">Hidden fill</text>
              <text fill="none" stroke="color(display-p3 1 0 0 / 0)">Hidden stroke</text>
              <text fill="none" stroke="black" stroke-width="0">Zero width</text>
            </g>
            <text transform="matrix(1 -.75 .75 1 340 165)" id="hill" font-size="16" fill="oklch(50% 0.1 30)">Hill</text>
            <text transform="matrix(1 -.75 .75 1 540 165)" font-size="20">Summit</text>
            <text x="340" y="208" id="pier" font-size="18" fill="url(#ink) transparent">Pier</text>
            <text x="540" y="208" id="park" font-size="16" fill="url(#absent) green">Park</text>
          </svg>
          <p id="note" style="font-size:11px">Timetable</p>
        """)
        for report in (phone, desktop):
            self.assertIn("AuditGhost", report["families"])
            self.assertEqual(report["contrastCount"], 1)
        self.assertEqual(phone["smallCount"], 8)
        self.assertEqual([(f["what"].split()[0], f["px"]) for f in phone["small"]],
                         [("text#stop", 9), ("tspan#bay", 10), ("text#east", 8), ("text#dock", 8),
                          ("text#hill", 10), ("text#pier", 9), ("text#park", 8), ("p#note", 11)])
        self.assertEqual(desktop["smallCount"], 0)

    def review(self, markup):
        browser = os.environ.get("CHROME_BIN") or shutil.which("google-chrome") or shutil.which("chromium")
        self.assertTrue(browser, "Set CHROME_BIN to an installed Chrome or Chromium executable")
        # Iframes avoid the browser's minimum window width. Both run the identical page.
        page = '<!doctype html><body style="margin:0">' + markup
        page += "<script>window.review = " + AUDIT.read_text(encoding="utf-8") + "</script>"
        frames = "".join(f'<iframe name="{name}" width="{width}" height="800" srcdoc="{html.escape(page)}"></iframe>'
                         for name, width in (("phone", 390), ("desktop", 1280)))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "review.html"
            path.write_text("<!doctype html>" + frames + """<script>
              onload = () => document.body.textContent = JSON.stringify(
                Array.from(frames, frame => frame.review(frame.name)));
            </script>""", encoding="utf-8")
            # A temporary HOME has no login keychain. Headless Chrome can still prompt on macOS.
            keychain = ["--use-mock-keychain"] if sys.platform == "darwin" else []
            result = subprocess.run([
                browser, "--headless", "--disable-background-networking", "--no-first-run",
                *keychain,
                "--host-resolver-rules=MAP * ~NOTFOUND", f"--user-data-dir={tmp}/profile",
                "--dump-dom", path.as_uri(),
            ], capture_output=True, text=True, timeout=30, check=True)
        phone, desktop = json.loads(html.unescape(result.stdout.split("<body>")[1].split("</body>")[0]))
        self.assertEqual((phone["width"], desktop["width"]), (390, 1280))
        return phone, desktop
