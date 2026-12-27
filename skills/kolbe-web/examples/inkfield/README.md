<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# Reserve a print workshop

Use a plain site for static content. Use this small app when the visitor needs to change something that must survive a reload. Copy this directory into a new project outside the installed skills. Node 24 runs the example without packages.

```sh
node --test *.test.mjs providers/*.test.mjs
node server.mjs
```

Open `http://127.0.0.1:4173/en/`, choose June 19 and reserve. Reload, switch language, download the calendar entry, open a private window to check isolation, then cancel from the first window. For a fresh dataset, pass a different absolute database path to the exported `start({file,port:4173})`. The CLI persists in `~/.inkfield-demo/workshops.sqlite`. Keep that file, journals, captures and backups outside the skill and source tree. Each run without a file through the programmatic API uses a new in-memory database.

Choose the later date before switching languages. Confirm the date, UTC time and workshop fee before reserving. Language links carry only a public day preference in the query. A fresh visit without a preference keeps the ordinary default. An empty, stale or repeated date requires a new choice. Opening a link never reserves a seat. A saved reservation takes precedence over a link, even if the dates disagree.

The server trusts a verified session or, for local guests, possession of a random one-day browser cookie. Store only its digest. Submit the form binding from the preceding GET with each booking change. A 412 means another tab changed the active identity. The page reads the new guest’s booking with the latest selected day and leaves any new submission to the visitor. The loopback demo shares a cookie domain with other services on that host. Use a trusted machine, synthetic data and a dedicated browser profile. Lost cookies leave reservations behind. Before public use require accounts, secure cookies on a dedicated HTTPS origin, expiry and recovery rules, abuse limits, retention, backups and restore tests. This example never deploys itself.

One visitor can reserve one place. A single database transaction protects the final seat. A repeated request for that date returns the existing booking. A lost response calls for a fresh read before another write. The [SQLite API](https://nodejs.org/api/sqlite.html) is synchronous. Keep transactions short and never wait for the network inside one. For multiple hosts move the reservation transaction and uniqueness checks to shared storage. Keep owner checks on reads, writes and exports.

The [iCalendar file](https://www.rfc-editor.org/rfc/rfc5545.html) uses a stable identifier and UTC. It is a snapshot. Canceling here cannot remove a downloaded event. Verify the date and time in the destination calendar before promising compatibility.

## Check access before publishing

Without the booking script, each language route shows the workshop, dates in UTC, fee and a link to reload. Each date links to a fresh preview. Select one and switch languages while the script is unavailable. The selected date should follow you without a reservation. A seat requires a working script and a successful reservation. Test with scripting disabled and with the module request blocked. Neither page should show a working form or claim a reservation.

Use Tab and Shift+Tab, then test just the direction pad and Enter. From the page, Down reaches the selected date. Use the radio group's arrow keys to choose another date, then Enter to reserve. From the confirmation, Down moves through available actions. Verify the focus indicator after a failed save, retry and cancellation. Check that directional keys alone never submit.

Turn a narrow cover display sideways, unfold it, then resize into split view during a save. The selected date and pending state should survive and produce one booking. When the browser exposes two segments, verify the hinge clears controls and text. Check actual hardware before claiming support for a specific phone or TV remote.

For a local browser check, point `INKFIELD_CHROME` at an installed Chromium executable. If Node cannot resolve an existing `puppeteer-core` package, set `INKFIELD_PUPPETEER` to its absolute directory. Run `node --test access.test.mjs`. Without the browser flag only the portable checks run.

The browser test uses a temporary profile and a loopback database. It checks the visible focus outline and message in each language at 240 by 180 CSS pixels, fills one date, changes language with the second selected, drops a successful save response and delays both kinds of recovery during resize. It uses an in-memory pending order and never contacts a payment service. It also drops a committed cancellation and interrupts the recovery reads. Only a confirmed empty result from the same guest should announce that cancellation. A stale receipt or refused cancellation should recover the current booking. Check both side-by-side and stacked screens for clipped focus outlines. The test reports unsupported segment simulation separately for each orientation.

## Choose the smallest integration that finishes the job

Use [language review](i18n.md) for another locale and the [sandbox guide](providers/README.md) for Clerk or Stripe. SQLite and calendar export work locally. The provider tests substitute SDKs. Everything below is guidance. Verify the chosen service's current docs, limits, retention and terms at integration time.

| Client job | Boundary and recovery | What to check |
| --- | --- | --- |
| Send a receipt | Save a delivery job with the paid row. Deduplicate by booking and receipt revision. A worker sends only the necessary address and receipt via a restricted server identity. | Keep a local receipt on failure. Retry with the same [Resend idempotency key](https://resend.com/docs/dashboard/emails/idempotency-keys) inside its window. Reconcile uncertain delivery before resending. |
| Accept artwork | Authorize an owner-scoped, fresh object key and a short [signed upload](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html). A reused key can overwrite a file. Limit size and type, validate content and quarantine before release. | Test expired access, another owner, interruption and deletion. Give a keyboard file picker, cancel and announced progress. Load upload code on demand. |
| Measure a campaign | Define one question. Keep the analytics SDK and requests absent until opt-in where required. Avoid personal data, session IDs and free text. | Refuse and revoke with equal ease. Check the network before consent and after withdrawal. The task must work with tracking blocked. |
| Edit or find content | Prefer a build-time CMS export or local index. Separate preview and published records. Filter private results on the server before counts or snippets. | Simulate a stale index and outage. Retain a known public version, empty results and keyboard navigation. Never cache private hits publicly. |
| Choose a location or appointment | Offer address text, directions link and time zone before loading a map. Request location only on action. The booking database owns availability. | Test denied location, daylight saving, duplicate requests and the last slot. Give a list alternative to the map. |
| Connect another account | Use [OAuth authorization code with PKCE](https://www.rfc-editor.org/rfc/rfc9700.html), exact redirects, state bound to the browser, narrow scopes and server-side token storage. | Reject a swapped callback. Revoke and disconnect cleanly. Avoid loading an SDK on unrelated pages. |
| Call an API or receive a webhook | Fix the destination server-side, check the response schema, enforce timeouts and cap response size. Verify signatures on raw bytes, reject stale events and deduplicate by durable business key. | Retry only safe operations with bounded backoff and jitter. Honor Retry-After. Test timeout after commit, changed signatures, replay and out-of-order events. Give a status check and recovery action. |

For every addition name the system of record, who can read, export or delete data, what leaves the site and when it expires. Measure new scripts, requests, first interaction, layout shifts and animation frame times on the same device before and after. Keep independent pages free of vendor cost. Test keyboard focus, reduced motion, touch and narrow layouts against [WCAG 2.2](https://www.w3.org/TR/WCAG22/). Use the web skill's Lighthouse audit separately. Local timings do not establish field performance.
