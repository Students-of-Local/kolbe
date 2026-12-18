<p align="center"><img src="brand/logo.svg" width="96" alt="Kolbe geometric shield and K mark"></p>

# Kolbe

Open-source skill suite and deterministic verification toolkit for **software engineering, web design & UI/UX, AI/ML & agent systems, ultrafast performance, reliability/resilience, and security engineering**.

Named after **St. Maximilian Kolbe**, patron of journalists, radio engineers, and disciplined technical communication. Part of the [Students of Local](https://github.com/Students-of-Local) saint skill suite alongside [Hildegard (Creative)](https://github.com/Students-of-Local/hildegard) (creative works), [Dunstan (Physical & Hardware)](https://github.com/Students-of-Local/dunstan) (physical engineering), [Aquinas (Academic)](https://github.com/Students-of-Local/aquinas) (academic study), [Ivo (Business & Law)](https://github.com/Students-of-Local/ivo) (business, finance, and law), and [Albertus (Science)](https://github.com/Students-of-Local/albertus) (frontier sciences).

**Model floor:** `DeepSeek-V4.1-Flash-1214` through frontier models (Gemini 4 Neon, GPT-6.3 Astra). Small `<=3B` local models belong on [project-90-public](https://github.com/Students-of-Local/project-90-public).

## 1-Minute Install & Quickstart

```sh
npx skills add Students-of-Local/kolbe
```

Or clone directly for Local Studio, Codex, Cursor, Claude Code, or Antigravity:

```sh
git clone https://github.com/Students-of-Local/kolbe.git && cd kolbe && python3 -m unittest discover -s tests -v
```

### Default Tooling Stack (LSS / LSB / LSC)

Kolbe pairs cleanly with the open-source Students of Local tooling stack (with automatic fallbacks if not installed):
- **LSS** ([local-studio-search](https://github.com/Students-of-Local/local-studio-search)): default search, crawl, and documentation lookup (`lss search`, `lss fetch`).
- **LSB** ([local-studio-use](https://github.com/Students-of-Local/local-studio-use)): default live browser automation and 390/820/1440px visual UI verification.
- **LSC** ([local-studio-use](https://github.com/Students-of-Local/local-studio-use)): default desktop computer use for native app testing.

## Included Skills and Deterministic Checkers

| Skill | Focus | Deterministic Checker |
| --- | --- | --- |
| [`kolbe`](skills/kolbe/SKILL.md) (mirrored at [`SKILL.md`](SKILL.md)) | Master router, saint domain boundaries, cross-hop protocol, and zero-regression invariants | Full suite via `python3 -m unittest discover tests` |
| [`kolbe-native`](skills/kolbe-native/SKILL.md) | Fully native desktop & mobile apps (Rune, GPUI, SwiftUI, WinUI 3, GTK4, Compose), zero Electron/WebView wrappers, native accessibility, frame pacing | `skills/kolbe-native/scripts/native_audit.py` |
| [`kolbe-web`](skills/kolbe-web/SKILL.md) | Responsive web design & UI/UX, `:root` design tokens, 8 Apache-2.0 templates, Inkfield full-stack booking example, SEO, Agent-Native Web, Core Web Vitals | `check_design.py` (`--html`, `--web-lint --fidelity`, `--sakuga`), `check_lighthouse.py`, `review_web.js` |
| [`kolbe-systems`](skills/kolbe-systems/SKILL.md) | Full-stack & backend architecture, deep modules, parse-don't-validate, functional core / imperative shell, red-first tests | `skills/kolbe-systems/scripts/arch_check.py` |
| [`kolbe-perf`](skills/kolbe-perf/SKILL.md) | Ultrafast latency/throughput engineering, profiling, SQL query plans, memory/cache locality, zero-copy I/O | `skills/kolbe-perf/scripts/bench_gate.py` (interleaved paired A/B benchmark gate) |
| [`kolbe-reliability`](skills/kolbe-reliability/SKILL.md) | Timeouts, bounded retries with jitter, circuit breakers, idempotency, atomic writes, observability, fault injection | `skills/kolbe-reliability/scripts/resilience_audit.py` |
| [`kolbe-security`](skills/kolbe-security/SKILL.md) | OWASP/CWE hardening, authn/authz, SQLi/XSS/SSRF/path/command safety, secrets hygiene, supply-chain pinning | `skills/kolbe-security/scripts/security_audit.py` |
| [`kolbe-ai-ml`](skills/kolbe-ai-ml/SKILL.md) | Agent architectures, RAG retrieval, context engineering, tool safety, inference optimization, paired eval gates | `skills/kolbe-ai-ml/scripts/eval_gate.py` (zero-regression bootstrap CI + veto gate) |

## Saint Domain Boundaries and Cross-Hops

- **Creative works** (posters, graphic design, logos, illustration, film, documentaries, motion, audio, music, creative 3D, writing) live in [**Hildegard**](https://github.com/Students-of-Local/hildegard). When building a creative web showcase or game, `kolbe` owns HTML/CSS/JS/TS architecture, speed, and reliability while `hildegard` owns visual art direction, illustration, motion, and sound, sharing one `:root` token contract.
- **Physical engineering** (computers, RTL/FPGA, KiCad PCBs, Backplane, CAD/FreeCAD/OpenSCAD, 3D printing, DFM, BOMs, enclosures, architecture) lives in [**Dunstan**](https://github.com/Students-of-Local/dunstan). For hardware + firmware projects, `dunstan` owns boards, pinouts, and enclosures while `kolbe` owns firmware, host drivers, protocols, companion apps, performance, and security.

## Quick Verification

All Python checkers use the Python 3 standard library only (zero third-party installs):

```sh
python3 -m unittest discover -s tests -v
node --test skills/kolbe-web/examples/inkfield/*.test.mjs skills/kolbe-web/examples/inkfield/providers/*.test.mjs
```

Run individual deterministic gates against any codebase:

```sh
python3 skills/kolbe-web/scripts/check_design.py --web-lint site/ --fidelity
python3 skills/kolbe-systems/scripts/arch_check.py src/
python3 skills/kolbe-perf/scripts/bench_gate.py --baseline "python3 old.py" --candidate "python3 new.py" --runs 15
python3 skills/kolbe-reliability/scripts/resilience_audit.py src/
python3 skills/kolbe-security/scripts/security_audit.py .
python3 skills/kolbe-ai-ml/scripts/eval_gate.py --results eval_pairs.json --veto-regression
```

## Install

### Local Studio / Claude Code / Codex / Cursor / Antigravity

Clone the repository and install its plugin manifest (`plugin.toml`, `.claude-plugin/`, `.codex-plugin/`, or `.cursor-plugin/`):

```sh
git clone https://github.com/Students-of-Local/kolbe.git
```

Machine-readable index: [llms.txt](llms.txt).

## Licensing

See [LICENSING.md](LICENSING.md):
- New Kolbe skills, hooks, tests, and checkers (`kolbe`, `kolbe-systems`, `kolbe-perf`, `kolbe-reliability`, `kolbe-security`, `kolbe-ai-ml`) are **MIT** ([LICENSE](LICENSE)).
- The 8 site templates and `tokens.css` in `skills/kolbe-web/` are **Apache-2.0** ([LICENSE-APACHE](LICENSE-APACHE)).
- Web verification scripts and the Inkfield booking example split from `Students-of-Local/hildegard` preserve their **AGPL-3.0-only** headers ([LICENSE-AGPL](LICENSE-AGPL)).
