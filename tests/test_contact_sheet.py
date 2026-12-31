# SPDX-License-Identifier: MIT
"""Exercise the local comparison tool and the rendered sheet."""
import base64
import html
import json
import os
import re
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/kolbe-web/scripts/contact_sheet.py"


def png(value, width=960, height=64):
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    header = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    pixels = (b"\x00" + bytes([value]) * width) * height
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) +
            chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b""))


class ContactSheet(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "sheet.html"
        self.a, self.b = self.root / "a.png", self.root / "b.png"
        self.a.write_bytes(png(43))
        self.b.write_bytes(png(217))
        self.valid = ["--pair", "Search", self.a, self.b]

    def run_tool(self, *args, ok=True):
        result = subprocess.run([sys.executable, SCRIPT, self.out, *args],
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0 if ok else 2, result.stderr)

    def test_web_review_checks_the_task_and_build_controls(self):
        guide = (SCRIPT.parents[1] / "SKILL.md").read_text(encoding="utf-8")
        for check in ("complete the visitor's primary task", "verify the outcome", "test error recovery",
                      "interaction and recovery as unverified", "Record both revisions",
                      "Match viewport dimensions, build configuration", "uncontrolled differences as unverified"):
            self.assertIn(check, guide)

    def test_pairs_keep_clean_bytes_and_order(self):
        c, d = self.root / "c.png", self.root / "d.png"
        c.write_bytes(png(31, 320))
        d.write_bytes(png(194, 320))
        self.run_tool(*self.valid, "--pair", "Retry <img> & finish", c, d)
        page = self.out.read_text(encoding="utf-8")
        self.assertLess(page.index("Search"), page.index("Retry &lt;img&gt; &amp; finish"))
        images = re.findall(r'<figcaption>(Before|After).*?base64,([^"]+)', page, re.S)
        self.assertEqual([(side, base64.b64decode(data)) for side, data in images],
                         [(side, file.read_bytes()) for side, file in
                          (("Before", self.a), ("After", self.b), ("Before", c), ("After", d))])
        self.assertNotIn(str(self.root), page)
        self.run_tool("--pair", "Another state", c, d, ok=False)
        self.assertEqual(self.out.read_text(encoding="utf-8"), page)

    def test_reject_incomplete_set_before_writing(self):
        invalid = self.root / "bad.png"
        for data in (None, b"invalid", png(26, 0), png(27, 400), self.a.read_bytes()):
            if data is not None:
                invalid.write_bytes(data)
            self.run_tool(*self.valid, "--pair", "Retry", self.a, invalid, ok=False)
            self.assertFalse(self.out.exists())
        for label in ("   ", "\u200b", "Left\u202eright"):
            self.run_tool("--pair", label, self.a, self.b, ok=False)
            self.assertFalse(self.out.exists())

    def test_render_long_caption_native_size_and_failed_decode(self):
        self.a.write_bytes(png(43, height=1024))
        self.b.write_bytes(png(217, height=1024))
        bad = self.root / "bad.png"
        bad.write_bytes(png(7, height=1024)[:33])
        label = "Compare " + "long" * 30 + "<script>"
        self.run_tool("--pair", label, self.a, self.b, "--pair", "Recovery", bad, self.b)
        page = self.out.read_text(encoding="utf-8")
        frames = "".join(f'<iframe width="{w}" height="800" srcdoc="{html.escape(page)}"></iframe>'
                         for w in (360, 728, 1280))
        probe = self.root / "probe.html"
        probe.write_text("<!doctype html><body>" + frames + """<script>
        onload = () => {
          const results = [];
          for (const frame of Array.from(frames)) {
            const doc = frame.document;
            const [left, right, broken, valid] = doc.querySelectorAll('figure');
            const img = left.querySelector('img'), button = left.querySelector('button');
            const title = doc.querySelector('h2');
            const fit = img.width;
            const stacked = right.offsetTop > left.offsetTop;
            const fits = doc.documentElement.scrollWidth <= frame.innerWidth;
            button.click();
            const box = left.querySelector('.frame');
            box.scrollTo(9999, 9999);
            const native = img.width === 960 && frame.getComputedStyle(box).overflow === 'auto'
              && box.scrollTop > 0 && box.scrollLeft > 0
              && box.scrollLeft + box.clientWidth === img.width
              && box.scrollTop + box.clientHeight === img.height;
            const contained = doc.documentElement.scrollWidth <= frame.innerWidth;
            button.click();
            results.push([frame.innerWidth, stacked, fits, title.textContent, fit < 960,
              title.offsetTop + title.offsetHeight <= left.offsetTop,
              native, contained, img.width === fit, img.width === right.querySelector('img').width,
              broken.innerText.includes('unavailable'), valid.querySelector('img').naturalWidth,
              !valid.querySelector('button').disabled]);
          }
          document.body.textContent = JSON.stringify(results);
        };
        </script>""", encoding="utf-8")
        browser = os.environ.get("CHROME_BIN") or shutil.which("google-chrome") or shutil.which("chromium")
        self.assertTrue(browser, "Set CHROME_BIN to Chrome or Chromium")
        keychain = ["--use-mock-keychain"] if sys.platform == "darwin" else []
        result = subprocess.run([browser, "--headless", "--disable-background-networking", "--no-first-run",
                                 *keychain, "--host-resolver-rules=MAP * ~NOTFOUND",
                                 f"--user-data-dir={self.root}/profile", "--virtual-time-budget=4000",
                                 "--dump-dom", probe.as_uri()], capture_output=True, text=True, timeout=30, check=True)
        rows = json.loads(html.unescape(result.stdout.split("<body>")[1].split("</body>")[0]))
        self.assertEqual(rows, [[width, width == 360, True, label, True, True, True, True, True, True,
                                 True, 960, True] for width in (360, 728, 1280)])
