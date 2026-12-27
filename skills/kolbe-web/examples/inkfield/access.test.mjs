// SPDX-License-Identifier: AGPL-3.0-only

import assert from 'node:assert/strict';
import test from 'node:test';
import { start } from './server.mjs';
import { copy, direction, money, when } from './ui/app.js';

test('every locale offers the schedule, cost and recovery before the module runs', async (t) => {
  const app = await start();
  t.after(app.close);
  for (const lang of ['en', 'es', 'ar']) {
    const response = await fetch(app.origin + '/' + lang + '/');
    assert.equal(response.status, 200);
    assert.match(response.headers.get('content-security-policy'), /default-src 'self'/);
    assert.equal(response.headers.get('set-cookie'), null);
    const html = await response.text();
    assert.ok(html.includes(`<html lang="${lang}" dir="${lang === 'ar' ? 'rtl' : 'ltr'}">`));
    assert.ok(html.includes(copy[lang].intro));
    assert.ok(html.includes(copy[lang].poster));
    assert.doesNotMatch(html, /{{|<noscript/i);
    const fallback = html.match(/<section id="fallback">([\s\S]*?)<\/section>/)[1];
    for (const day of ['2027-06-12', '2027-06-19']) {
      const [date, time] = when(lang, day);
      assert.ok(fallback.includes(`datetime="${day}T14:00:00Z"`));
      assert.ok(fallback.includes(date) && fallback.includes(time));
      assert.ok(html.includes(`value="${day}"`));
    }
    assert.ok(fallback.includes(money(lang, 8500)));
    assert.ok(fallback.includes(copy[lang].fallback));
    assert.ok(fallback.includes(`href="./">${copy[lang].retry}</a>`));
    assert.doesNotMatch(fallback, /<form|<button/);
    assert.match(html, /<form hidden>/);
    assert.match(html, /<section id="confirmation" hidden>/);
  }
  for (const table of ['guests', 'bookings'])
    assert.equal(app.db.prepare('SELECT count(*) AS n FROM ' + table).get().n, 0);
});

test('directional focus leaves radio, activation, shortcuts and ends to the browser', () => {
  const link = { localName: 'a', closest: () => null };
  const day = { localName: 'input', closest: () => true };
  const reserve = { localName: 'button', closest: () => true };
  const step = (target, key, options) => direction({ target, key, ...options }, [link, day, reserve]);
  assert.equal(step({ localName: 'body' }, 'ArrowDown'), day);
  assert.equal(step({ localName: 'h2' }, 'ArrowDown'), day);
  assert.equal(step(reserve, 'ArrowUp'), day);
  assert.equal(step(link, 'ArrowDown'), day);
  assert.equal(step(reserve, 'ArrowDown'), undefined);
  assert.equal(step(link, 'ArrowUp'), undefined);
  for (const key of ['ArrowDown', 'ArrowUp', 'ArrowRight', 'ArrowLeft'])
    assert.equal(step(day, key), undefined);
  for (const key of ['Enter', ' ', 'Tab', 'Escape']) assert.equal(step(reserve, key), undefined);
  for (const flag of ['shiftKey', 'altKey', 'ctrlKey', 'metaKey', 'defaultPrevented', 'isComposing'])
    assert.equal(step(reserve, 'ArrowUp', { [flag]: true }), undefined);
  assert.equal(step({ localName: 'body', isContentEditable: true }, 'ArrowDown'), undefined);
});

// Optional local integration. The portable suite needs only Node.
async function checkBrowser(t, lang) {
  const { createRequire } = await import('node:module');
  const puppeteer = createRequire(import.meta.url)(process.env.INKFIELD_PUPPETEER ?? 'puppeteer-core');
  const app = await start({ capacity: 1 });
  t.after(app.close);
  const browser = await puppeteer.launch({
    executablePath: process.env.INKFIELD_CHROME, headless: true, pipe: true,
    args: ['--disable-extensions', '--disable-background-networking', '--disable-sync',
      '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'],
  });
  t.after(() => browser.close());
  const page = await browser.newPage();
  const cdp = await page.createCDPSession();
  const api = app.origin + '/api/booking';
  const writes = [], misses = [];
  let hold;
  // Pause successful writes after commit and recovery reads before the server sees them.
  await cdp.send('Fetch.enable', { patterns: [
    { urlPattern: '*', requestStage: 'Request' }, { urlPattern: api, requestStage: 'Response' },
  ] });
  cdp.on('Fetch.requestPaused', ({ requestId, request, responseStatusCode }) => {
    if (new URL(request.url).origin !== app.origin)
      return cdp.send('Fetch.failRequest', { requestId, errorReason: 'BlockedByClient' });
    if (request.url === api) {
      if (!responseStatusCode && request.method !== 'GET') writes.push(request.method);
      if (hold && request.method === hold.method &&
          (request.method === 'GET' ? !responseStatusCode : responseStatusCode === 200)) {
        hold.resolve(requestId);
        hold = null;
        return;
      }
    }
    return cdp.send('Fetch.continueRequest', { requestId });
  });
  const size = (width, height) => page.setViewport({ width, height });
  const key = (name) => page.keyboard.press(name);
  const visible = (selector) => page.waitForSelector(selector, { visible: true });
  const inspect = async (stage, expected, message) => {
    const result = await page.evaluate(async () => {
      await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)));
      const node = document.activeElement, status = document.querySelector('#status');
      const bounds = (el) => {
        const rect = el.getBoundingClientRect();
        const style = getComputedStyle(el);
        const pad = parseFloat(style.outlineWidth) + parseFloat(style.outlineOffset);
        return [rect.top - pad, rect.bottom + pad, rect.left - pad, rect.right + pad].map(Math.round);
      };
      return { active: node.id || node.localName, target: bounds(node.labels?.[0] ?? node),
        text: status.textContent, status: bounds(status), width: innerWidth, height: innerHeight,
        scrollWidth: document.documentElement.scrollWidth };
    });
    const fits = ([top, bottom, left, right]) => top >= 0 && bottom <= result.height && left >= 0 && right <= result.width;
    if (result.active !== expected || !fits(result.target) || result.scrollWidth > result.width ||
        (message && (result.text !== copy[lang][message] || !fits(result.status)))) misses.push({ stage, ...result });
  };
  const paused = async (method, action, width, height, stage) => {
    const pending = Promise.withResolvers();
    hold = { method, resolve: pending.resolve };
    await action();
    const requestId = await pending.promise;
    // Put progress near the bottom before shrinking the layout.
    await size(420, 760);
    await page.$eval('#status', el => el.scrollIntoView({ block: 'end' }));
    await size(width, height);
    await inspect(stage, 'status', method === 'GET' ? 'loading' : 'saving');
    return requestId;
  };
  await size(240, 180);
  await page.emulateMediaFeatures([{ name: 'prefers-reduced-motion', value: 'reduce' }]);
  await page.goto(app.origin + '/' + lang + '/');
  await visible('#reserve:enabled');
  assert.equal(await page.evaluate(() => document.activeElement.localName), 'body');
  await key('ArrowDown');
  await inspect('direction pad', 'date0');
  for (const [from, block, arrow, to] of [['date0', 'end', 'ArrowDown', 'date1'], ['date1', 'start', 'ArrowUp', 'date0']]) {
    await page.$eval('#' + from, (el, block) => el.labels[0].scrollIntoView({ block }), block);
    assert.ok(await page.$eval('#' + to, el => {
      const r = el.labels[0].getBoundingClientRect();
      return r.top < 0 || r.bottom > innerHeight;
    }));
    await key(arrow);
    await inspect(arrow, to);
  }
  await page.focus('nav a:last-child');
  await page.$eval('#date0', el => el.labels[0].scrollIntoView({ block: 'start' }));
  await page.evaluate(() => scrollBy(0, 10 - innerHeight));
  await key('Tab');
  await inspect('native Tab', 'date0');
  assert.deepEqual(writes, []);
  const [first, second] = await page.$$eval('[name=day]', nodes => nodes.map(n => n.value));
  app.db.prepare("INSERT INTO bookings VALUES ('occupied','other',?)").run(first);
  await key('Enter');
  await page.waitForFunction(text => document.querySelector('#status').textContent === text, {}, copy[lang].full);
  await inspect('capacity', 'date0', 'full');
  await key('ArrowDown');
  const saved = await paused('POST', () => key('Enter'), 360, 210, 'saving');
  const booking = app.db.prepare('SELECT id FROM bookings WHERE day=?').get(second);
  assert.ok(booking);
  await cdp.send('Fetch.failRequest', { requestId: saved, errorReason: 'Failed' });
  await visible('#retry');
  await inspect('lost response', 'retry', 'failure');
  const retry = await paused('GET', () => key('Enter'), 240, 180, 'retry');
  app.db.prepare("INSERT INTO orders (booking, attempt, state) VALUES (?, 'test', 'pending')").run(booking.id);
  await cdp.send('Fetch.continueRequest', { requestId: retry });
  await visible('#check');
  const check = await paused('GET', () => page.click('#check'), 400, 200, 'payment check');
  app.db.prepare('DELETE FROM orders WHERE booking=?').run(booking.id);
  await cdp.send('Fetch.continueRequest', { requestId: check });
  await visible('#cancel');
  await page.reload();
  await visible('#cancel');
  await size(240, 180);
  await page.click('#cancel');
  await visible('#reserve:enabled');
  await inspect('canceled', 'date1', 'removed');
  assert.deepEqual(writes, ['POST', 'POST', 'DELETE']);
  assert.deepEqual(app.db.prepare('SELECT id FROM bookings').all().map(row => row.id), ['occupied']);

  try {
    await cdp.send('Emulation.setDeviceMetricsOverride', { width: 784, height: 720, deviceScaleFactor: 1, mobile: true,
      displayFeature: { orientation: 'vertical', offset: 440, maskLength: 26 }, devicePosture: { type: 'folded' } });
  } catch (error) {
    t.diagnostic('Segment simulation unavailable: ' + error.message);
  }
  const overlaps = await page.evaluate(() => {
    const segments = window.viewport?.segments;
    if (segments?.length !== 2) return null;
    return [...document.querySelectorAll('h1, nav a, #intro, label, #status, #reserve')].filter(el => {
      const r = el.getBoundingClientRect();
      return r.right > segments[0].right && r.left < segments[1].left;
    }).map(el => el.id || el.localName);
  });
  if (overlaps === null) t.diagnostic('Browser reported no segment geometry. Hinge untested.');
  else {
    assert.deepEqual(overlaps, []);
    t.diagnostic('Reported two segments. No controls or headings cross the hinge.');
  }
  assert.deepEqual(misses, []);
}

if (process.env.INKFIELD_CHROME) {
  for (const lang of ['en', 'es', 'ar'])
    test('actual keyboard, clipping and delayed recovery in ' + lang, { timeout: 90000 }, t => checkBrowser(t, lang));
}
