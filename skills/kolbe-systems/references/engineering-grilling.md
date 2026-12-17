# Engineering Grilling, Verification Iron Law, and Problem-First Delivery

Distilled from battle-tested engineering workflows (`grill-me`, deep-module design, seam-first TDD, run-proven adversarial review, and fresh-evidence verification).

## 1. Design-tree frontier grilling (for ambiguous or high-blast work)

Skip grilling for clear, small, reversible edits (just build, test red-first, and prove). When architecture, UX, or scope is genuinely ambiguous:
1. **Look up facts yourself first:** Never ask the user about repo structure, existing types, schemas, or docs you can read directly.
2. **Map open decisions as a tree:** Identify the **frontier** (decisions whose prerequisites are already settled). Never ask downstream questions that depend on an unresolved upstream choice.
3. **Ask one clean numbered frontier round:** Present all frontier questions together with a clear **`Recommended` default** on every item worded so "yes" or "defaults" accepts your recommendation cleanly.
4. **Update the tree and stop once settled:** As soon as the spec is unambiguous, lock it down and build. For one-way-door or novel UX choices, build 2 to 3 tiny throwaway prototypes side-by-side instead of debating abstractly.

## 2. Deep modules and seam-first TDD

- **Deep modules:** Pack substantial behavior behind a small, hard-to-misuse interface. Delete pass-through adapters and one-caller wrappers that add cognitive overhead without isolating complexity.
- **Test through public seams only:** Tests should read like executable specifications of caller-visible behavior (`user can checkout with valid cart`), never reaching into private helpers or mirroring implementation structure. Refactoring internals should break zero tests.
- **Red -> Green -> Refactor:** Watch the new test fail for the exact right reason before writing the fix; run the full targeted suite after; simplify before shipping.

## 3. Iron Law of Verification Before Completion

**No completion claim without fresh verification evidence in this turn.**

| Claim | Required fresh proof | Never sufficient |
| --- | --- | --- |
| Tests pass | Exact test command + `0 failed` output from this turn | "Should pass", previous run before last edit, skipped suites |
| Build / lint clean | Exact build/lint command + exit `0` | Partial file check or assumption |
| Bug fixed | Failing repro before -> passing test after | Editing code and seeing it compile |
| UI looks good | Live browser render inspected at desktop + mobile (`390px`/`1440px`) + controls toggled | Reading HTML/CSS source without rendering |
| Faster / smaller | Paired interleaved benchmark (`bench_gate.py`) showing median lift | Big-O guess or single unseeded run |

## 4. Run-proven adversarial review and problem-first PRs

- **Adversarial interrogation:** When reviewing or stress-testing a critical change, only findings backed by a concrete failure trigger, reproduction command, or exact `file:line` evidence count as blocking.
- **Problem-first PR descriptions:** Open every PR with the real human problem and verified outcome (before/after proof), never a raw file-by-file changelog inventory.
