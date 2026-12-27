// SPDX-License-Identifier: AGPL-3.0-only

import { createHash, randomBytes, randomUUID } from 'node:crypto';
import { mkdirSync, readFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { homedir } from 'node:os';
import { join } from 'node:path';
import { DatabaseSync } from 'node:sqlite';
import { pathToFileURL } from 'node:url';
import { gzipSync } from 'node:zlib';
import { createProviders, ordersSchema } from './providers/index.mjs';
import { copy, dayQuery, money, preferredDay, translate, when } from './ui/app.js';

const days = ['2027-06-12', '2027-06-19'];

function workshop(template, lang, day) {
  const [day0, day1] = days;
  const [date0, time0] = when(lang, day0);
  const [date1, time1] = when(lang, day1);
  const values = {
    ...copy[lang], lang, dir: lang === 'ar' ? 'rtl' : 'ltr', day0, day1, date0, date1, time0, time1,
    cost: translate(lang, 'cost', { price: money(lang, 8500) }),
    query: dayQuery(day),
    picked0: day === day0 ? ' · ' + copy[lang].picked : '',
    picked1: day === day1 ? ' · ' + copy[lang].picked : '',
    notice: day === '' ? copy[lang].unavailable + ' ' : '',
  };
  return template.replace(/{{(\w+)}}/g, (_, key) =>
    values[key].replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('"', '&quot;'));
}

function guest(db, req, res) {
  const token = /(?:^|; *)inkfield=([a-f0-9]{64})(?:;|$)/.exec(req.headers.cookie)?.[1];
  const digest = (value) => 'guest:' + createHash('sha256').update(value).digest('hex');
  if (token) {
    const owner = digest(token);
    if (db.prepare('SELECT 1 FROM guests WHERE owner=? AND expires>unixepoch()').get(owner)) return owner;
  }
  if (!res) return null;
  const fresh = randomBytes(32).toString('hex');
  const owner = digest(fresh);
  db.exec('DELETE FROM guests WHERE expires<=unixepoch()');
  db.prepare('INSERT INTO guests(owner,expires) VALUES(?,unixepoch()+86400)').run(owner);
  res.setHeader('Set-Cookie', 'inkfield=' + fresh + '; HttpOnly; SameSite=Lax; Path=/; Max-Age=86400');
  return owner;
}

function reservation(db, owner) {
  return db
    .prepare(`SELECT id, day, state FROM bookings LEFT JOIN orders ON orders.booking=bookings.id
    WHERE owner=?`)
    .get(owner);
}

function calendar({ id, day }) {
  const date = day.replaceAll('-', '');
  const stamp = new Date().toISOString().replace(/[-:]|\.\d+/g, '');
  return [
    'BEGIN:VCALENDAR',
    'VERSION:2.0',
    'PRODID:-//Inkfield//Studio//EN',
    'BEGIN:VEVENT',
    'UID:' + id + '@inkfield.example',
    'DTSTAMP:' + stamp,
    'DTSTART:' + date + 'T140000Z',
    'DTEND:' + date + 'T160000Z',
    'SUMMARY:Sunprint Studio',
    'END:VEVENT',
    'END:VCALENDAR',
    '',
  ].join('\r\n');
}

async function read(req) {
  if (req.headers['content-type']?.split(';')[0] !== 'application/json') return null;
  let body = '';
  req.setEncoding('utf8');
  for await (const chunk of req) {
    body += chunk;
    if (body.length > 512) return null;
  }
  try {
    return JSON.parse(body);
  } catch {
    return null;
  }
}

function change(db, owner, data, remove) {
  db.exec('BEGIN IMMEDIATE');
  try {
    const current = reservation(db, owner);
    if (remove && current?.id !== data.id) return 404;
    if (!remove && current?.day === data.day) return 200;
    if (current && (!remove || ![null, 'failed', 'expired'].includes(current.state))) return 409;
    if (remove) db.prepare('DELETE FROM bookings WHERE owner=? AND id=?').run(owner, data.id);
    else {
      const { capacity } = db.prepare('SELECT capacity FROM studio').get();
      if (db.prepare('SELECT count(*) AS n FROM bookings WHERE day=?').get(data.day).n >= capacity)
        return 'full';
      db.prepare('INSERT INTO bookings(id,owner,day) VALUES(?,?,?)').run(randomUUID(), owner, data.day);
    }
    db.exec('COMMIT');
    return 200;
  } finally {
    if (db.isTransaction) db.exec('ROLLBACK');
  }
}

export async function start({ port = 0, file = ':memory:', capacity, clerk, stripe, clients } = {}) {
  if (capacity !== undefined && (!Number.isSafeInteger(capacity) || capacity < 1))
    throw Error('Invalid capacity');
  const db = new DatabaseSync(file);
  db.exec(
    `PRAGMA busy_timeout=2000;
    CREATE TABLE IF NOT EXISTS bookings(id TEXT PRIMARY KEY, owner TEXT UNIQUE NOT NULL, day TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS studio(id INTEGER PRIMARY KEY CHECK(id=1),capacity INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS guests(owner TEXT PRIMARY KEY, expires INTEGER NOT NULL);
    ${ordersSchema}`,
  );
  db.prepare('INSERT OR IGNORE INTO studio VALUES (1,?)').run(capacity ?? 8);
  if (capacity !== undefined && db.prepare('SELECT capacity FROM studio').get().capacity !== capacity) {
    db.close();
    throw Error('Conflicting capacity');
  }
  const salt = randomBytes(32);
  let origin, providers;
  const files = new Map([
    ['/app.js', 'text/javascript'],
    ['/style.css', 'text/css'],
    ['/poster.svg', 'image/svg+xml'],
  ]);
  const assets = new Map();
  function store(path, body) {
    assets.set(path, { body, gzip: gzipSync(body) });
  }
  for (const path of files.keys()) store(path, readFileSync(new URL('./ui' + path, import.meta.url)));
  let html = readFileSync(new URL('./ui/index.html', import.meta.url), 'utf8');
  if (clerk)
    html = html.replace('<script type="module"', '<script src="/account.js"></script><script type="module"');
  // Bounded variants only. No visitor data or raw query is stored in the asset map.
  for (const lang of Object.keys(copy))
    for (const day of [null, '', ...days]) store('/' + lang + '/' + dayQuery(day), workshop(html, lang, day));
  async function serve(req, res) {
    const send = (code, body = '', type = 'text/plain') => {
      res.writeHead(code, { 'Content-Type': type + '; charset=utf-8' });
      res.end(body);
    };
    res.setHeader('Cache-Control', 'no-store');
    res.setHeader('X-Content-Type-Options', 'nosniff');
    res.setHeader('Referrer-Policy', 'same-origin');
    if ('http://' + req.headers.host !== origin || !req.url.startsWith('/') || req.url.startsWith('//'))
      return send(403);
    const url = new URL(req.url, origin);
    if (url.origin !== origin) return send(403);
    if (await providers?.handle(req, res, url)) return;
    res.setHeader(
      'Content-Security-Policy',
      providers?.csp || "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; object-src 'none'",
    );
    const path = url.pathname;
    const get = req.method === 'GET';
    function asset(name, type) {
      const { body, gzip } = assets.get(name);
      res.setHeader('Vary', 'Accept-Encoding');
      if (req.headers['accept-encoding']?.split(',').some((v) => v.trim() === 'gzip')) {
        res.setHeader('Content-Encoding', 'gzip');
        return send(200, gzip, type);
      }
      return send(200, body, type);
    }
    if (get && files.has(path)) return asset(path, files.get(path));
    if (get && /^\/(?:[a-z]{2}(?:-[A-Za-z]{2})?\/?)?$/.test(path)) {
      const query = dayQuery(preferredDay(url.searchParams, days));
      if (!assets.has(path)) {
        res.setHeader('Location', '/en/' + query);
        return send(302);
      }
      return asset(path + query, 'text/html');
    }
    const download = /^\/api\/booking\/([a-f0-9-]{36})\/calendar\.ics$/.exec(path);
    if (path !== '/api/booking' && !(get && download)) return send(404);
    if (!get && req.headers.origin !== origin) return send(403);
    const remove = req.method === 'DELETE';
    if (!get && !remove && req.method !== 'POST') return send(405);
    const data = get ? null : await read(req);
    const owner = clerk ? await providers.identity(req) : guest(db, req, get && !download && res);
    if (!owner) return clerk ? send(401) : send(403, 'cookies');
    // Guest IDs already derive from 256 random bits. Keep their form binding across servers.
    const account = createHash('sha256')
      .update(clerk ? salt : 'guest-form')
      .update(owner)
      .digest('hex');
    res.setHeader('X-Inkfield-Account', account);
    if (!get) {
      if (req.headers['x-inkfield-account'] !== account) return send(412);
      if (
        !data ||
        Object.keys(data).length !== 1 ||
        (remove ? typeof data.id !== 'string' : !days.includes(data.day))
      )
        return send(400);
      const code = change(db, owner, data, remove);
      if (code === 'full') return send(409, code);
      if (code !== 200) return send(code);
    }
    const record = reservation(db, owner);
    const booking = record ? { id: record.id, day: record.day } : null;
    if (download) {
      if (download[1] !== booking?.id) return send(404);
      res.setHeader('Content-Disposition', 'attachment; filename="sunprint.ics"');
      return send(200, calendar(booking), 'text/calendar');
    }
    send(
      200,
      JSON.stringify({
        booking,
        paymentState: record?.state ?? null,
        checkout: !!providers?.checkout,
        signedIn: !!clerk,
      }),
      'application/json',
    );
  }
  const server = createServer((req, res) =>
    serve(req, res).catch(() => {
      if (!res.headersSent) res.writeHead(500);
      res.end();
    }),
  );
  const close = () =>
    new Promise((resolve) =>
      server.close(() => {
        db.close();
        resolve();
      }),
    );
  try {
    await new Promise((resolve, reject) => server.once('error', reject).listen(port, '127.0.0.1', resolve));
    origin = 'http://127.0.0.1:' + server.address().port;
    if (clerk || stripe)
      providers = createProviders(
        { db, origin, clerk, stripe, fallbackIdentity: (req) => guest(db, req) },
        clients,
      );
    return { origin, db, close };
  } catch (e) {
    await close();
    throw e;
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const dir = join(homedir(), '.inkfield-demo');
  mkdirSync(dir, { recursive: true, mode: 0o700 });
  console.log((await start({ port: 4173, file: join(dir, 'workshops.sqlite') })).origin);
}
