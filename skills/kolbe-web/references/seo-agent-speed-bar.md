# Web SEO, Agent Optimization, Core Web Vitals Speed, and Responsive Proof Bar

Every site built with **kolbe-web** must win on four fronts simultaneously: visual craft, human search (SEO), AI agent discoverability (Agent-Native Web), and measured Core Web Vitals speed with zero responsive regressions.

## 1. Search Engine Optimization (SEO)

- **Head & metadata completeness:** unique `<title>` (50 to 60 chars, primary value proposition first), unique `<meta name="description">` (140 to 158 chars, concrete facts, zero buzzword fluff), `<link rel="canonical" href="...">`, OpenGraph (`og:title`, `og:description`, `og:type`, `og:url`, `og:image` at 1200x630), and `twitter:card` (`summary_large_image`).
- **Semantic structure:** exactly one `<h1>` matching page intent, strictly ordered `<h2>`/`<h3>` hierarchy, semantic landmarks (`<header>`, `<nav>`, `<main>`, `<article>`, `<section>`, `<footer>`), descriptive anchor text (never "click here" or "learn more" alone), and real `<img alt="...">` descriptions.
- **Crawl & structured data:** clean `robots.txt`, valid `sitemap.xml` listing every canonical URL, and Schema.org JSON-LD (`Organization`, `WebSite`, `SoftwareApplication`, `Product`, `Article`, or `FAQPage`) containing only verified facts shown on the page.

## 2. Agent Optimization (Agent-Native Web)

- **Clean Markdown negotiation (`Accept: text/markdown`):** configure static or edge responses so requests with `Accept: text/markdown` (or a sibling `.md` route linked via `<link rel="alternate" type="text/markdown" href="...">`) return clean, boilerplate-free Markdown preserving exact headings, tables, numbers, and links.
- **`/llms.txt` manifest:** ship a concise `/llms.txt` at site root indexing the product summary, canonical docs, pricing/facts, and direct links to Markdown pages so AI agents orient in one fetch.
- **`/.well-known/search` endpoint (when dynamic/search-backed):** expose ranked raw Markdown passages via GET `?q=` (or RFC 10008 HTTP `QUERY`) rather than forcing multi-page HTML scraping.
- **No JS-only copy shells:** every critical claim, heading, spec, price, and link must exist in the initial server/static HTML response without waiting on client-side hydration.

## 3. Speed & Core Web Vitals (Zero Regressions)

| Metric | Target | Mechanical enforcement |
| --- | --- | --- |
| **LCP** (Largest Contentful Paint) | `<= 2.0 s` | Inline critical above-the-fold CSS, `fetchpriority="high"` on the hero image, zero render-blocking external scripts, self-hosted subsetted WOFF2 fonts |
| **CLS** (Cumulative Layout Shift) | `<= 0.05` | Explicit `width` and `height` (or `aspect-ratio`) on every `<img>`, `<video>`, `<svg>`, and embed; `font-display: swap` with matched fallback metrics |
| **INP** (Interaction to Next Paint) | `<= 100 ms` | Zero JS hydration for static sections, `< 150 KB` compressed JS budget on marketing pages, passive scroll listeners, CSS `transform`/`opacity` animations only |
| **Asset hygiene** | 0 broken / 0 external bloat | Self-host fonts/styles/images, serve AVIF/WebP with `srcset`/`sizes`, `loading="lazy"` strictly below the fold |

## 4. Responsiveness & Cross-Surface Identity (Web + Posters)

- **Three widths x two schemes:** capture and visually inspect Playwright screenshots at **390px (phone)**, **820px (tablet)**, and **1440px (desktop)** in both **light and dark** color schemes before shipping.
- **Zero horizontal overflow:** enforce `overflow-x: clip` on `html, body` (never `100vw`, never `overflow-x: hidden`), `>= 44x44px` tap targets on mobile, `>= 16px` readable body text, and WCAG AA contrast (`4.5:1` body, `3:1` large) across every state.
- **Unified web + poster token contract:** share one `:root` token set (`--bg`, `--surface`, `--ink`, `--muted`, `--accent`, `--font-head`, `--font-body`) between **kolbe-web** landing pages and `hildegard` (`hildegard-design` cross-hop) posters and social cards so print, social, and web look built by one studio.
