---
name: kolbe
description: "Software, fully native desktop/mobile apps, web design, full-stack systems, AI/ML engineering, ultrafast performance, reliability, resilience, and security engineering skill suite backed by deterministic verification checkers. Floor: DeepSeek-V4.1-Flash-1214 through frontier models."
---

# Kolbe

Named after **St. Maximilian Kolbe**, patron of journalists, radio engineers, and disciplined technical communication. Kolbe is the open-source software, native desktop/mobile, web design, AI/ML, ultrafast performance, reliability, and security engineering skill pack in the [Students of Local](https://github.com/Students-of-Local) saint suite.

**Model floor:** Designed for `DeepSeek-V4.1-Flash-1214` and up (through Gemini 4 Neon and GPT-6.3 Astra). Zero `<=3B` or LFM crutches; toaster-class `<=3B` workflows live in [project-90-public](https://github.com/Students-of-Local/project-90-public).

## 1. Route the request

Open only the matching sub-skill and run its deterministic checker before claiming done.

| Task | Open | Deterministic gate |
| --- | --- | --- |
| Fully native desktop or mobile app (macOS, Windows, Linux, iOS, Android; Rune, GPUI, SwiftUI, WinUI 3, GTK4, Compose; zero Electron/WebView wrappers) | [kolbe-native](skills/kolbe-native/SKILL.md) | `python3 skills/kolbe-native/scripts/native_audit.py <path>` |
| Web page, site, landing page, responsive UI/UX, design tokens, SEO, Core Web Vitals, Agent-Native Web, full-stack web app | [kolbe-web](skills/kolbe-web/SKILL.md) | `python3 skills/kolbe-web/scripts/check_design.py --html site/`, `--web-lint site/ --fidelity`, `python3 skills/kolbe-web/scripts/check_lighthouse.py` |
| Software architecture, APIs, deep modules, refactors, full-stack services, testing, code review | [kolbe-systems](skills/kolbe-systems/SKILL.md) | `python3 skills/kolbe-systems/scripts/arch_check.py <path>` |
| Ultrafast performance, latency/throughput, profiling, memory/cache locality, SQL query plans, microbenchmarks | [kolbe-perf](skills/kolbe-perf/SKILL.md) | `python3 skills/kolbe-perf/scripts/bench_gate.py --baseline <cmd> --candidate <cmd>` |
| Reliability, resilience, timeouts, retries/backoff, circuit breakers, idempotency, crash safety, observability | [kolbe-reliability](skills/kolbe-reliability/SKILL.md) | `python3 skills/kolbe-reliability/scripts/resilience_audit.py <path>` |
| Security engineering, OWASP/CWE hardening, authn/authz, input validation, SSRF/SQLi/XSS/path safety, supply chain | [kolbe-security](skills/kolbe-security/SKILL.md) | `python3 skills/kolbe-security/scripts/security_audit.py <path>` |
| AI/ML engineering, agent systems, RAG, prompt/context engineering, inference optimization, paired eval gates | [kolbe-ai-ml](skills/kolbe-ai-ml/SKILL.md) | `python3 skills/kolbe-ai-ml/scripts/eval_gate.py --results paired.json` |

## 2. Saint domain boundaries and cross-hop protocol

Each saint pack owns one clean domain so no pack bloats with unrelated rules:

| Saint | Repo | Owns |
| --- | --- | --- |
| **kolbe** (this pack) | `Students-of-Local/kolbe` | Software engineering, fully native desktop/mobile apps, web design & UI/UX, full-stack apps, AI/ML & agents, ultrafast performance, reliability/resilience, security engineering |
| **hildegard** | `Students-of-Local/hildegard` | Pure creative works: posters, print & graphic design, brand marks/logos, illustration, film, documentaries (Plutarch), animation/motion/Baku, photo/video editing, music, SFX, voice, generative art, artistic 3D, creative writing |
| **dunstan** | `Students-of-Local/dunstan` | Physical engineering: computers & hardware (RTL, FPGA, embedded board design), PCBs & Backplane, CAD/FreeCAD/OpenSCAD, 3D printing, DFM, BOMs, enclosures, architecture, physical fabrication |
| **aquinas** | `Students-of-Local/aquinas` | Academic research, literature reviews, citations, courses, exams, flashcards, Socratic study |
| **ivo** (`Ivo - Business & Law`) | `Students-of-Local/ivo` | Business, personal finance, tax, contracts, US state law, operations, sales, suppliers |
| **albertus** | `Students-of-Local/albertus` | Frontier natural sciences: verified chemistry, biology, physics, mathematical/algorithmic discovery |

### Cross-saint handoffs (use only when work spans two domains)

1. **`kolbe` <-> `hildegard` (creative web showcases, native creative apps, interactive visuals, game engineering + art):**
   - `kolbe` owns native app or HTML/CSS/JS/TS architecture, responsive grid, token contract, Core Web Vitals, SEO/Agent-Native Web, accessibility, game loop/state/perf/security.
   - `hildegard` owns visual art direction, custom illustration, posters, app icons and SVG brand marks/logos, photography, video/film/motion renders, music, SFX, and Baku 3D lookdev.
   - Handoff artifact: shared design tokens (`--bg`, `--surface`, `--ink`, `--muted`, `--accent`, `--font-head`, `--font-body`) plus exact asset dimensions, aspect ratios, and color scheme.
2. **`kolbe` <-> `dunstan` (hardware + firmware, drivers, telemetry, companion native/CLI apps):**
   - `dunstan` owns schematics, KiCad PCB layout, pinouts, electrical margins, `.fab.json`, RTL timing/synthesis, mechanical CAD, enclosures, and DFM.
   - `kolbe` owns firmware architecture, host drivers, wire protocols, fully native desktop/mobile companion apps and CLI tools (`kolbe-native`), performance profiling, resilience, and security hardening.
   - Handoff artifact: pinned pinout/register map JSON or header, protocol framing spec, power/timing budget, and target hardware verification checklist.
3. **`kolbe` <-> `albertus` (scientific software & ML research):**
   - `albertus` owns domain equations, physical/chemical/biological invariants, formal proof separation, and scientific truth checks.
   - `kolbe` owns software packaging, native/web interfaces, numerical performance kernels, reproducible eval harnesses, and security/reliability hardening.

## 3. Core engineering invariants (every lane)

1. **Iron Law of Fresh Verification Proof.** Never declare a bug fixed, UI good, or feature done from compilation, exit code 0, or a prior run alone. Write a failing test at the public seam or run the live verifier fresh in this turn, inspect full output (and rendered screenshots for UI), and quote the exact command and measured result.
2. **Fully native desktop and mobile apps, no equivocation.** New desktop and mobile apps are built fully native using OS-native toolkits (SwiftUI/AppKit, WinUI 3, GTK4/Libadwaita, Qt 6, Kotlin/Compose) or GPU-native Rust (`anomalyco/rune`, GPUI). Never start greenfield apps in Electron, Tauri, NW.js, or WebView wrappers (`kolbe-native`).
3. **References first and ruthless chrome reduction (UI/UX).** Never design a UI from cold defaults. Pull 2 to 3 real references first, match their low chrome density ("ship less, ship better"), polish Settings/dialogs to the hero bar, use real human domain names, and use `<canvas>`/WebGL2 semantic zoom past ~100 dynamic nodes (`kolbe-web/references/ui-craft-and-references.md`).
4. **Frontier grilling for ambiguity, direct action for clarity.** On ambiguous or one-way-door work, ask one clean frontier round with `Recommended` defaults (never ask facts you can inspect yourself; `kolbe-systems/references/engineering-grilling.md`). On clear small work, execute directly.
5. **Parse, do not validate; deep modules behind narrow seams.** Model domain invariants in boundary types so illegal states are unrepresentable; keep pure logic in a GPU/I/O-free functional core and I/O in a thin shell; delete fake seams and one-caller wrappers; never hide release-critical checks behind `debug_assert!`.
6. **Ultrafast by measurement & bounded resources.** Measure latency, throughput, and peak RSS on fresh processes with paired runs (`kolbe-perf/scripts/bench_gate.py`), bound every timeout/queue/retry/page size, and fail closed on untrusted inputs.
7. **Zero-regression skill discipline & privacy hygiene.** Every skill change must beat or tie the bare baseline on paired held-out tasks (`kolbe-ai-ml/scripts/eval_gate.py`). Never commit secrets, personal paths, or private infrastructure details.
8. **Reproduce before fixing.** Reproduce a bug before changing code. If you cannot reproduce it, report that and stop.
9. **One change at a time.** If the fix needs two unrelated changes, split them.

## 4. Default tooling stack (LSS, LSB, LSC)

- **Search & docs (LSS):** Prefer `lss` ([Students-of-Local/local-studio-search](https://github.com/Students-of-Local/local-studio-search)) for web/doc search and clean Markdown fetches before raw HTML scraping; fall back to standard HTTP/fetch if absent.
- **Browser verification (LSB):** Use Local Studio Use browser tools ([Students-of-Local/local-studio-use](https://github.com/Students-of-Local/local-studio-use)) to inspect rendered web pages at 390px, 820px, and 1440px in light and dark mode (fall back to headless Chromium/Playwright if absent).
- **Desktop app verification (LSC):** Use Local Studio Use computer-use tools when testing native desktop apps.
