// SPDX-License-Identifier: AGPL-3.0-only

import assert from 'node:assert/strict';
import test from 'node:test';
import { start } from './server.mjs';
import { bookingView, copy, direction, money, when } from './ui/app.js';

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
    const retry = fallback.match(/<a id="reload" href="([^"]*)">([^<]+)<\/a>/);
    assert.equal(retry[2], copy[lang].retry);
    const pending = response.url + '?day=stale';
    assert.equal(new URL(retry[1], pending).href, pending);
    assert.doesNotMatch(fallback, /<form|<button/);
    assert.match(html, /<form hidden>/);
    assert.match(html, /<section id="confirmation" hidden>/);
  }
  for (const table of ['guests', 'bookings'])
    assert.equal(app.db.prepare('SELECT count(*) AS n FROM ' + table).get().n, 0);
});

test('each localized HTML response carries only an offered day or an explicit empty preference', async t => {
  const app = await start();
  t.after(app.close);
  const root = app.origin + '/en/';
  const plain = await (await fetch(root)).text();
  const [first, second] = [...plain.matchAll(/name="day"[^>]*value="([^"]+)"/g)].map(m => m[1]);
  assert.ok(first && second && first !== second);
  for (const lang of Object.keys(copy)) {
    for (const [raw, query] of [
      ['?day=' + second + '&other=omit', '?day=' + second], ['?day=stale', '?day='],
      ['?day=' + first, '?day=' + first], ['?day=' + first + '&day=' + second, '?day='],
      ['?day=%22%3Eomit', '?day='], ['?day=', '?day='], ['?other=omit', ''], ['', ''],
    ]) {
      const encoding = query === '?day=' + second ? 'identity' : 'gzip';
      const response = await fetch(app.origin + '/' + lang + '/' + raw, {
        headers: { 'Accept-Encoding': encoding },
      });
      assert.equal(response.headers.get('content-encoding'), encoding === 'gzip' ? 'gzip' : null);
      assert.equal(response.status, 200);
      assert.equal(response.headers.get('cache-control'), 'no-store');
      assert.equal(response.headers.get('set-cookie'), null);
      const html = await response.text();
      assert.doesNotMatch(html, /omit|{{/);
      const links = [...html.matchAll(/<a lang="([^"]+)" href="([^"]+)"/g)];
      assert.deepEqual(links.map(m => m[1]).sort(), Object.keys(copy).sort());
      for (const [, locale, href] of links) assert.equal(href, '/' + locale + '/' + query);
    }
  }
  assert.equal(await (await fetch(root)).text(), plain);
  assert.equal(app.db.prepare('SELECT count(*) AS n FROM guests').get().n, 0);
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

test('cancellation notice requires an empty confirmed read from the pending account', () => {
  const dates = [{ value: '2027-06-19' }];
  const read = (data, owner = 'guest') => bookingView(data, owner, 'guest', dates);
  assert.ok(read({ booking: null }).removed);
  assert.equal(read({ booking: null }, 'different').removed, false);
  assert.equal(bookingView({ booking: null }, 'guest', undefined, dates).removed, false);
  const next = read({ booking: { id: 'replacement', day: dates[0].value } });
  assert.equal(next.removed, false);
  assert.equal(next.reserved, dates[0]);
  assert.throws(() => read({ booking: null }, null));
  for (const data of [{}, { booking: {} }, { booking: null, paymentState: 'paid' }])
    assert.throws(() => read(data));
});

// Optional local integration. The portable suite needs only Node.
async function launchBrowser(t) {
  const { createRequire } = await import('node:module');
  const puppeteer = createRequire(import.meta.url)(process.env.INKFIELD_PUPPETEER ?? 'puppeteer-core');
  const browser = await puppeteer.launch({
    executablePath: process.env.INKFIELD_CHROME, headless: true, pipe: true,
    args: ['--disable-extensions', '--disable-background-networking', '--disable-sync',
      '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'],
  });
  t.after(() => browser.close());
  return browser;
}

async function checkBrowser(t, lang) {
  const app = await start({ capacity: 1 });
  t.after(app.close);
  const browser = await launchBrowser(t);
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
  const inspect = async (stage, expected, message, keyboard = true) => {
    const result = await page.evaluate(async () => {
      await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)));
      const node = document.activeElement, status = document.querySelector('#status');
      const bounds = (el) => {
        const rect = el.getBoundingClientRect();
        const style = getComputedStyle(el);
        const pad = parseFloat(style.outlineWidth) + parseFloat(style.outlineOffset);
        return [rect.top - pad, rect.bottom + pad, rect.left - pad, rect.right + pad].map(Math.round);
      };
      const target = node.labels?.[0] ?? node, style = getComputedStyle(target);
      const article = document.querySelector('article'), box = article.getBoundingClientRect();
      const clip = getComputedStyle(article).overflowY === 'visible' ? [0, innerHeight, 0, innerWidth]
        : [box.top, box.top + article.clientHeight, box.left, box.left + article.clientWidth];
      const ring = parseFloat(style.outlineWidth) > 0 && !['none', 'hidden'].includes(style.outlineStyle) &&
        style.outlineColor !== 'rgba(0, 0, 0, 0)' && style.outlineColor !== style.backgroundColor;
      return { active: node.id || node.localName, target: bounds(target), ring, clip: clip.map(Math.round),
        text: status.textContent, status: bounds(status), width: innerWidth, height: innerHeight,
        scrollWidth: document.documentElement.scrollWidth };
    });
    const [upper, lower, start, end] = result.clip;
    const fits = ([top, bottom, left, right]) => top >= Math.max(upper, 0) && bottom <= Math.min(lower, result.height) &&
      left >= Math.max(start, 0) && right <= Math.min(end, result.width) && bottom > top && right > left;
    if (result.active !== expected || !fits(result.target) || result.scrollWidth > result.width || (keyboard && !result.ring) ||
        (message && (result.text !== copy[lang][message] || !fits(result.status)))) misses.push({ stage, ...result });
  };
  const paused = async (method, action, width, height, stage, keyboard = true) => {
    const pending = Promise.withResolvers();
    hold = { method, resolve: pending.resolve };
    await action();
    const requestId = await pending.promise;
    // Put progress near the bottom before shrinking the layout.
    await size(420, 760);
    await page.$eval('#status', el => el.scrollIntoView({ block: 'end' }));
    await size(width, height);
    await inspect(stage, 'status', method === 'GET' ? 'loading' : 'saving', keyboard);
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
  const selected = () => page.$eval('form', form => form.elements.day.value);
  const follow = async (locale) => {
    const selector = '#languages a[lang="' + locale + '"]';
    await Promise.all([page.waitForNavigation(), page.click(selector)]);
    await visible('#reserve:enabled');
    const destination = new URL(page.url());
    assert.equal(destination.pathname, '/' + locale + '/');
    assert.deepEqual([...destination.searchParams], [['day', second]]);
    assert.equal(await selected(), second);
    assert.ok((await page.$eval('#cost', el => el.textContent)).includes(money(locale, 8500)));
  };
  app.db.prepare("INSERT INTO bookings VALUES ('occupied','other',?)").run(first);
  await key('Enter');
  await page.waitForFunction(text => document.querySelector('#status').textContent === text, {}, copy[lang].full);
  await inspect('capacity', 'date0', 'full');
  await key('ArrowDown');
  await size(390, 844);
  for (const locale of Object.keys(copy).filter(key => key !== lang)) await follow(locale);
  await size(1280, 850);
  await follow(lang);
  assert.deepEqual(writes, ['POST']); // Only the refused attempt on the first date.
  await page.focus('nav a:last-child');
  await key('Tab');
  await inspect('translated date', 'date1');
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
  assert.deepEqual(writes, ['POST', 'POST']);
  assert.deepEqual(app.db.prepare('SELECT day FROM bookings WHERE id != ?').all('occupied').map(r => r.day), [second]);
  const confirmation = async () => {
    assert.equal(await page.$eval('#summary > bdi', el => el.textContent), when(lang, second)[1]);
    return page.$eval('#summary', el => el.textContent);
  };
  assert.equal(await confirmation(), when(lang, second).join(' · '));
  const check = await paused('GET', () => page.click('#check'), 400, 200, 'payment check', false);
  app.db.prepare('DELETE FROM orders WHERE booking=?').run(booking.id);
  await cdp.send('Fetch.continueRequest', { requestId: check });
  await visible('#cancel');
  await page.goto(app.origin + '/' + lang + '/?day=' + first);
  await visible('#cancel');
  assert.equal(await confirmation(), when(lang, second).join(' · '));
  assert.equal(await selected(), second);
  assert.ok(await page.$$eval('#languages a', (links, value) =>
    links.every(a => new URL(a.href).searchParams.get('day') === value), second));
  await page.reload();
  await visible('#cancel');
  await size(240, 180);
  await page.click('#cancel');
  await visible('#reserve:enabled');
  await inspect('canceled', 'date1', 'removed', false);
  assert.deepEqual(writes, ['POST', 'POST', 'DELETE']);
  assert.deepEqual(app.db.prepare('SELECT id FROM bookings').all().map(row => row.id), ['occupied']);

  const bookAgain = async () => {
    await key('Enter');
    await visible('#cancel');
    return app.db.prepare('SELECT id FROM bookings WHERE day=?').get(second).id;
  };
  const cancel = async () => { await page.focus('#cancel'); await key('Enter'); };
  // A stale receipt and a protected order both refuse removal. Recover the current reservation.
  const stale = await bookAgain();
  const replacement = crypto.randomUUID();
  app.db.prepare('UPDATE bookings SET id=? WHERE id=?').run(replacement, stale);
  for (const code of [404, 409]) {
    if (code === 409) app.db.prepare("INSERT INTO orders (booking,attempt,state) VALUES (?, 'busy','pending')").run(replacement);
    const response = page.waitForResponse(r => r.url() === api && r.request().method() === 'DELETE');
    await cancel();
    assert.equal((await response).status(), code);
    await visible('#retry');
    app.db.prepare('DELETE FROM orders WHERE booking=?').run(replacement);
    await key('Enter');
    await visible('#cancel');
    assert.equal(await page.$eval('#status', el => el.textContent), '');
    assert.ok((await page.$eval('#calendar', el => el.href)).includes(replacement));
  }
  const drop = async id => {
    await cdp.send('Fetch.failRequest', { requestId: id, errorReason: 'Failed' });
    await visible('#retry');
    assert.equal(await page.$eval('#status', el => el.textContent), copy[lang].failure);
  };
  await drop(await paused('DELETE', cancel, 240, 180, 'cancel pending'));
  assert.deepEqual(app.db.prepare('SELECT id FROM bookings').all().map(row => row.id), ['occupied']);
  await drop(await paused('GET', () => key('Enter'), 340, 215, 'cancel read'));
  const limited = await paused('GET', () => key('Enter'), 240, 180, 'delayed read');
  await cdp.send('Fetch.fulfillRequest', { requestId: limited, responseCode: 429 });
  await visible('#retry');
  await inspect('rate limited', 'retry', 'failure');
  await key('Enter');
  await visible('#reserve:enabled');
  await inspect('recovered cancellation', 'date1', 'removed');
  assert.deepEqual(writes, ['POST', 'POST', 'DELETE', 'POST', 'DELETE', 'DELETE', 'DELETE']);

  // A fresh guest's empty form cannot confirm the previous guest's cancellation.
  await bookAgain();
  await drop(await paused('DELETE', cancel, 240, 180, 'switched guest'));
  app.db.exec('DELETE FROM guests');
  await key('Enter');
  await visible('#reserve:enabled');
  assert.equal(await page.$eval('#status', el => el.textContent), '');

  for (const [axis, orientation, width, offset] of [['horizontal', 'vertical', 784, 440], ['vertical', 'horizontal', 400, 340]]) {
    await size(width, 720);
    try {
      await cdp.send('Emulation.setDeviceMetricsOverride', { width, height: 720, deviceScaleFactor: 1, mobile: true,
        displayFeature: { orientation, offset, maskLength: 26 }, devicePosture: { type: 'folded' } });
    } catch (error) {
      t.diagnostic(axis + ' segment simulation unavailable: ' + error.message);
      continue;
    }
    const info = await page.evaluate(axis => {
      const segments = window.viewport?.segments;
      if (segments?.length !== 2) return null;
      const [start, end] = axis === 'horizontal' ? ['left', 'right'] : ['top', 'bottom'];
      const low = segments[0][end], high = segments[1][start];
      const overlaps = [...document.querySelectorAll('h1, nav a, #intro, label, #status, #reserve')].filter(el => {
        const r = el.getBoundingClientRect(), article = el.closest('article');
        const clipped = article && getComputedStyle(article).overflowY !== 'visible' && article.getBoundingClientRect();
        return Math.max(r[start], clipped ? clipped[start] : 0) < high &&
          Math.min(r[end], clipped ? clipped[end] : Infinity) > low;
      }).map(el => el.id || el.localName);
      return { low, high, overlaps };
    }, axis);
    if (!info) {
      t.diagnostic(axis + ' geometry unavailable. Hinge untested.');
      continue;
    }
    assert.deepEqual(info, { low: offset, high: offset + 26, overlaps: [] });
    await page.focus('nav a:last-child');
    await key('Tab');
    await inspect(axis + ' date', 'date1');
    await key('Tab');
    await inspect(axis + ' reserve', 'reserve');
    t.diagnostic(axis + ' segments reported with a 26 pixel gap.');
  }
  const prior = writes.slice();
  for (const day of ['', 'stale', first + '&day=' + second]) {
    await page.goto(app.origin + '/' + lang + '/?day=' + day + '&unrelated=omit');
    await visible('form');
    assert.ok(await page.$$eval('#languages a', links => links.every(a => a.search === '?day=')));
    assert.equal(await selected(), '');
    assert.ok(await page.$eval('#reserve', el => el.disabled));
    assert.equal(await page.$eval('#status', el => el.textContent), copy[lang].unavailable);
    await key('Enter');
    await page.click('label[for=date1]');
    await visible('#reserve:enabled');
    assert.equal(await selected(), second);
    assert.equal(await page.$eval('#status', el => el.textContent), '');
  }
  assert.deepEqual(writes, prior);
  assert.deepEqual(misses, []);
}

if (process.env.INKFIELD_CHROME) {
  test('fallback language links and a delayed module preserve the latest offered date', { timeout: 60000 }, async t => {
    const app = await start();
    t.after(app.close);
    const page = await (await launchBrowser(t)).newPage();
    const writes = [];
    let moduleRequest;
    await page.setCacheEnabled(false);
    await page.setRequestInterception(true);
    page.on('request', req => {
      if (new URL(req.url()).origin !== app.origin) return req.abort();
      if (req.method() !== 'GET') writes.push(req.method());
      if (req.url() === app.origin + '/app.js' && moduleRequest) {
        const next = moduleRequest;
        moduleRequest = null;
        return next(req);
      }
      return req.continue();
    });
    const locales = Object.keys(copy);
    const visible = selector => page.waitForSelector(selector, { visible: true });
    const choice = () => page.$eval('form', form => form.elements.day.value);
    const follow = async target => {
      await Promise.all([page.waitForNavigation(), page.click('#languages a[lang="' + target + '"]')]);
      await visible('form');
    };
    await page.goto(app.origin + '/' + locales[0] + '/');
    await visible('form');
    const [first, second] = await page.$$eval('[name=day]', nodes => nodes.map(n => n.value));
    for (const [index, lang] of locales.entries()) {
      await page.setViewport({ width: index ? 390 : 1280, height: 800 });
      const source = app.origin + '/' + lang + '/?day=';
      const target = locales[(index + 1) % locales.length];
      for (const value of [second, 'stale', first + '&day=' + second]) {
        moduleRequest = req => req.abort();
        await page.goto(source + value);
        await visible('#fallback');
        await follow(target);
        assert.equal(await choice(), value === second ? second : '');
        assert.equal(await page.$eval('#reserve', el => el.disabled), value !== second);
      }
      // The date is a GET link while the module is still on its way.
      const hold = () => {
        const pending = Promise.withResolvers();
        moduleRequest = pending.resolve;
        return pending.promise;
      };
      const firstScript = hold();
      const loading = page.goto(source + first);
      const held = await firstScript;
      await visible('#fallback');
      const nextScript = hold();
      const changed = page.waitForNavigation();
      await page.click('#fallback a[href="?day=' + second + '"]');
      await held.continue();
      await (await nextScript).continue();
      await Promise.all([loading, changed]);
      await visible('form');
      assert.equal(await choice(), second);
      await follow(target);
      assert.equal(await choice(), second);
    }
    assert.deepEqual(writes, []);
  });

  test('a 412 refreshes the guest without replaying or reviving a previous choice', { timeout: 30000 }, async t => {
    const app = await start();
    t.after(app.close);
    const page = await (await launchBrowser(t)).newPage();
    const writes = [];
    page.on('request', req => { if (req.method() !== 'GET') writes.push(JSON.parse(req.postData())); });
    const [from, to] = Object.keys(copy);
    await page.goto(app.origin + '/' + from + '/');
    const ready = () => page.waitForSelector('#reserve:enabled', { visible: true });
    await ready();
    const [first, second] = await page.$$eval('[name=day]', nodes => nodes.map(n => n.value));
    await page.click('label[for=date1]');
    await Promise.all([page.waitForNavigation(), page.click('#languages a[lang="' + to + '"]')]);
    await ready();
    assert.equal(new URL(page.url()).searchParams.get('day'), second);
    await page.click('label[for=date0]');
    // A different guest in another tab obtains a new cookie while this form still has its old binding.
    app.db.exec('DELETE FROM guests');
    assert.equal(await page.evaluate(async () => (await fetch('/api/booking')).status), 200);
    const conflict = async () => {
      const rejected = page.waitForResponse(r => r.request().method() === 'POST');
      const reload = page.waitForNavigation();
      await page.click('#reserve');
      assert.equal((await rejected).status(), 412);
      await reload;
    };
    await conflict();
    await ready();
    assert.equal(await page.$eval('form', form => form.elements.day.value), first);
    assert.deepEqual([...new URL(page.url()).searchParams], [['day', first]]);
    assert.deepEqual(writes, [{ day: first }]);
    assert.equal(app.db.prepare('SELECT count(*) AS n FROM bookings').get().n, 0);

    // A subsequent rebind to a guest with a seat must show that seat instead.
    app.db.exec('DELETE FROM guests');
    assert.equal(await page.evaluate(async () => (await fetch('/api/booking')).status), 200);
    app.db.prepare("INSERT INTO bookings SELECT 'existing', owner, ? FROM guests").run(second);
    await conflict();
    await page.waitForSelector('#confirmation', { visible: true });
    assert.equal(await page.$eval('#summary', el => el.textContent), when(to, second).join(' · '));
    assert.deepEqual(writes, [{ day: first }, { day: first }]);
    assert.deepEqual(app.db.prepare('SELECT day FROM bookings').all().map(r => r.day), [second]);
  });
  for (const lang of ['en', 'es', 'ar'])
    test('actual keyboard, clipping and delayed recovery in ' + lang, { timeout: 90000 }, t => checkBrowser(t, lang));
}
