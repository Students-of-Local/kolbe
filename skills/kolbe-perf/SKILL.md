---
name: kolbe-perf
description: "Ultrafast software performance engineering: profiling, algorithmic complexity, memory/cache locality, zero-copy I/O, SQL query plans, concurrency, and paired statistical benchmark gates."
---

# Ultrafast Performance Engineering

Make systems measurably faster without sacrificing correctness, readability, or reliability. Never optimize by intuition; measure first, change one lever at a time, and prove the win with a paired benchmark gate.

## Quick path

1. **Set the latency and resource budget.** Write concrete numbers before touching code: p50, p95, p99 latency (ms), throughput (req/s or items/s), peak RSS (MB), and allocations per op.
2. **Profile the real workload first.** Capture a flamegraph or profiler trace on realistic data sizes (`cProfile`/`py-spy`, Node `--cpu-prof`, `perf`, `cargo flamegraph`, `EXPLAIN (ANALYZE, BUFFERS)` for SQL). Identify the top 1 to 2 hot paths consuming >50% of time.
3. **Attack orders of magnitude before micro-tuning:**
   - **Algorithm & data structure:** Replace O(N^2) scans, repeated linear lookups, and redundant sorting with hash maps, sorted arrays, tries, or streaming single-pass algorithms.
   - **I/O & network round-trips:** Eliminate N+1 database/RPC queries via batching (`IN (...)`, pipelining, joins, DataLoader), connection pooling, and HTTP keep-alive/HTTP2.
   - **SQL & storage:** Verify index selectivity with `EXPLAIN (ANALYZE, BUFFERS)`, add covering/composite indexes matching `WHERE` + `ORDER BY`, avoid `SELECT *` on wide rows, and use keyset pagination instead of deep `OFFSET`.
   - **Memory & zero-copy:** Avoid unnecessary JSON re-parsing, string concatenation in hot loops, full-file buffering on large streams, and per-item heap allocations. Use slices/views, `memoryview`/`Buffer`, generators, and preallocated buffers.
   - **Fast-path specialization with safe fallback:** When a common query or input shape (literal scan, simple `.a.b.c` field chain, ASCII-only path) can run as a zero-DOM byte scanner without building a full tree, compile that fast path separately and fall back to the general evaluator for complex operators. Prove both paths emit identical bytes.
   - **Concurrency & backpressure:** Parallelize independent I/O with bounded concurrency (`asyncio.Semaphore`, worker pools). Keep CPU-bound work off the event loop. Avoid lock contention on hot shared counters (shard or batch).
4. **Prove byte-exact parity before timing, then run the paired zero-regression benchmark gate:**
   ```sh
   python3 scripts/bench_gate.py \
     --baseline "python3 bench.py --mode old" \
     --candidate "python3 bench.py --mode new" \
     --runs 15 --warmup 3 --check-parity --max-regression-pct 2.0
   ```
   Add `--parity-sort` when comparing parallel tools whose stdout line order is non-deterministic. Keep the change ONLY when `--check-parity` matches byte-for-byte AND the paired median and p95 improve (or stay within the regression threshold on secondary metrics).

## Performance checklists by layer

### Backend & systems
- Reuse HTTP clients, TLS sessions, and DB pools across requests.
- Compress text payloads (`zstd`/`brotli`/`gzip`) above 1 KB; skip compressing already-compressed binary media.
- Cache deterministic expensive computations with bounded LRU/TTL caches and stampede protection (singleflight).
- Compile regexes, templates, and prepared SQL statements once at startup, never inside hot loops.

### Native desktop & mobile (pair with `kolbe-native`)
- Budget: cold start to first interactive frame `<= 500 ms` (`<= 250 ms` warm), idle desktop RSS `<= 120 MB` (zero Electron/Chromium multi-process tax), and 60/120 Hz frame pacing (`<= 16.6 ms` / `<= 8.3 ms` frame time).
- Show the first frame immediately (CPU-first boot path while GPU pipelines warm up, deferring slow startup work to `on_ready`), never run file or network I/O on the UI/frame thread, and pass video/camera buffers via zero-copy OS surfaces (`IOSurface`, D3D shared textures, `dmabuf`, `AHardwareBuffer`).

### Web & frontend (pair with `kolbe-web`)
- [Repeat cold mobile and desktop runs](../kolbe-web/references/delivery.md). Confirm task success after a change of screen or input. Measure real interactions separately and preserve the prior build for comparison.
- Budget: `LCP <= 2.0 s`, `CLS <= 0.05`, `INP <= 100 ms`, `< 150 KB` compressed JS on marketing/content routes; on ultra-fast catalog/landing shells, target `<= 80 KB` decoded HTML (`< 20 KB` gzip/brotli on the wire).
- Architecture (McMaster-Carr-fast pattern): serve one edge-cacheable app shell across category depths with short, bare, query-free canonical item URLs; hydrate facets/tables from compact data endpoints; apply `RFC 9111` HTTP caching with `RFC 8246` `immutable` hashed assets and `RFC 5861` `stale-while-revalidate`.
- Delivery & transport: eliminate render-blocking scripts, preload ONLY above-the-fold fonts/sprites and the hero LCP asset (`fetchpriority="high"`), `dns-prefetch` static asset hosts, send `103 Early Hints` (`RFC 8297`), serve over HTTP/2 & HTTP/3 (`RFC 9113`/`9114`) with `RFC 9218` prioritization and Brotli/Zstd (`RFC 7932`/`8878`), subset self-hosted WOFF2 fonts, and verify wins against CrUX p75 field data.

### AI/ML inference & data pipelines (pair with `kolbe-ai-ml`)
- Batch embeddings and tokenization; reuse KV caches via stable prompt prefixes (static instructions first, dynamic user data last).
- Stream tokens/chunks immediately to minimize time-to-first-token (TTFT).

## Anti-patterns to reject

- Benchmarking on 10-element toy inputs that hide O(N^2) blowups or cache misses.
- Confusing lazy/short-circuiting benchmarks with full-forcing workloads: test both, run fresh processes under `/usr/bin/time` or equivalent, report wall time **and** peak RSS (plus deterministic op/step counts where available), and include realistic natural workloads alongside synthetic microbenchmarks.
- Timing commands redirected to `/dev/null`: some CLI tools detect `/dev/null` and short-circuit early. Capture stdout or pipe through a real sink (such as `wc -c`) after proving byte-exact parity.
- Comparing a cold baseline against a warm candidate (always interleave A/B runs after warmup, which `bench_gate.py` enforces).
- Micro-optimizing a path that accounts for <2% of total wall time while ignoring a 400 ms blocking query.
- Trading away determinism, bounds checks, or crash safety for a marginal synthetic benchmark win.
