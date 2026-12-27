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
