# Prove the task survives a change of screen

Start with the real job. Write down what the person can see, change and recover. Choose the slowest supported client, a representative middle one and the largest display. Keep the previous build, fixture and network profile for comparison.

Run the production build against an isolated backend with synthetic identities and transactions. Before any write or retry drill, verify that payments, reservations and messages cannot reach live services. If isolation is unavailable, mark the drill untested. Keep live checks read-only unless the specific transaction is authorized.

## Learn from the failure before another pass

When a correction arrives, preserve the original request, exact failed action, visible symptom and consequence. Reproduce it on the prior build. Identify the assumption the earlier test missed. Turn the observable result into a named regression, independent of the screenshot generator. Run it on the next revision, on an adjacent case and with an unrelated valid control. Recheck every earlier correction before handing off.

- Start at the entry point a person actually uses. Type while switching modes. Let an old response arrive last. Try supported and impossible values with punctuation, unit variants and long localized names. Wrong results are worse than a useful empty state. Keep constraints, uncertainty, important warnings and the way to act with the item through detail, Back, confirmation and reload.
- Move through multiple options one keystroke at a time. Changing focus or previewing a choice must not trigger an irreversible action. Test the first, an interior and the last item. In the isolated fixture, commit the selection, drop the response after a successful write and retry. Read back exactly one transaction with the expected identity, quantity and total.
- Scroll the intended target into view, show the fixed header and on-screen keyboard, and tap where the user can see it. Hit-test its center and usable edges after motion settles. Verify the resulting action. Programmatic selection, a forced click and a screenshot of the control skip different failure modes.
- Compare two genuinely different arrangements at the same size with realistic content. Ask a reviewer to find the decision, the evidence for it and the first place they got stuck. Remove a competing layer and repeat. Keep one clear next action, reveal secondary choices on demand and retain visible exceptions. Reject a cleaner version that loses an important distinction.
- Ask what the first screen uniquely communicates and whether the main interaction earns the polish. Require concrete objections, a competing treatment and a decision backed by first-use results. Repeat the run after the final change. Label subjective preference and missing evidence separately.

## Check the kind of experience the brief promises

A launcher should let a visitor recognize an app, start it, return, recover from an unavailable app and end the session. A directory of paths can be useful for an administrator. It fails that visitor task. Use the platform's real shell and native toolkit for system surfaces. Show a lasting working state with the shell controls and a real app in use. Check the previous session's work stays private. Use the same test for a web tool sold as an editor. Make, change, undo, save and reopen a real item. Keep the scope honest when a prototype can only illustrate it.

