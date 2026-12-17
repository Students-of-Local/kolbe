# Editorial heroes and visual hillclimbing

Generic AI sites fail for one reason: they fall back to a centered gradient box, a row of three icon cards, and stock SaaS phrasing. Raise every landing page, product showcase, and editorial site to an Astra-class visual bar using one deliberate focal composition and blind pairwise hillclimbing.

## 1. Four high-craft hero archetypes

Pick **one** archetype that matches the subject and obey the anti-slop Floor (`check_design.py --html` + `--web-lint --fidelity`):

1. **Procedural Wireframe / Terrain Dark Hero:**
   - Deep obsidian ground (`--bg`), one hairline top bar (brand left, metadata right).
   - High-contrast display lockup (`clamp(3rem, 7vw, 6.25rem)`) above a commanding procedural Canvas/SVG/WebGL landscape (wireframe ridges + warm horizon focal glow) occupying 50 to 60% of the viewport, followed by a tight single-column editorial story block.
2. **Full-Bleed Painterly Atmospheric Hero:**
   - A single rich illustrated or photographed scene composed with calm, uncluttered sky/open space across the upper-middle 40% reserved explicitly for a bold classic serif headline, a calm 2-line subhead, and two restrained pill CTAs (one solid primary, one subtle ghost).
   - Keep the top nav to a single quiet row with no extra clutter.
3. **Generative Parametric Sculpture on Pure Dark:**
   - Pure dark stage with one luminous mathematical focal visual (harmonic ribbon waves, orbital paths, or optical convergence drawn cleanly on `<canvas>` or `<svg>`) in one restrained accent hue.
   - Tight bold headline and 1-sentence value proposition above; concrete narrative hook directly below.
4. **Atmospheric Asymmetric Split Hero:**
   - 45 / 55 split on desktop (stacks cleanly on 390 px mobile): left column holds crisp display headline, 2-line summary, one solid CTA button + quiet trust note; right side holds a full-bleed warm illustrated or photographic focal scene. Optional quiet monochrome partner strip anchored at the bottom.

## 2. Rules that separate craft from templates

- **One commanding focal piece, never bento-box clutter:** Replace three generic icon cards with one real procedural visual, live product frame, or bespoke illustration.
- **Protect the text backdrop:** Never drop display type onto busy mid-tone photo texture. Either compose calm negative space behind the words or separate text into a dedicated clean column.
- **All colors and fonts live in `:root` tokens:** Keep every literal hex color and `font-family` inside `:root { ... }` so `check_design.py` passes cleanly. Set `color-scheme: dark` (or `light`) on `:root` and style thin theme-matched scrollbars (`scrollbar-width: thin; scrollbar-color: var(--line) var(--bg);` plus `::-webkit-scrollbar`) so a dark site never shows a jarring default white browser scrollbar. Never wrap one word in `<em>` inside `<h1>` as a cheap emphasis trick; use intentional type scale and weight contrast instead.
- **Check real pixels at 390 px and 1440 px:** Render both mobile and desktop PNGs with headless Chromium (zero npm installs) or Playwright and read every line back before shipping.

## 3. Site-design hillclimbing loop (for any model)

Models starting at `DeepSeek-V4.1-Flash-1214` reach frontier visual quality when they iterate in measurable rounds instead of one-shotting:

1. Build round 1 from one archetype above and pass `python3 scripts/check_design.py --html site/` (and `--web-lint site/ --fidelity`).
2. Render `1440x900` desktop and `390x844` mobile screenshots.
3. Compare the new round side-by-side (or via blind pairwise rounds) against the target reference and previous best.
4. Change **one high-leverage visual variable per round** (type hierarchy -> focal graphic craft -> negative space/rhythm -> mobile readability -> contrast/polish) and promote only rounds that measurably win.

## 4. Posters, covers, and high-craft visual layouts

When designing hero graphics, social share cards, OG images, or editorial posters alongside a site:
- **Explicit 3-zone grid with generous air:** Reserve at least 30% deliberate negative space across three zones: commanding display typography with optical margin alignment, one high-impact focal visual (studio photography, Blender 3D render, or bespoke procedural artwork, never stock clipart icons), and a compact tabular metadata footer on a hairline rule.
- **Two-font discipline and contrast floor:** Pair at most two typefaces with `>= 3.5:1` headline-to-metadata scale contrast and `>= 7:1` scrim contrast over imagery.
- **Tactile finish and blind hillclimbing:** Use cohesive `:root` surface tokens with subtle 2% to 4% grain rather than generic SaaS boxes, and compare 2 to 3 distinct directions visually (or via **hildegard-loop**) before shipping the winner.
