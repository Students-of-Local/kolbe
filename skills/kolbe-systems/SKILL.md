---
name: kolbe-systems
description: "Software architecture, full-stack and backend systems engineering, deep modules, API contracts, testing, refactoring, and code review for DeepSeek-V4.1-Flash-1214 through frontier models."
---

# Systems and Software Engineering

Build software that stays clear, fast, and changeable under load. Follow first-principles modular design and verify every module with deterministic tests and static checks.

## Quick path

1. **Grill the frontier, then state the contract.** For ambiguous or architectural work, follow `references/engineering-grilling.md` (look up repo facts yourself, ask only settled frontier questions with `Recommended` defaults in one round). Define inputs, outputs, invariants, error taxonomy, and persistence boundaries before writing code.
2. **Design deep modules behind narrow seams.** Hide state machines, retries, parsing, and caching behind small, stable interfaces. Reject pass-through wrappers that add indirection without encapsulating complexity.
3. **Separate functional core from imperative shell, with explicit capability injection.** Put parsing, domain rules, state transitions, and validation into pure functions with zero I/O. Pass filesystem, network, clock, and randomness as explicit interfaces or effect parameters at the shell boundary so unit tests swap in-memory handlers with zero temp dirs and millisecond feedback.
4. **Parse, do not validate.** Convert untrusted strings, JSON, env vars, and HTTP payloads into strict typed domain objects (including bounded/refinement newtypes for non-empty, range, and length invariants) once at the boundary. Never re-check raw strings or redundant bounds deep inside hot business logic.
5. **Prove with seam-first TDD and the Verification Iron Law.** Write a failing test at the public seam before editing production code, verify it fails for the right reason, implement the fix, and never claim completion without fresh command output in the same turn (`references/engineering-grilling.md`). Lead PRs with the human problem and verified outcome, not a raw file inventory.
6. **Run the static architecture gate:**
   ```sh
   python3 scripts/arch_check.py <src_dir>
   ```
   Fix every `FAIL` (bare `except:`, mutable default args, missing HTTP timeouts, `eval`/`exec`, oversized god-files, circular internal imports) and inspect every `WARN`.

## Challenge the passing test

For callbacks, retries or cleanup, make the operation finish after a replacement takes its place. Check both the surviving value and who freed each handle. Use the [offline exercise and language probes](references/boundaries.md) to replay a seeded schedule, deliberately remove one ownership check and verify the restored version. For a formatter, cache, CI selector or durable job, use the corresponding counterexample in the same guide.

## Design standards

### APIs and state transitions
- **Idempotency by default:** Make write endpoints accept an explicit idempotency key or use declarative `PUT` replace semantics so client retries never create duplicate records or double charges.
- **Explicit error model:** Return structured errors with stable machine-readable `code`, human-readable `message`, and retryable vs non-retryable classification. Never leak stack traces or internal SQL to callers.
- **Bounded responses:** Paginate every list endpoint with cursor pagination and an explicit max page size. Never return unbounded table scans.
- **Zero-downtime schema changes:** Use expand-and-contract migrations (add nullable column -> backfill -> dual-write -> switch reads -> drop legacy column). Never run blocking table rewrites on live hot tables without a migration plan.
- **Compatible contracts:** Adding an optional field is usually safe. Removing, renaming or newly requiring one needs a version or a migration.

### Determinism and release-build soundness
- **Ban accidental iteration order in deterministic pipelines:** In compilers, build tools, serializers, proof checkers, and content-addressed pipelines, never rely on hash-table iteration order. Enforce `BTreeMap`/`BTreeSet` via `clippy.toml` `disallowed-types` (banning `std::collections::HashMap` and `HashSet` in deterministic crates) or sort keys explicitly before hashing or emitting output.
- **Keep pure core crates free of OS/GPU/windowing dependencies:** Isolate domain state, tokens, layout, and codecs in `#![no_std]`/`alloc` or pure stdlib crates decoupled from UI backends and network/filesystem handles so unit tests run deterministically in milliseconds.
- **Never hide soundness checks behind `debug_assert!`:** Ask what the worst outcome is if the condition is false in a release build. If it can produce a silent wrong answer or corrupt state, promote it to an always-on `assert!`. Code gated on `debug_assertions` must never change a verdict, emitted bytes, or a cache record.

### Refactoring and simplification
- **40% simplification check:** After a feature passes tests, inspect every helper, flag, and abstraction. Delete any seam with only one caller and no boundary isolation value.
- **Trace every "cannot" to `file:line`:** Never assume a runtime, compiler, or library limitation from memory. Inspect the exact source line or run a 10-line falsifying spike.

### Code review bar (critical and high signal only)
Review in order of blast radius:
1. Data loss, corruption, race conditions, or broken auth/tenant isolation.
2. Unbounded memory/CPU/I/O, missing timeouts, or silent error swallowing.
3. Contract breaks, missing boundary parsing, or unverified edge cases.
Skip style nitpicks that a formatter or linter already owns.

## Cross-saint hops

- Need fully native desktop or mobile apps (Rune, GPUI, SwiftUI, WinUI 3, GTK4, Compose)? Open [kolbe-native](../kolbe-native/SKILL.md).
- Need responsive frontend UI, `:root` design tokens, SEO, or Core Web Vitals? Open [kolbe-web](../kolbe-web/SKILL.md).
- Need profiling, microbenchmark gating, or algorithmic speedup? Open [kolbe-perf](../kolbe-perf/SKILL.md).
- Need retries, circuit breakers, or fault-injection proof? Open [kolbe-reliability](../kolbe-reliability/SKILL.md).
- Need threat modeling or security audit? Open [kolbe-security](../kolbe-security/SKILL.md).
- Need hardware pinouts, PCB/RTL interfaces, or enclosures? Hop to `dunstan`.
