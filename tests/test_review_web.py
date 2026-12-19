# SPDX-License-Identifier: MIT
"""Exercise the page audit at exact CSS viewport widths in isolated headless Chrome."""
import html
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

AUDIT = Path(__file__).resolve().parents[1] / "skills/kolbe-web/scripts/review_web.js"


class ReviewWebTests(unittest.TestCase):
    def test_rendered_svg_labels(self):
        browser = os.environ.get("CHROME_BIN") or shutil.which("google-chrome") or shutil.which("chromium")
        self.assertTrue(browser, "Set CHROME_BIN to an installed Chrome or Chromium executable")
        # Iframes avoid the browser's minimum window width. Both run the identical page.
        page = """<!doctype html><body style="margin:0">
          <svg width="100%" viewBox="0 0 780 400">
            <title>Overview</title><desc>Routes by rail</desc>
            <defs><text font-size="8">Unused</text></defs>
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
              <text fill="none">Unpainted</text><text fill-opacity="0">Transparent</text>
              <text opacity="0">Hidden</text><text visibility="hidden">Invisible</text>
            </g>
          </svg>
          <p id="note" style="font-size:11px">Timetable</p>
        """ + "<script>window.review = " + AUDIT.read_text(encoding="utf-8") + "</script>"
        frames = "".join(f'<iframe name="{name}" width="{width}" height="800" srcdoc="{html.escape(page)}"></iframe>'
                         for name, width in (("phone", 390), ("desktop", 1280)))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "review.html"
            path.write_text("<!doctype html>" + frames + """<script>
              onload = () => document.body.textContent = JSON.stringify(
                Array.from(frames, frame => frame.review(frame.name)));
            </script>""", encoding="utf-8")
            result = subprocess.run([
                browser, "--headless", "--disable-background-networking", "--no-first-run",
                "--host-resolver-rules=MAP * ~NOTFOUND", f"--user-data-dir={tmp}/profile",
                "--dump-dom", path.as_uri(),
            ], capture_output=True, text=True, timeout=30, check=True)
        phone, desktop = json.loads(html.unescape(result.stdout.split("<body>")[1].split("</body>")[0]))
        self.assertEqual((phone["width"], desktop["width"]), (390, 1280))
        self.assertEqual([(f["what"].split()[0], f["px"]) for f in phone["small"]],
                         [("text#stop", 9), ("tspan#bay", 10), ("text#east", 8), ("text#dock", 8), ("p#note", 11)])
        self.assertEqual(desktop["smallCount"], 0)
