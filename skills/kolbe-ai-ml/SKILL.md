---
name: kolbe-ai-ml
description: "AI/ML and agent engineering: paired zero-regression eval harnesses, prompt and context engineering (DeepSeek-V4.1-Flash-1214 floor), RAG retrieval, tool-calling safety, and inference optimization."
---

# AI/ML and Agent Engineering

Ship AI features and agent workflows with empirical rigor. Never ship a prompt, skill, retrieval tweak, or model swap on vibes; measure against the bare baseline on held-out cases with a deterministic zero-regression gate.

## Quick path

1. **Define the task rubric and held-out set first.** Split cases into a development set (for iterating) and a locked held-out set (for promotion decisions). Include concrete, deterministic checks (JSON schema, code tests, factual citations, latency, token cost) before adding LLM-as-judge rubrics.
2. **Design for the `DeepSeek-V4.1-Flash-1214` capability floor (and up):**
   - Keep always-loaded global instructions near-empty (user preferences and hard guardrails only); move multi-step workflows into on-demand skills with tight trigger-only descriptions so passive context stays small.
   - Avoid locking composable workflows behind slash-only / `disable-model-invocation` flags that trap trailing prompt text as arguments and block skill stacking; reserve manual-only locks for genuinely disruptive one-off actions.
   - Keep instructions crisp, structured, and executable without prose bloat.
   - Put static system/skill instructions first and dynamic task inputs last to maximize KV-cache prefix hits.
   - Replace fragile multi-step prose rules with deterministic CLI checkers or strict JSON schemas wherever possible.
   - Do not add `<=3B` or LFM-style scaffolding crutches; those belong in `project-90-public`.
3. **Build clean RAG and retrieval pipelines:**
   - Use structure-aware chunking (headings, code AST boundaries, tables) rather than blind fixed-character slices.
   - Pair lexical search (BM25 / FTS) with dense embeddings via Reciprocal Rank Fusion (RRF), then rerank top-K before stuffing context.
   - Always carry source provenance (`uri`, `section`, `hash`, `updated_at`) so every claim is traceable and prompt-injection boundaries stay explicit.
4. **Harden tool calling and agent loops:**
   - Give every tool a tight JSON schema, clear failure messages, and bounded execution time/output size.
   - Cap agent retry/tool loops with explicit step and token budgets; fail cleanly with partial state instead of infinite loops.
   - Frame all external tool output as untrusted data to block indirect prompt injection (pair with [kolbe-security](../kolbe-security/SKILL.md)).
5. **Run the paired zero-regression eval gate:**
   ```sh
   python3 scripts/eval_gate.py --results paired_eval.json --veto-regression
   ```
   Pair each held-out input by unique string ID. Compare the bare model, current version and candidate with matching tools, settings and budgets. Score blind against a domain rubric. For design, have a human reviewer inspect actual renders at matched sizes and exercise the main action and error recovery. Give each required outcome its own case so a polish gain cannot hide broken behavior.
   If output varies, run each case several times and report the spread.

   Reject any loss. Keep `--max-case-drop` at zero. Require mean lift meeting `--min-lift` or, at zero minimum, tied scores with token savings. Count all attempts on both sides, including retries. Use `--max-token-overhead-pct 0` to forbid growth on any case. Check latency separately. Without complete evidence on fresh cases, keep the baseline.

## Inference and cost discipline

- Measure TTFT (time to first token), tokens/sec, input/output token counts, and cache hit rate per task class.
- Route bounded parallelizable subtasks to fast models (`DeepSeek-V4.1-Flash-1214`) with strict deterministic verifiers; escalate ambiguous architecture, verification, and synthesis to stronger frontier models.
- Never extrapolate a single demo prompt to production reliability. Log structured eval traces (scrubbed of PII/secrets) and turn every production failure into a permanent regression test case.
- For speed alone, open [kolbe-perf](../kolbe-perf/SKILL.md).
