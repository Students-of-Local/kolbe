// SPDX-License-Identifier: AGPL-3.0-only

import assert from 'node:assert/strict';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { start } from './server.mjs';

const accounts = new Map();
const call = async (app, cookie, method = 'GET', body, path = '/api/booking', origin = app.origin) => {
  const response = await fetch(app.origin + path, {
    method,
    headers: {
      cookie,
      origin,
      'content-type': 'application/json',
      'X-Inkfield-Account': accounts.get(cookie) ?? '',
    },
    body: JSON.stringify(body),
  });
  const issued = response.headers.get('set-cookie')?.split(';')[0];
  if (issued) accounts.set(issued, response.headers.get('x-inkfield-account'));
  return response;
};

test('reserve the last place, restart, export a calendar and cancel as the owner', async (t) => {
  const dir = mkdtempSync(join(tmpdir(), 'inkfield-'));
  const options = { file: join(dir, 'proof.sqlite'), capacity: 1 };
  let app = await start(options);
  t.after(async () => {
    await app.close();
    rmSync(dir, { recursive: true, force: true });
  });
  const request = (...args) => call(app, ...args);
  const guests = await Promise.all(
    ['', ''].map(async (v) => {
      const r = await request(v);
      assert.equal((await r.json()).booking, null);
      assert.match(r.headers.get('set-cookie'), /HttpOnly/);
      return r.headers.get('set-cookie').split(';')[0];
    }),
  );
  const data = { day: '2027-06-19' };
  await assert.rejects(start({ ...options, capacity: 2 }), /Conflicting capacity/);
  const second = await start({ file: options.file });
  const results = await Promise.all([
    request(guests[0], 'POST', data),
    call(second, guests[1], 'POST', data),
  ]);
  await second.close();
  assert.deepEqual(results.map((r) => r.status).sort(), [200, 409]);
  const i = results.findIndex((r) => r.ok);
  const { booking } = await results[i].json();
  const owner = guests[i],
    other = guests[1 - i];
  await app.close();
  app = await start(options);
  assert.deepEqual((await (await request(owner)).json()).booking, booking);
  assert.deepEqual((await (await request(owner, 'POST', data)).json()).booking, booking);
  assert.equal((await (await request(other)).json()).booking, null);
  const calendar = '/api/booking/' + booking.id + '/calendar.ics';
  assert.equal((await request(other, 'GET', undefined, calendar)).status, 404);
  const event = await request(owner, 'GET', undefined, calendar);
  assert.match(event.headers.get('content-type'), /^text\/calendar/);
  const lines = (await event.text()).split('\r\n');
  for (const line of [
    'BEGIN:VEVENT',
    'UID:' + booking.id + '@inkfield.example',
    'DTSTART:20270619T140000Z',
    'DTEND:20270619T160000Z',
    'END:VEVENT',
  ])
    assert.ok(lines.includes(line));
  const id = { id: booking.id };
  assert.equal((await request(other, 'DELETE', id)).status, 404);
  assert.equal((await request(owner, 'DELETE', id, undefined, 'https://example.org')).status, 403);
  assert.equal((await request(owner, 'DELETE', id)).status, 200);
  assert.equal((await request(owner, 'GET', undefined, calendar)).status, 404);
  for (const bad of [
    { day: '2027-06-20' },
    { ...data, owner },
    { ...data, amount: 1 },
    { day: 'x'.repeat(513) },
  ])
    assert.equal((await request(other, 'POST', bad)).status, 400);
  assert.equal((await request(other, 'POST', data)).status, 200);
  for (const path of ['/server.mjs', '/proof.sqlite', '/ui/index.html', '/providers/index.mjs'])
    assert.equal((await fetch(app.origin + path)).status, 404);
  assert.equal((await fetch(app.origin + '/fr/')).url, app.origin + '/en/');
});

const day = { day: '2027-06-12' };
const session = async (app) => (await call(app, '')).headers.get('set-cookie').split(';')[0];

test('two new guest tabs cannot submit under the other tab’s cookie', async (t) => {
  const app = await start();
  t.after(app.close);
  const [first, second] = await Promise.all([session(app), session(app)]);
  const stale = accounts.get(first);
  assert.ok(stale && stale !== accounts.get(second));
  for (const token of ['', stale]) {
    const result = await fetch(app.origin + '/api/booking', {
      method: 'POST',
      headers: {
        cookie: second,
        origin: app.origin,
        'Content-Type': 'application/json',
        'X-Inkfield-Account': token,
      },
      body: JSON.stringify(day),
    });
    assert.equal(result.status, 412);
  }
  assert.equal(app.db.prepare('SELECT count(*) AS n FROM bookings').get().n, 0);
  assert.equal((await call(app, second, 'POST', day)).status, 200);
});

