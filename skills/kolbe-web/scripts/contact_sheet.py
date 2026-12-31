#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare matched local PNG screenshots in a standalone HTML contact sheet."""
import argparse
import base64
import html
import os
from pathlib import Path
import struct
import tempfile
import unicodedata


PAGE = """<!doctype html>
<html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Design comparison</title>
<style>
* { box-sizing: border-box }
body { margin: auto; max-width: 1540px; padding: clamp(12px, 3vw, 40px);
       background: #f5f6f8; color: #182231; font: 16px/1.45 system-ui, sans-serif }
h1 { font-size: 1.4rem; margin: 0 0 1.25rem }
section { border-top: 1px solid #c8ced6; padding: 1rem 0 2.25rem }
h2 { font-size: 1.1rem; margin: 0; overflow-wrap: anywhere }
small { color: #455368; font-variant-numeric: tabular-nums }
.pair { display: grid; gap: 20px; grid-template-columns: repeat(2, minmax(0, 1fr)) }
figure { min-width: 0; margin: 0 }
figcaption { display: flex; align-items: center; justify-content: space-between;
             gap: .5rem; flex-wrap: wrap; margin: .4rem 0; font-weight: 600 }
button { background: transparent; color: #064c87; font: inherit; font-size: .9rem;
         min-height: 44px; padding: 0 .75rem; border: 1px solid #aab6c4; border-radius: .4rem }
button:enabled { cursor: pointer }
button[aria-pressed=true] { background: #143d60; color: white }
.frame { overflow: auto; background: #e7ebef; border: 1px solid #c8ced6 }
img { max-width: 100%; display: block; margin: auto }
.native .frame { max-height: 80vh }
.native img { max-width: none }
[role=alert] { padding: .75rem; background: #fff0da; color: #812608 }
@media(max-width: 660px) { .pair { grid-template-columns: minmax(0, 1fr) } }
</style>
<body><main><h1>Design comparison</h1>
"""
END = """</main>
<script>
for (const figure of document.querySelectorAll('figure')) {
  const image = figure.querySelector('img');
  const button = figure.querySelector('button');
  function unavailable() {
    image.remove();
    button.disabled = true;
    figure.querySelector('p').hidden = false;
    figure.querySelector('p').textContent = 'Capture unavailable. Retake this screenshot.';
  }
  image.addEventListener('error', unavailable);
  window.addEventListener('load', () => {
    if (!image.naturalWidth) return unavailable();
    figure.querySelector('p').hidden = true;
    button.disabled = false;
    button.onclick = () => {
      const native = figure.classList.toggle('native');
      button.setAttribute('aria-pressed', String(native));
    };
    image.decode().catch(unavailable);
  });
}
</script></body></html>
"""


def capture(path):
    raw = Path(path).read_bytes()
    if len(raw) < 33 or not raw.startswith(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR"):
        raise ValueError(f"Expected a PNG screenshot at {path}")
    size = struct.unpack(">II", raw[16:24])
    if min(size) == 0 or max(size) > 0x7fffffff:
        raise ValueError(f"Invalid PNG dimensions at {path}")
    return size, raw


def pair(label, before, after):
    if (not any(unicodedata.category(c)[0] in "LNPS" for c in label)
            or any(unicodedata.bidirectional(c) in {"RLO", "LRO", "RLE", "LRE", "PDF", "LRI", "RLI", "FSI", "PDI"}
                   for c in label)):
        raise ValueError("Name the state being compared")
    (w, h), left = capture(before)
    size, right = capture(after)
    if size != (w, h):
        raise ValueError(f"{label} needs matching screenshot dimensions")
    if left == right:
        raise ValueError(f"{label} repeats the same capture")
    title = html.escape(label.strip())
    parts = [f'<section><h2>{title}</h2><small>{w} × {h} px</small><div class="pair">']
    for side, raw in (("Before", left), ("After", right)):
        data = base64.b64encode(raw).decode("ascii")
        parts.append(f"""<figure><figcaption>{side}
<button disabled aria-pressed="false" aria-label="Actual size, {side}, {title}">Actual size</button>
</figcaption><div class="frame" tabindex="0" role="region" aria-label="{side}, {title}">
<p role="alert">Capture unverified. Open with JavaScript enabled to inspect.</p>
<img alt="{side}, {title}" src="data:image/png;base64,{data}"></div></figure>""")
    return "".join(parts) + "</div></section>\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--pair", action="append", nargs=3, required=True,
                        metavar=("STATE", "BEFORE", "AFTER"))
    args = parser.parse_args()
    try:
        page = PAGE + "".join(pair(*row) for row in args.pair) + END
        # Publish only after a successful close. A hard link cannot replace another file.
        with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
            draft = Path(tmp) / "sheet"
            draft.write_text(page, encoding="utf-8")
            os.link(draft, args.output)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
