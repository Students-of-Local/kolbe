---
name: kolbe-reliability
description: "Reliability and resilience engineering: timeouts, bounded retries with jitter, circuit breakers, idempotency, atomic writes, backpressure, observability, and fault-injection verification."
---

# Reliability and Resilience Engineering

Design software that stays predictable under partial outages, slow dependencies, duplicate deliveries, restarts, and disk/network faults.
For the normal request and response contract, open [kolbe-systems](../kolbe-systems/SKILL.md).

## Quick path

1. **Map every failure boundary.** List every external dependency (HTTP APIs, databases, queues, filesystem, subprocesses, LLM providers) and define what happens when each one hangs, returns 5xx, returns malformed data, or disconnects mid-stream.
2. **Enforce hard bounds everywhere:**
   - **Timeouts:** Every network socket, HTTP request, DB query, lock acquisition, and subprocess MUST set an explicit connect + read/total timeout. Zero infinite waits.
   - **Retries:** Retry ONLY transient errors (network reset, 429, 502/503/504, serialization conflict) on idempotent operations, with capped attempts (default 3), exponential backoff, full jitter, and a total deadline budget. Never retry 400/401/403/404 or non-idempotent writes without an idempotency key.
   - **Unknown outcomes:** A timeout means unknown, not failed. Look up the operation before repeating a write.
   - **Circuit breakers & bulkheads:** Trip open after consecutive dependency failures to prevent retry storms; isolate slow dependencies into separate worker/connection pools.
   - **Bounded queues & memory:** Cap queue depth, request body size, upload bytes, and concurrency. Apply explicit backpressure (HTTP 429 / 503 with `Retry-After`) instead of letting memory grow until OOM.
3. **Protect persistent state:**
   - Write critical local files atomically (write to sibling temp file in the same directory -> `fsync` -> `os.replace`). Never truncate-and-write in place.
   - Wrap multi-row DB mutations in explicit transactions; handle lock/deadlock retries cleanly.
   - Save the idempotency key in the same transaction as the effect.
4. **Make failures observable:**
   - Emit structured JSON logs with `timestamp`, `level`, `service`, `request_id`/`trace_id`, `duration_ms`, and `error_code` (never log secrets or PII).
   - Expose real readiness checks that verify critical dependencies without cascading load, not fake `return 200 "ok"` stubs.
5. **Run the deterministic resilience audit:**
   ```sh
   python3 scripts/resilience_audit.py <src_dir>
   ```
   Fix every `FAIL` (HTTP/subprocess calls lacking timeouts, bare/swallowed exceptions, infinite retry loops, non-atomic writes to state files) before shipping.
6. **Verify under fault injection.** Add at least one automated test per critical boundary simulating timeout, transient 503 + retry recovery, duplicate delivery (idempotency), and malformed upstream payload.

## Graceful shutdown and crash recovery

- Handle `SIGTERM` and `SIGINT`: stop accepting new work, drain in-flight requests up to a bounded shutdown timeout, flush buffers/telemetry, and close DB pools cleanly.
- **Handle-strict resource cleanup:** Stop task-started processes and resources (dev servers, watchers, tunnels, preview processes, temp DBs/branches) strictly by recorded handle (task ID, or PID after verifying its command line), never by port, process name, or wildcard pattern (`pkill`, `killall`, `fuser -k`). Cancel any recurring timers or scheduled jobs created by the run before exiting or dropping work.
- Make background workers resumable after a crash: checkpoint progress durably and assume any job can be delivered at least once.
- **Atomic, rollback-safe updates and rollouts:** Verify cryptographic signatures, SHA-256 digests, and monotonic anti-rollback versions in a staging directory before the swap. Apply atomically (A/B slot or sibling replace) and verify real work on first launch. Restore the previous verified release on failure when the platform and data schema permit. Otherwise halt rollout and issue a forward repair.
- For [stable and nightly app updates](../kolbe-native/references/update-channels.md), run `python3 -I scripts/update_drill.py` from this skill directory. Reproduce those failures on a disposable target installation and verify the running build and latest saved data after restart.

## High-assurance soundness and `unsafe` verification

- **Dual-build differential checks:** In compilers, checkers, and safety-critical services, track surviving `debug_assert!` sites in a checked ledger and run release vs debug-assertions-enabled differential tests over real corpora so release builds never silently diverge.
- **Content-addressed Miri receipts for `unsafe` Rust crates:** Gate every `unsafe` crate with Miri across **both** aliasing models (`Stacked Borrows` and `-Zmiri-tree-borrows`) using `-Zmiri-many-seeds=0..16 -Zmiri-strict-provenance -Zmiri-symbolic-alignment-check`, plus a dedicated `-C target-feature=...` pass confirming SIMD/CPU-feature paths actually execute. Run in a fresh temporary `CARGO_TARGET_DIR` (preventing stale binaries from vouching for edited code) and record a SHA-256 staleness key over crate sources, `Cargo.lock`, and `rustc --version`.

## Outcome over proxy

Process status (`active`, exit code 0, port open) is never proof of system health. Verify real end-to-end work: request completes within SLO, state persists across restart, and synthetic fault triggers expected fallback/alert without corrupting data.