Read the [GNOME empty state guidance](https://developer.gnome.org/hig/patterns/feedback/placeholders.html) for what a person can do on first launch. Use [neutral tasks](https://www.gov.uk/service-manual/user-research/using-moderated-usability-testing) before explaining the interface. Record which action the person tried and what happened. A developer replay checks operation. It cannot establish what a new person understands.

## Change shape while the person works

Use content breakpoints. Check the space a component actually gets, including its parent, safe areas, scrollbars and the on-screen keyboard. A tablet in a narrow pane may have less usable width than a phone. Start with one usable column, logical CSS properties, wrapping and intrinsic sizes. Set min-inline-size to zero on shrinking grid and flex children. Keep zoom enabled. Fix the offending box before considering any clipping.

| Transition | Try it in the middle of an action | Failure to look for |
| --- | --- | --- |
| Portrait to landscape and back | Edit the last field, open the keyboard, rotate, fail submission, rotate again and retry | Hidden Retry, lost text, reset focus or two writes |
| Flip phone to cover and open again | Pause playback or start a save. Return after suspension and read back state | Restarted sound, duplicate saves or unexpected autoplay |
| Folded to unfolded | Expand a selected row into a detail pane, fold and return with Back | Wrong row, stale selection, lost scroll anchor |
| Side by side to tabletop | Check vertical and horizontal hinges, a closed pane and a continuous flexible screen | Hinge cuts through captions, dialog, field or primary control |
| Tablet to split view | Drag the divider while using touch, then a hardware keyboard and pointer | Double activation, hover-only menu, unreachable focus |
| TV at viewing distance | Use only arrows, Select and Back. Reach every action, dismiss a modal and recover focus | Directional trap, clipped edge, pointer dependency |
| Tiny or slow embedded client | Try 240 and 320 CSS pixels, long translations, RTL, cold CPU, no JS and a failed bundle | Empty page, horizontal scroll, dead buttons or no accessible alternative |

Keep the same state owner and logical control identities across layouts. Save a recoverable draft when appropriate. Reconcile in-flight mutations against the server. Repeated mounting must never start a second payment, play or reservation. Confirm the active control is actually visible and hit-testable after layout, including sticky bars. Restore focus intentionally if a control disappears.

[Viewport segments](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@media/horizontal-viewport-segments) are optional. When the browser reports two horizontal segments, use the actual [segment rectangles](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Values/env) to put a whole pane in each. For two vertical segments stack the panes. Measure both axes after each change. Intersect every critical box with the gap and fail on overlap. Reposition dialogs and captions too. Fall back to one continuous flow with no assumed hinge width or device names. Keep a manual single-pane choice if the host cannot expose a physical separator.

Record separate results for iPhone Safari in both orientations and iPad Safari in full screen and split view. Check software keyboard dismissal, address bar changes, return from suspension and touch targets around safe areas. Include a hardware keyboard and pointer on iPad. Mark each unavailable target untested.

Do a same-size before and after comparison at every break and one pixel either side. At 400% zoom on a 1280 CSS pixel viewport, recheck [reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html). Keep intrinsically two-dimensional content in its own accessible scroller. Support [both orientations](https://www.w3.org/WAI/WCAG22/Understanding/orientation.html) unless one is essential. Check [directional TV navigation](https://developer.android.com/training/tv/get-started/navigation) on a target remote. A resized window cannot certify a hinge, mobile Safari, memory eviction, a remote or a real device.

## Find a measurable speed win

1. Trace a cold navigation, first useful action and return trip separately. Identify the slowest request chain, largest decode, layout shift source and longest main-thread task. Change one cause. Keep a functional control and compare both builds on identical inputs. A fast blank page fails.
2. Deliver usable HTML early. Reserve media space. Choose an appropriately sized image, defer nonessential scripts and decoders, and avoid loading full video or audio before intent. Test a failed import, unreliable network and warm cache after a new release. Retain captions, consent, privacy and integrity checks.
3. Keep the signed-off picture, captions and mix together. Check the decoded result in stereo and folded to mono at matched loudness. Listen on small speakers and TV at low level. Mark exact masked words, peaks and late impacts. Change competing layers first. Repeat after transcoding. Preserve mute, time, volume and selected track through rotation and reconnection. Respect reduced motion. Leave listening quality open if no listening occurred.

Run the installed Lighthouse from the skill directory against one public or isolated synthetic URL. Set URL to the expected canonical page including its trailing slash when applicable. Use a fresh private output folder. Treat reports as sensitive.

```sh
set -eu
out=$(mktemp -d)
for n in 1 2 3
do
  lighthouse "$URL" --chrome-flags=--headless --output=json --output-path="$out/$n-m.json"
  lighthouse "$URL" --preset=desktop --chrome-flags=--headless --output=json --output-path="$out/$n-d.json"
done
python3 scripts/check_lighthouse.py --series "$URL" "$out/1-m.json" "$out/1-d.json" "$out/2-m.json" "$out/2-d.json" "$out/3-m.json" "$out/3-d.json"
```

Use `--final EXPECTED_URL` only for a known redirect. Keep all runs, including slow ones. Use the [stock mobile](https://github.com/GoogleChrome/lighthouse/blob/main/core/config/constants.js) and [desktop](https://github.com/GoogleChrome/lighthouse/blob/main/core/config/desktop-config.js) presets. The series check compares the display, network, CPU and configured and observed browser identities.

For release evidence the checker uses the stock navigation audit lists and weights from [Lighthouse 12.6.1](https://github.com/GoogleChrome/lighthouse/blob/v12.6.1/core/config/default-config.js) and [13.0.1](https://github.com/GoogleChrome/lighthouse/blob/v13.0.1/core/config/default-config.js). Other releases need their own verified profile. The two-file check still reports budgets without certifying a series. A missing stock audit, error, unexpected weight or fractional binary score invalidates the series. [Lighthouse scoring](https://github.com/GoogleChrome/lighthouse/blob/v13.0.1/core/scoring.js) drops inapplicable results with a null score from the weighted mean. Never zero a failed audit. Reports cannot prove that an audit was truly inapplicable. Inspect the tested page and capture setup.

To add a version, resolve both presets with `initializeConfig("navigation", config)` from that release's [configuration code](https://github.com/GoogleChrome/lighthouse/blob/v13.0.1/core/config/config.js). Compare the categories, audit IDs, modes and weights against the installed [audit implementations](https://github.com/GoogleChrome/lighthouse/blob/v13.0.1/core/audits/audit.js), then confirm on fresh captures. Never edit a report to make it fit. When a report fails, keep all readable measurements, address each overrun and retest the entire series. A diagnostic median can include ineligible reports. A missing or mismatched device profile appears separately as unassigned and stays out of both device summaries. If the middle pair overflows, use the range and individual failures to investigate.

Custom headers, audit filters, precomputed data and different non-device settings can change what gets measured. Keep authenticated diagnostics separate. Capture at least three cold pairs with matching tool, host browser, locale and per-profile settings in 30 minutes. The local check accepts captures up to 24 hours old and one minute of forward skew. Every run must meet the existing budgets. Compare the median and range of each metric with the unchanged build. Investigate [score variability](https://developer.chrome.com/docs/lighthouse/performance/performance-scoring) before calling a speedup. Reports cannot prove their own provenance or which release was served. Record build identity, response status and a functional readback independently.

Check [real visits](https://web.dev/articles/vitals) by route and device class. Report sample window, count and p75 for LCP, INP and CLS separately. A lab blocking-time score cannot establish interaction latency in the field. Mark missing field data unverified.
