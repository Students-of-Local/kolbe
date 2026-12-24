# UI Craft, Reference-First Discipline, and Scale-Stress Rules

Distilled from real frontend failure postmortems, studio design standards, and top engineering UI guidelines. Apply before writing a single line of UI code.

## 1. Mandatory reference-first gate (never design cold)

Never start a UI or dashboard from a blank model default. Before coding:
1. Select **2 to 3 real references** that solve the same problem. Find them with **LSS** (Local Studio Search), inspect them with [LSU (Local Studio Use)](https://github.com/Students-of-Local/local-studio-use), or use screenshots supplied by the user. Examples include T3 Code or Linear for workspaces, Stripe or MDN for documentation, and print archives for editorial sites.
2. Record a **3-line visual philosophy** grounded in the subject's real physical world (materials, light, ink, paper, hardware) instead of generic dark-blue/purple SaaS templates.
3. Measure the reference's **chrome budget** (how few sidebar groups, header buttons, borders, badges, and filter pills sit on screen at once) and stay at or below that budget.

## 2. Experience first: ruthless chrome reduction ("ship less, ship better")

Clutter is the #1 way agent-built UIs fail real users. Every panel, border, badge, and control must earn its pixels:
- **Calm shell geometry:** One quiet navigation rail (active items only, never noisy secondary history dumps unless collapsed or explicitly requested), one generous open center canvas, one whisper-clean header, and one focused action/composer surface.
- **Delete decorative boxes:** Prefer whitespace, alignment, and subtle hairlines (`1px` low-opacity rules) over nested cards inside cards, pill clusters, or status badge soup.
- **Secondary surfaces share the exact same bar:** Settings dialogs, modals, onboarding, empty states, error states, and command palettes MUST receive the same typography, spacing, contrast, and calm alignment as the hero screen. Never ship an ugly raw form inside a polished app.
- **Real human domain names:** Never seed demos, sidebars, or mockups with robotic placeholder labels (`Project-1.0`, `Item A`, `Lorem ipsum`, `Acme Corp`). Use realistic, diverse domain titles that prove the product's full scope.

## 3. Exhaust the design space before production code

For novel app layouts, flagship dashboards, or visual brand systems:
- Generate **2 to 3 genuinely distinct visual mockups/prototypes** side-by-side (different spatial hierarchy, density, and palette temperature, not tiny tweaks of one layout) BEFORE building production state and wiring.
- For non-design-minded users, grill in **one short plain-English round** (3 to 4 questions with `Recommended` defaults, zero jargon, plus one deal-breaker question), then let them pick visually from the 2-3 directions.

## 4. Scale-stress graphics rule (100+ to 10,000+ items)

- **Hard DOM SVG ceiling:** Never render more than ~100 dynamic interactive nodes (graphs, swarms, timelines, scatter plots, canvases) as individual DOM/SVG nodes.
- **Canvas / WebGL2 for scale:** Past 100 nodes (and mandatory for 1,000 to 10,000+ nodes), render in a single `<canvas>` or WebGL2 instanced pass with spatial quadtree/R-tree hit-testing, viewport culling, and **semantic zoom** (aggregate cohort/cluster summaries at macro zoom, crisp individual labels only on zoom-in or hover).
- **Virtualize long lists:** Virtualize tables, logs, and feeds past ~100 rows so scroll and filter stay locked at 60 FPS (`INP <= 100ms`).

## 5. Offline UI audit checklist (verify visually before claiming done)

Use LSU to inspect screenshots at `390px`, `820px` and `1440px` in light and dark modes. If using Playwright for an offline check, record the same views.
- Zero horizontal overflow, clipped labels, or overlapping controls.
- Visible `:focus-visible` rings, logical keyboard tab order, `prefers-reduced-motion` honored, and WCAG AA contrast (`>= 4.5:1` body, `>= 3:1` large display/controls).
- Every interactive control (tabs, toggles, modals, Settings, form validation, error/empty states) toggled forward and back in a real browser.

## 6. Measured interaction tokens, SEO, and AI search (AEO/GEO)

Distilled from top-tier product UIs (Linear, Stripe) and normative search/agent standards:
- **Interaction & motion discipline:** Use an inset `:focus-visible` ring (negative `outline-offset`) on dark product surfaces so focus stays visible without shifting layout. Route hover/icon transitions through one signature ease and duration token (e.g., `.3s cubic-bezier(.25, 1, .5, 1)`), gate smooth scrolling and decorative motion behind `prefers-reduced-motion: no-preference`, and reuse the product stylesheet tokens on docs/editorial/method pages so identity never drifts. Put the skip link, semantic ARIA controls, search (with `/` shortcut hint), and primary task in the first HTML response.
- **Classic SEO & field data:** Baseline real-user Core Web Vitals via CrUX p75 (28-day window) before reacting to lab Lighthouse noise; run Lighthouse in incognito with zero extensions. Fix HTTP status codes, caching (`RFC 9111`), and crawl waste before chasing crawl budget; ship distinct meta descriptions, canonical URLs, Open Graph, and valid `Schema.org` markup.
- **AI Search / AEO / GEO without cargo-culting:** Publish `/llms.txt` v2.1 (H1 + blockquote summary + H2 `[name](url)` links) plus Markdown `.md` twins (`link rel="alternate" type="text/markdown"`, `rel="describedby"`) as a compact **on-demand agent navigation aid**, not a Google Search ranking hack. Per Google Search Central, AI Overviews and AI Mode build on core Search indexing, snippet eligibility, and original first-hand content; never spin up query fan-out doorway pages or inauthentic mentions. Support standard agent web protocols (`RFC 10008` HTTP `QUERY`, `RFC 9421` HTTP Message Signatures, IETF `aipref`) where agent traffic is expected.
