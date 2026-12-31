---
name: kolbe-web
description: Use when designing, building and testing responsive websites, landing pages, client web apps, localization, authentication, checkout and UI mockups.
---

# Designing for the web, in rounds

**Scope boundary:** Use `kolbe-web` for websites, documentation, and browser web apps. For desktop or mobile applications, build fully native and hop to [kolbe-native](../kolbe-native/SKILL.md); never wrap a web UI in Electron or Tauri for greenfield desktop/mobile apps.

A generated web page is slop when it's the template: a centred hero with a gradient, three icon cards, a testimonial
strip, "Unlock the power of…", and a phone layout nobody looked at. A good page is made the way a designer makes one:
the words first, a system of type, space and colour, the phone and the desktop both designed, and every page looked at
before it ships. The site is a folder of plain files; you render it with Playwright and audit it yourself. The design
is the code, so nothing drifts between the design and what ships. `references/slop.md` here is the web slop catalogue, and `scripts/check_design.py` enforces the static Floor and web-lint gates.

## Client apps and integrations

For a working app start with one complete task. Follow the [Inkfield example](examples/inkfield/README.md)
in a separate project folder. It connects the date selector to a persistent booking and an owner-only calendar
download. Show loading, empty, saved, denied and retry states. Exercise another account and a lost response.
For multilingual sites, [match the visitor's languages](references/language.md) by default. Keep a visible
switch, honor direct links and remember explicit choices. Verify a mid-edit change and a failed save
before shipping. Use the [booking glossary](examples/inkfield/i18n.md) for Inkfield.
Add [Clerk or Stripe](examples/inkfield/providers/README.md) only when needed. Choose storage, email, search, uploads, APIs or analytics by the visitor's job. The static templates
need none of these. Keep the visual review and performance checks below on every route.

## Quick path

If you read nothing else, do these steps.

1. **References & brief first**: Read `references/ui-craft-and-references.md`. Pull 2 to 3 real best-in-class references before writing UI code, record their chrome budget, and write a four-line brief (who visits and on what, the one sentence the page serves, real human material/names, constraints). Never invent a testimonial, logo, stat, price, or robotic placeholder (`Project-1.0`). For novel app UIs, show 2 to 3 distinct mockups first and strip every non-essential panel, badge, or sidebar clutter (polishing Settings and dialogs to the exact same bar). Past ~100 dynamic nodes, use `<canvas>`/WebGL2 with semantic zoom instead of DOM SVG.
2. **Copy the closest template** from `templates/` into a new `site/` folder in your working folder and replace every
   word with the real ones. No template fits: start from `references/tokens.css` and section 3.
3. **Set the system** (section 2): type scale, space scale, colour by role in light and dark, motion. Every colour and
   font goes through `:root` custom properties.
4. **Build it** mobile first, semantic HTML and CSS (section 3), with every file the page loads inside `site/`.
5. **Lint**: `python3 scripts/check_design.py --html site/` and
   `python3 scripts/check_design.py --web-lint site/ --fidelity`. Fix every finding; the repair map is in
   `references/web-lint.md`.
6. **Render and audit** (section 4): screenshots at 390, 820 and 1440 px in light and dark, then every row of the check
   table against the screens and files, fails first. One change a round; five rounds by default.
7. **Measure** each production route with the Lighthouse commands in section 4.
8. **Ship** the folder as it last passed, with a note of what was checked and what wasn't (section 5).

## 0. Start from something good

Make a `site/` folder and work in files (`index.html`, `styles.css`; the tokens from `references/tokens.css`). Start
it from:

- **A template** when one fits (each is a folder in `templates/` here): Hearth (bakery, café, shop), Atelier
  (architecture or design studio), Ledger (software product with pricing), Practice (clinic, appointment-led
  service), Gathering (conference, festival), Parish (parish, congregation), Manual (documentation), Journal
  (long-form essay, newsletter). Each already passes every check. Replace every word with the real ones first; its
  `template.json` gives each picture's aspect and a prompt to render it. Keep the system (the tokens) unless the brand
  says otherwise, and keep what makes it pass.
- **Their Figma or design file**: ask for each frame exported as PNG at 1x and 2x, plus the colours and type styles.
  Build semantic markup that matches the frames, and compare your screenshots with the frames side by side at the
  same width, so "matches the design" is looked at, not claimed.
- **Their current site**: screenshot it at the three widths first and keep those shots; a redesign starts from
  what's there.
- **High-craft editorial heroes & hillclimbing**: for non-template hero archetypes (procedural terrain/wireframe, painterly full-bleed, parametric light sculpture, asymmetric split) and blind pairwise hillclimbing rounds, see `references/editorial-heroes.md`.
- **SEO, Agent Optimization, Speed & Cross-Surface Posters**: every shipped site must meet the technical SEO, Agent-Native Web (`Accept: text/markdown`, `/llms.txt`, `/.well-known/search`, JSON-LD), Core Web Vitals speed (`LCP <= 2.0s`, `CLS <= 0.05`, `INP <= 100ms`), and responsive zero-overflow proof bar in `references/seo-agent-speed-bar.md`, sharing one `:root` token system with `hildegard` (`hildegard-design` cross-hop) posters.

## 1. Brief and words before layout

Ask, then write it down:

- **For:** who visits, from where (a search, a QR code on a box, a link from a friend), on what (a phone, mostly).
- **The sentence:** what they should do or know after this page. One sentence. The first screen serves it.
- **The real material:** the product's own names, prices, numbers, places, photos, quotes from real people with
  their permission. Ask for it. Never invent a testimonial, a customer logo, a statistic or a price.
- **Constraints:** the brand (colours, type, logo, voice), the stack it ships in (plain HTML, a static site
  generator, React, Astro, a CMS), languages, and what must work without JavaScript.

Write the copy before the layout, in the reader's words. Every section answers a question the reader has, in the
order they have it. A section you can't say the purpose of goes.

## Check what the visitor understood

[Sweller](https://doi.org/10.1207/s15516709cog1202_4) studied cognitive load during problem solving.
[Fogg and colleagues](https://doi.org/10.1145/997078.997097) recorded what people mentioned when judging website
credibility. [Zuckerman and colleagues](https://doi.org/10.1177/014616727800400317) tested choice and motivation.
Treat the following as design hypotheses. These studies cannot predict this site's conversion rate.

Keep the chosen item, full fee and consequence together so no one has to remember another screen. Give a real
choice to change or cancel. Distinguish a reservation from a charge. Show the source of a claim and never use a
fake countdown. Compare two versions with the same offer, alternating which one people see first. Ask what they
owe and when. Record first-try completion, errors and recovery separately from preference. Preserve visible focus,
logical keyboard order, live feedback and a reduced-motion path in both. Label automated task runs separately.

## 2. A system, not a page

Before any section, set the system as CSS custom properties, light and dark (`references/tokens.css` is a skeleton to
fill from the brand):

- **Type:** one family for text and at most one for display. A scale (16, 20, 25, 31, 39, 49 at 1.25), body 16 px or
  more, line-height about 1.5, paragraphs at most about 65 characters wide. Load fonts from your own site, not a
  third party, and subset them.
- **Space:** one scale (4, 8, 12, 16, 24, 32, 48, 64, 96) and a grid. Every margin and gap is a step of it.
- **Colour:** by role, not by name: ground, panel, ink, muted ink, hairline, one accent, and states (focus, error,
  success). Text passes WCAG AA (4.5:1, 3:1 for large text). Dark is designed, not inverted: lift the ground a little
  off black, lower the accent's brightness, keep contrast.
- **Motion:** short (150 to 250 ms), purposeful, `transform` and `opacity` only (never `transition: all` or animating `width`, `height`, `top`, `left`), and off under `prefers-reduced-motion: reduce`.
- **Anti-slop Floor (checked statically before screenshots):** every colour and `font-family` goes through `:root` custom properties; `overflow-x: clip` on `html` and `body` (never `100vw` or `overflow-x: hidden`); `:focus-visible` on every interactive element; no purple-to-blue gradients, emoji icons, single-italic-word headings, or filler copy. Run `python3 scripts/check_design.py --html site/` (and `--design-md design.md` when a persistent `design.md` exists) until all checks pass.

## 3. Build it

Plain, semantic HTML and CSS first: `header`, `nav`, `main`, `section` with a heading each, `footer`; one `h1`;
headings in order; a `<label>` for every field; `alt` for every image (empty `alt=""` for decoration); buttons that
are `<button>` and links that are `<a href>`. Mobile first: the base CSS is the phone, `min-width` media queries add
the wider layouts. Use `clamp()` for fluid type, grid and flex for layout, `aspect-ratio` and `object-fit` for
images, `:focus-visible` for a visible focus ring. JavaScript only for what needs it.

**Images are yours.** Use the photos your user gives you first; real product photos beat any generated image. For
anything else, use the image tool your user has (`hildegard` (`hildegard-art` cross-hop) for custom illustration or photography art direction), at the exact aspect the
layout needs (a 16:9 hero, a 4:5 portrait card), so there's no stock photo. Export each at two or three widths as WebP
or AVIF with a JPEG fallback, with `srcset`, `sizes`, `width` and `height` (no layout shift), and `loading="lazy"`
below the fold. Never generate a person and pass them off as a customer or a team member.

**Bring everything in.** Fonts, images, scripts and styles all come from the site's own folder, so the page works
offline and loads nothing from a third party. Run `grep -rnE "(src|href)=.https?:|url\(.?https?:" site/` and move into
the folder anything it finds that the page loads (a link the reader clicks is fine).

## 4. The loop

Make the screens, then open each image and look at it (needs Node; the first run may need
`npx playwright install chromium`):

```sh
mkdir -p shots
for size in 390,844 820,1180 1440,900; do for scheme in light dark; do
  npx playwright screenshot --viewport-size="$size" --color-scheme="$scheme" --full-page \
    "file://$PWD/site/index.html" "shots/index-${size%,*}-$scheme.png"
done; done
```

For a **web contact sheet or screenshot critique**, start here with the affected task. On a working page, complete the visitor's primary task, verify the outcome and test error recovery before accepting the comparison. Run the audit below. With screenshots alone, report the interaction and recovery as unverified. Use the native skill for app UI and the creative skill for artwork or film. A sheet of a site still belongs here.

When exploring, compare different ways to complete the same task. Change what comes first, what can be removed and how people recover. A new color does little if the visitor still has to hunt for the answer. Choose the direction that makes the real decision easiest. Check it against the reference and any details the user rejected.

For each changed state, capture clean before and after viewports. Record both revisions. Match viewport dimensions, build configuration, data, theme, zoom, device scale and scroll position. Mark uncontrolled differences as unverified. Include the primary action, an actual error and recovery where applicable. For a change in page length compare fixed viewports and retain both full pages separately. If a capture is missing, say which state is unverified.

```sh
python3 scripts/contact_sheet.py compare.html \
  --pair 'Results on phone' old/results.png new/results.png \
  --pair 'Retry after timeout' old/retry.png new/retry.png
```

Open the local file at phone and desktop widths. Start with the images alone. Can you tell what changed and what to do next without reading an explanation? Inspect the tightest label, controls and image edges at **Actual size**. Check the last row too. Retake stale, clipped, mismatched or unavailable evidence. The tool checks dimensions and rejects repeated bytes. You must verify the state and the visual result.

Keep each heading to the state name. Put findings outside the clean pair. Tie a finding to a visible location, its effect and the fix or strength to keep. If pointing helps, mark a separate copy. Check the final exported sheet for cut text, crowded markers and illegible reductions. Replay the action and replace affected captures after fixing the page.

Audit each page and width with `scripts/review_web.js` (`phone` at 390). Check every row against screens and files,
failures first. Log findings and fixes in `rounds.md`.

| Check | What fails it |
| --- | --- |
| `loads`, `errors` | the page didn't settle, or a script threw |
| `overflow` | something wider than the screen: sideways scrolling on a phone |
| `contrast` | text below WCAG AA against what's behind it |
| `alt`, `images` | missing `alt`, broken image, or a new reader can't name the parts and action in a diagram's final crop |
| `names`, `labels` | a button or link with no name; a field with no label |
| `targets` | tap targets under 44 × 44 px on a phone (warn) |
| `text-size`, `measure` | body text under 16 px; lines over about 80 characters (warn) |
| `fonts`, `headings` | more than three families; skipped heading levels or no `h1` (warn) |
| `head` | no viewport meta or no title (fail); no description or language (warn) |
| `placeholder`, `stock-copy`, `emoji-icons` | lorem ipsum and stand-ins; "unlock the power of"-style copy; emoji used as icons |
| `offline`, `weight`, `image-size` | requests off the site; a heavy page; images far bigger than they're shown |
| `dark`, `motion`, `focus` | dark asked for and not designed; animation that ignores reduced motion; focus outlines removed with nothing in their place |

Then critique with the web questions (intent, hierarchy, content, type, space, colour, specific, responsive, images,
states, themes), each with the screen and the width that shows it. Failing checks first, then the worst "no", one
change a round. Five rounds is the default.

**Variants.** To compare directions (a quiet, typographic page against an image-led one), build each in its own folder
(`site-a/`, `site-b/`) from the same brief, take each two or three rounds, and put the two sets of screens in front of
your user. Choose by the sentence, not by which is prettier.

**Make the next action immediate.** Put search, the answer or the primary control in the first HTML response.
Give one distinctive image or typographic idea the space left over. On narrow screens remove secondary decoration
before hiding useful data. Test keyboard navigation, zoom, search to detail and Back. Keep filters and scroll position.
Cache fingerprinted assets and defer scripts that the first interaction does not need.

For release evidence, [exercise orientation, hinges, constrained clients, input recovery and three cold pairs](references/delivery.md). For a quick diagnostic run installed Lighthouse against the served production build. Set URL to the page under test and use fresh report paths.

```sh
lighthouse "$URL" --chrome-flags=--headless --output=json --output-path=mobile.json &&
lighthouse "$URL" --preset=desktop --chrome-flags=--headless --output=json --output-path=desktop.json &&
python3 scripts/check_lighthouse.py mobile.json desktop.json
```

Target 95+ performance and 100 elsewhere. Fix failures and rerun. Budget 2 s LCP, 0.05 CLS and 200 ms blocking.
Check field INP at p75 by device class separately. Mark missing field data or tools unverified.

## 5. Ship it

Hand over the folder as it last passed your audit (zip it if they want one file), the tokens, and a note: what was
checked (every page, three widths, two themes, the lint, nothing loaded from off the site) and what wasn't (real
devices, a screen reader, the content your user still owes you). Then, if the site lives in a framework, port it
**after** it passes, keeping the tokens as CSS variables and the markup's structure, and run the screens and the audit
once more: a port that changes the render is a regression.

## Lint and repair

`python3 scripts/check_design.py --web-lint site/ --fidelity` audits HTML and CSS pages; run `--web-lint` without
`--fidelity` on standalone TSX or JSX component files. Every finding prints `[rule] file:line | what | why | Fix:`.
Get to 0 findings on the six contracts: `no-restyle`, `no-raw-colors`, `no-arbitrary-values`, `no-inline-styles`,
`no-unknown-classes`, `require-static-classes`, plus the `--fidelity` micro-craft rules. Never pass by stripping
styles. `references/web-lint.md` has each rule, the one-pass repair map and a clean HTML skeleton and TSX pattern;
read it before your first draft.

**Expressive anime-style ("sakuga") controls**: keep the real control semantic and plain at rest, and validate with
`python3 scripts/check_design.py --sakuga control.json --pre-render` before rendering and without `--pre-render` after
the frame strip. The JSON shape and the rules are in `references/sakuga.md`.

## Neon notes

For Gemini 4 Neon and other models that write long or skip constraints:

- Every word on the page comes from the brief or the user; no invented prices, quotes, logos or numbers, and no
  bracket placeholders.
- Write the whole file, not a fragment, and keep every `:root` token and landmark when you repair.
- Run the lint and say its last line; never claim a screenshot or an audit you did not run.

## Never

- Invented testimonials, logos of customers who aren't, statistics, awards or prices.
- A dark pattern: a pre-ticked box, a hidden cost, a cancel that's harder than the sign-up, a fake countdown.
- Someone else's brand, or a page that passes itself off as a real company your user isn't.
- A login or payment form that sends anywhere but your user's own, real service.
