<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# Optional accounts and sandbox checkout

The workshop runs without either service. From the example root, run `node --test providers/providers.test.mjs` on Node 24. Tests use local SDK doubles, synthetic signatures and a temporary database. They cannot verify a hosted login, a real provider signature, email delivery or a payment network.

For an authorized sandbox, install only the chosen server SDK in the copied app. Import `start` from `./server.mjs` and call `await start({port:4173, file, clerk, stripe})` with a persistent SQLite path and either configuration omitted as needed. Inject credentials from a server secret manager. Keep them out of the repository, browser, request logs and chat. The browser receives the publishable key and, for its own checkout, the short-lived session client secret. The optional pages use English.

## Accounts

Use `@clerk/backend` 3.39.0 with a development instance. Set `clerk` to `{publishableKey, secretKey}`. The [Clerk browser SDK](https://clerk.com/docs/js-frontend/getting-started/quickstart) loads the development domain and refreshes session cookies. The server [verifies requests](https://clerk.com/docs/reference/backend/authenticate-request) against the exact local origin. Authenticated identity always comes from the verified session.

Visit `/sign-up` with a test identity, reserve and reload. Confirm sign-out at `/sign-out` and expect 401 on the booking API. Sign in at `/sign-in` as a different test user. The first reservation and calendar must remain inaccessible. Return to the original user and verify the date. Without Clerk, the guest cookie lasts one day and recovery depends on that browser. Use an account for durable access.

## Payments

Use `stripe` 23.3.0 with an isolated [sandbox](https://docs.stripe.com/sandboxes) and a restricted test key permitting Checkout Session creation, retrieval and expiration. Set `stripe` to `{publishableKey, secretKey, webhookSecret}`. The [Payment and Contact Details Elements](https://docs.stripe.com/payments/accept-a-payment?payment-ui=elements&api-integration=checkout) collect sensitive details. The server prices one seat at USD 85.

Forward [signed snapshot events](https://docs.stripe.com/events/manage-webhook-endpoints) to `http://127.0.0.1:4173/stripe/webhook` with the matching forwarding secret. Subscribe to `checkout.session.completed`, `checkout.session.expired`, `checkout.session.async_payment_succeeded` and `checkout.session.async_payment_failed`. Preserve the exact request bytes.

Reserve and open checkout. Use [test details](https://docs.stripe.com/testing) for a decline, cancel an open session, retry, then exercise delayed failure and success. Check that pending payments lock edits, paid status survives restart and replay creates one admission per booking. The return URL grants nothing. The paid row is the admission record. Add a transactional outbox before adding email or other external fulfillment. If a create response is lost, retry with the original database within 23 hours. After that, reconcile the session in the sandbox before releasing the hold. Keep the same database and configured providers through settlement.
