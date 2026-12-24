# Make a wrong implementation fail

Begin with the action a caller takes. Follow one request through parsing, the state change and the last place someone can observe it. Which fact must survive a retry, late reply or restart? Find that answer in a caller or a public contract. Ask one question only when two plausible answers require different behavior.

## Late cleanup exercise

Use this when an address can be reused while earlier work is still finishing. First decide whether finishing a resource really transfers or ends ownership. This exercise ends it on both success and failure. If the product has a different contract, change the oracle and its counterexamples together in a separate fixture.

From a disposable repository checkout, change to `skills/kolbe-systems` with Python 3.10 or later. Use a new empty output folder. Choose a seed from 0 through 2147483647 independently of the implementation. Keep the Python version fixed for replay.

```sh
mkdir run-781
python3 -IB scripts/lifecycle.py 781 > run-781/events.json
python3 -IB ../../tests/test_lifecycle.py --record < run-781/events.json > run-781/observed.json
python3 -IB scripts/lifecycle.py 781 --check < run-781/observed.json
python3 -IB ../../tests/test_lifecycle.py
```

The example adapter uses a toy registry. For real work, replace that middle command with your own trusted driver against a fresh isolated instance. Give it only the generated JSON. Retain the original seed and events outside the driver. Feed back only its observations. The checker never runs submitted programs. A matching trace establishes the supplied values for that schedule. It cannot authenticate where the capture came from or prove arbitrary thread safety.

- An event is `[index, operation, slot, handle]`. Indices start at zero. Slots are 0, 1 and 2. Handle IDs start at 1 and never repeat on open.
- `open` makes the new handle current for its slot. A displaced handle stays alive until its own first terminal event. `ok` and `error` both free that resource. Clear a slot only if it still names the completed handle. Never resurrect an older handle. A duplicate terminal event changes nothing.
- Return exactly `{"seed":781,"rows":[...]}`. After each event append one object with four keys. Copy the entire indexed `event`. Read `active` as a three-element array of current handles, using 0 for empty. Measure `live` as a sorted array of unreleased handles. Append each actual release to the cumulative `released` array in execution order. Preserve duplicates. Read release calls from an instrumented allocator or teardown hook, independently of slot lookup. Use integer IDs and UTF-8 JSON up to 128 KiB. Omit extra fields.
- A match prints the seed and observation count. On exit 2 inspect the first reported error. For a state mismatch, compare the last open in that slot with the handle the callback owns. Compare the old and replacement release logs separately. Never repair the captured rows by hand.

Run a clean version, remove the identity comparison on a throwaway copy, then restore it. Require the stale callback to reach the changed branch and the first disagreement to affect the replacement. A build failure proves nothing about that branch. Repeat with a previously unused seed. For a real race, add a barrier around the callback and replay the failing interleaving in the actual runtime.

From the repository root, run `python3 -IB tests/test_lifecycle.py --pairs > run-pairs.json` with a new output name, then `python3 -IB skills/kolbe-ai-ml/scripts/eval_gate.py --results run-pairs.json`. Each row compares a check of final cleanup against observing every transition. A correct clean result and a detected mutant both score one. This measures only these fixtures.

## Transfer the method

| Work | Plausible wrong change | Evidence to collect |
| --- | --- | --- |
| C or embedded driver | Return the right error but strand the first allocation when setup fails halfway | Fail each acquisition in turn. Compare acquisition and release IDs, reverse cleanup order and an immediate successful retry. Include empty inputs. Add [AddressSanitizer](https://clang.llvm.org/docs/AddressSanitizer.html) where supported. |
| C++ bounded cache | Keep the newest entry while retaining an evicted object | Track destructor calls and item identities at capacity minus one, at capacity and one beyond. Drop the cache and check the final owner counts. |
| Rust task | Let cancellation after an await remove a newer registration | Suspend, replace, cancel and resume in controlled order. Inspect [Drop](https://doc.rust-lang.org/std/ops/trait.Drop.html) and resource counts in both debug and optimized builds. |
| TypeScript UI | Deliver the old result after navigation | Pause request A, navigate, finish B, then resolve or reject A. Check visible text and subscription counts after unmount. Run the emitted build with [noEmitOnError](https://www.typescriptlang.org/tsconfig/noEmitOnError.html) and a clean output folder. |
| [Blood](https://github.com/anomalyco/blood) | Compare output from different store revisions or reuse a cached result | Save compiler and store identity. In a fresh package exercise the same named test under the supported VM and native engines. Confirm the test executed, then independently compare the returned values on boundary inputs. |
| Assembly or machine code | Swap a source register without changing instruction length | Record target, ABI, endianness and build flags. Use [llvm-objdump](https://llvm.org/docs/CommandGuide/llvm-objdump.html) on the linked artifact. Confirm the caller reaches the symbol. Run asymmetric inputs including both operand orders against a wider independent calculation. |
| Formatter | Delete every record after the first | Compare all parsed records and their order before checking idempotence. Include empty and repeated records. |
| CI selection | Run a direct consumer and miss its dependents | Rename across packages, change a shared input and simulate a missing diff. Compare the selection to a separately enumerated dependency graph. Run the complete suite when classification is uncertain. |
| API and durable jobs | Retry a timed-out write and issue the effect twice | Drop the response after commit. Retry the same request. Reopen storage through a separate connection and count records and downstream effects. Reuse the key with different content and check the agreed conflict response. |

A separate numeric probe works across these toolchains. Add two signed 16-bit inputs in a wider type, then clamp to the signed 16-bit range. Check both rails, exact sums on each rail, one beyond and cancellation to zero. Lower the upper rail by one in a disposable build. Compare against the median of the two limits and the unbounded sum. Require differences on every sum of 32767 or above and nowhere else. Retain every failing vector.

For authorized public references, use LSS to find the symbol in the matching release or source tag. Inspect the original test and commit before borrowing an assumption. Use LSU for approved live interactions. Keep private traces local.
