// SPDX-License-Identifier: AGPL-3.0-only

import { randomUUID } from 'node:crypto';
import { createRequire } from 'node:module';
import { account, page, payment, policy } from './pages.mjs';

const require = createRequire(import.meta.url);
const amount = 8500;
const currency = 'usd';
export const ordersSchema = `CREATE TABLE IF NOT EXISTS orders(
    booking TEXT PRIMARY KEY, attempt TEXT UNIQUE NOT NULL, session TEXT UNIQUE,
    state TEXT NOT NULL, started INTEGER NOT NULL DEFAULT(unixepoch()))`;
const sessionEvents = new Set(
  ['completed', 'async_payment_succeeded', 'async_payment_failed', 'expired'].map(
    (name) => 'checkout.session.' + name,
  ),
);

function matches(session, booking) {
  return (
    session.livemode === false &&
    session.mode === 'payment' &&
    session.amount_total === amount &&
    session.currency === currency &&
    session.metadata?.booking === booking &&
    !!session.id
  );
}

export function createProviders({ db, origin, clerk, stripe, fallbackIdentity }, clients = {}) {
  for (const config of [clerk, stripe].filter(Boolean)) {
    if (!/^pk_test_[\w=-]+$/.test(config.publishableKey) || !/^[rs]k_test_\w+$/.test(config.secretKey))
      throw Error('Use development or sandbox credentials only');
  }
  if (stripe && !/^whsec_\w+$/.test(stripe.webhookSecret)) throw Error('Missing signing secret');
  const domain = clerk && Buffer.from(clerk.publishableKey.slice(8), 'base64').toString().slice(0, -1);
  if (clerk && !/^[a-z0-9-]+\.clerk\.accounts\.dev$/.test(domain))
    throw Error('Invalid Clerk development domain');
  const auth = clerk && (clients.auth ?? require('@clerk/backend').createClerkClient(clerk));
  const payments =
    stripe &&
    (clients.payments ?? new (require('stripe'))(stripe.secretKey, { timeout: 10000, maxNetworkRetries: 0 }));
  const sessions = payments?.checkout.sessions;
  const changing = new Set();
  const csp = clerk ? policy(domain) : undefined;

  async function identity(req) {
    if (!auth) return (await fallbackIdentity?.(req)) ?? null;
    const headers = new Headers();
    for (const h of ['cookie', 'authorization', 'origin', 'user-agent']) {
      if (req.headers[h]) headers.set(h, req.headers[h]);
    }
    let timer;
    try {
      const check = auth.authenticateRequest(new Request(origin + req.url, { headers, method: req.method }), {
        authorizedParties: [origin],
        acceptsToken: 'session_token',
      });
      const state = await Promise.race([
        check,
        new Promise((_, reject) => {
          timer = setTimeout(() => reject(Error('Session verification timed out')), 10000);
        }),
      ]);
      return state.isAuthenticated ? (state.toAuth().userId ?? null) : null;
    } finally {
      clearTimeout(timer);
    }
  }

  db.exec(ordersSchema);
  const order = (id) => db.prepare('SELECT * FROM orders WHERE booking=?').get(id);
  const guard = (id) => ['open', 'pending', 'paid'].includes(order(id)?.state);
  const advance = db.prepare(`UPDATE orders SET state=? WHERE booking=? AND session=? AND
    (state='open' OR (state='pending' AND ? IN ('paid','failed')))`);
  function record(id, session, state) {
    // The one terminal paid row is the admission record. No second side effect.
    return advance.run(state, id, session, state).changes;
  }

  async function webhook(req, send) {
    const chunks = [];
    let size = 0;
    for await (const chunk of req) {
      size += chunk.length;
      if (size > 262144) return send(413);
      chunks.push(chunk);
    }
    let event;
    try {
      event = payments.webhooks.constructEvent(
        Buffer.concat(chunks),
        req.headers['stripe-signature'],
        stripe.webhookSecret,
      );
    } catch {
      return send(400);
    }
    if (!sessionEvents.has(event.type)) return send(200);
    const s = event.data.object;
    const id = s.metadata?.booking;
    if (event.livemode !== false || !id || !matches(s, id)) return send(400);
    const row = order(id);
    if (row?.session !== s.id) return send(row && !row.session ? 503 : 200);
    const state = event.type.endsWith('.expired')
      ? 'expired'
      : event.type.endsWith('.async_payment_failed')
        ? 'failed'
        : s.payment_status === 'paid'
          ? 'paid'
          : 'pending';
    record(id, s.id, state);
    return send(200);
  }

  function claim(id, owner) {
    db.exec('BEGIN IMMEDIATE');
    try {
      if (!db.prepare('SELECT 1 FROM bookings WHERE id=? AND owner=?').get(id, owner)) return null;
      db.prepare(`INSERT INTO orders(booking, attempt, state) VALUES (?, ?, 'open')
        ON CONFLICT(booking) DO UPDATE SET attempt=excluded.attempt, session=NULL, started=unixepoch(),
        state='open' WHERE state IN ('expired','failed')`).run(id, randomUUID());
      const row = order(id);
      db.exec('COMMIT');
      return row;
    } finally {
      if (db.isTransaction) db.exec('ROLLBACK');
    }
  }

  async function begin(id, owner, send) {
    const row = claim(id, owner);
    if (!row) return send(404);
    if (row.state !== 'open') return send(409);
    // A lost create response is retryable only within Stripe's idempotency window.
    if (!row.session && Date.now() / 1000 - row.started >= 23 * 3600) return send(409);
    const s = row.session
      ? await sessions.retrieve(row.session)
      : await Promise.resolve()
          .then(() =>
            sessions.create(
              {
                ui_mode: 'elements',
                mode: 'payment',
                return_url: origin + '/checkout?id=' + encodeURIComponent(id),
                metadata: { booking: id },
                line_items: [
                  {
                    quantity: 1,
                    price_data: { currency, unit_amount: amount, product_data: { name: 'Sunprint Studio' } },
                  },
                ],
              },
              { idempotencyKey: row.attempt },
            ),
          )
          .catch((error) => {
            // Only a confirmed invalid request rules out a remotely created session.
            if (error.type === 'StripeInvalidRequestError' && error.statusCode === 400)
              db.prepare(
                "UPDATE orders SET state='failed' WHERE attempt=? AND session IS NULL AND state='open'",
              ).run(row.attempt);
            throw error;
          });
    if (!matches(s, id)) return send(409);
    const bound = db
      .prepare(`UPDATE orders SET session=? WHERE attempt=? AND state='open'
      AND (session IS NULL OR session=?)`)
      .run(s.id, row.attempt, s.id);
    if (!bound.changes) return send(409);
    // A browser can beat the webhook back to the studio. Only a signed event grants admission.
    if (s.status === 'complete' || s.status === 'expired')
      record(id, s.id, s.status === 'complete' ? 'pending' : 'expired');
    return s.status === 'open' && s.client_secret
      ? send(200, { clientSecret: s.client_secret, attempt: row.attempt })
      : send(409);
  }

  async function handle(req, res, url) {
    const path = url.pathname;
    const route = req.method + ' ' + path;
    function send(status, body = {}, type = 'application/json') {
      res.writeHead(status, {
        'content-type': type + '; charset=utf-8',
        'cache-control': 'no-store',
        'referrer-policy': 'same-origin',
        'content-security-policy': policy(domain, path === '/checkout'),
      });
      res.end(typeof body === 'string' ? body : JSON.stringify(body));
      return true;
    }
    if (auth && route === 'GET /account.js')
      return send(
        200,
        `window.inkfieldAccount = (${account})('${domain}','${clerk.publishableKey}')`,
        'text/javascript',
      );
    if (auth && ['GET /sign-in', 'GET /sign-up', 'GET /sign-out'].includes(route))
      return send(200, page(true), 'text/html');
    if (!payments) return false;
    if (route === 'POST /stripe/webhook') return webhook(req, send);
    if (route === 'GET /checkout.js')
      return send(200, `(${payment})('${stripe.publishableKey}')`, 'text/javascript');
    if (
      !['GET /checkout', 'POST /checkout/session', 'POST /checkout/cancel', 'POST /checkout/verify'].includes(
        route,
      )
    )
      return false;
    if (req.method === 'POST' && req.headers.origin !== origin) return send(403);
    const owner = await identity(req);
    if (!owner) return send(401);
    const booking = db.prepare('SELECT id,day FROM bookings WHERE owner=?').get(owner);
    if (!booking || url.searchParams.get('id') !== booking.id) return send(404);
    const row = order(booking.id);
    if (path === '/checkout')
      return send(
        200,
        page(!!auth, booking, row?.state, row?.session && row.state === 'open' ? row.attempt : ''),
        'text/html',
      );
    if (changing.has(booking.id)) return send(409);
    changing.add(booking.id);
    try {
      if (path === '/checkout/session') return await begin(booking.id, owner, send);
      if (!row?.session || row.state !== 'open' || req.headers['x-inkfield-attempt'] !== row.attempt)
        return send(409);
      if (path === '/checkout/verify') return send(200, { attempt: row.attempt });
      const s = await sessions.expire(row.session);
      if (s.status !== 'expired' || s.id !== row.session) return send(409);
      return send(record(booking.id, s.id, 'expired') || order(booking.id)?.state === 'expired' ? 200 : 409);
    } catch {
      return send(503);
    } finally {
      changing.delete(booking.id);
    }
  }
  return { identity, handle, checkout: !!stripe, guard, csp, paymentState: (id) => order(id)?.state ?? null };
}