test('only server-issued, unexpired guest cookies can reserve, export and cancel', async (t) => {
  const app = await start({ capacity: 1 });
  t.after(app.close);
  const cookie = await session(app);
  for (const missing of ['', 'inkfield=' + '0'.repeat(64)]) {
    const rejected = await call(app, missing, 'POST', day);
    assert.equal(rejected.status, 403);
    assert.equal(await rejected.text(), 'cookies');
    assert.equal(rejected.headers.get('set-cookie'), null);
  }
  assert.equal(app.db.prepare('SELECT count(*) AS n FROM bookings').get().n, 0);
  const { booking } = await (await call(app, cookie, 'POST', day)).json();
  const url = '/api/booking/' + booking.id + '/calendar.ics';
  const { seconds } = app.db.prepare('SELECT expires-unixepoch() AS seconds FROM guests').get();
  assert.ok(seconds > 86340 && seconds <= 86400);
  app.db.exec('UPDATE guests SET expires=unixepoch()');
  for (const result of [
    await call(app, cookie, 'GET', undefined, url),
    await call(app, cookie, 'DELETE', { id: booking.id }),
    await call(app, cookie, 'POST', day),
  ]) {
    assert.equal(result.status, 403);
    assert.equal(result.headers.get('set-cookie'), null);
  }
  const fresh = await call(app, cookie);
  assert.equal((await fresh.json()).booking, null);
  assert.notEqual(fresh.headers.get('set-cookie').split(';')[0], cookie);
  assert.equal(app.db.prepare('SELECT id FROM bookings').get().id, booking.id);
});

test('capacity is counted under a write lock even before the first booking', async (t) => {
  const dir = mkdtempSync(join(tmpdir(), 'inkfield-lock-'));
  const file = join(dir, 'places.sqlite');
  const app = await start({ file, capacity: 1 });
  const other = await start({ file });
  t.after(async () => {
    await Promise.all([app.close(), other.close()]);
    rmSync(dir, { recursive: true, force: true });
  });
  other.db.exec('PRAGMA busy_timeout=0');
  const compete = () => other.db.exec('BEGIN IMMEDIATE; ROLLBACK');
  compete();
  // Run the competing writer during the actual count, before the first INSERT.
  const attempts = [];
  app.db.aggregate('count', {
    start: 0,
    step: (n) => n + 1,
    result(n) {
      try {
        compete();
        attempts.push('acquired');
      } catch (error) {
        attempts.push(error.errcode);
      }
      return n;
    },
  });
  assert.equal((await call(app, await session(app), 'POST', day)).status, 200);
  assert.deepEqual(attempts, [5]); // SQLITE_BUSY
  compete();
});

test('guest server started before checkout sees and protects every active order', async (t) => {
  const dir = mkdtempSync(join(tmpdir(), 'inkfield-orders-'));
  const file = join(dir, 'places.sqlite');
  const guest = await start({ file });
  const stripe = {
    publishableKey: ['pk', 'test', 'fixture'].join('_'),
    secretKey: ['rk', 'test', 'fixture'].join('_'),
    webhookSecret: ['whsec', 'fixture'].join('_'),
  };
  const payments = {
    checkout: {
      sessions: {
        create: ({ metadata }) => ({
          metadata,
          livemode: false,
          id: 'test-session',
          status: 'open',
          mode: 'payment',
          client_secret: 'fixture',
          amount_total: 8500,
          currency: 'usd',
        }),
      },
    },
  };
  const checkout = await start({ file, stripe, clients: { payments } });
  t.after(async () => {
    await Promise.all([guest.close(), checkout.close()]);
    rmSync(dir, { recursive: true, force: true });
  });
  assert.equal((await fetch(checkout.origin + '/en/')).headers.get('referrer-policy'), 'same-origin');
  const cookie = await session(checkout);
  const { booking } = await (await call(checkout, cookie, 'POST', day)).json();
  const { id } = booking;
  const screen = await call(checkout, cookie, 'GET', undefined, '/checkout?id=' + id);
  assert.equal(screen.status, 200);
  assert.equal(screen.headers.get('referrer-policy'), 'same-origin');
  assert.equal((await call(checkout, cookie, 'POST', {}, '/checkout/session?id=' + id)).status, 200);
  for (const state of ['open', 'pending', 'paid']) {
    if (state !== 'open') checkout.db.prepare('UPDATE orders SET state=? WHERE booking=?').run(state, id);
    const seen = await (await call(guest, cookie)).json();
    assert.deepEqual(seen.booking, booking);
    assert.equal(seen.checkout, false);
    assert.equal(seen.paymentState, state);
    assert.equal((await call(guest, cookie, 'DELETE', { id })).status, 409);
  }
  assert.deepEqual((await (await call(checkout, cookie)).json()).booking, booking);
});

test('Clerk creates the account promise before the booking module runs', async (t) => {
  const clerk = {
    publishableKey: ['pk', 'test', Buffer.from('demo.clerk.accounts.dev$').toString('base64')].join('_'),
    secretKey: ['sk', 'test', 'fixture'].join('_'),
  };
  let userId;
  const app = await start({
    clerk,
    clients: {
      auth: { authenticateRequest: () => ({ isAuthenticated: !!userId, toAuth: () => ({ userId }) }) },
    },
  });
  t.after(app.close);
  const html = await (await fetch(app.origin + '/en/')).text();
  assert.match(html, /<script src="\/account\.js"><\/script>\s*<script type="module" src="\/app\.js">/);
  assert.match(await (await fetch(app.origin + '/account.js')).text(), /window\.inkfieldAccount\s*=/);
  assert.equal((await call(app, '')).status, 401);
  userId = 'first';
  const account = (await call(app, '')).headers.get('x-inkfield-account');
  assert.ok(account);
  userId = 'second';
  const submit = (token) =>
    fetch(app.origin + '/api/booking', {
      method: 'POST',
      headers: { origin: app.origin, 'X-Inkfield-Account': token, 'Content-Type': 'application/json' },
      body: JSON.stringify({ day: '2027-06-12' }),
    });
  assert.equal((await submit(account)).status, 412);
  const fresh = await call(app, '');
  assert.equal((await fresh.json()).booking, null);
  assert.equal((await submit(fresh.headers.get('x-inkfield-account'))).status, 200);
});
