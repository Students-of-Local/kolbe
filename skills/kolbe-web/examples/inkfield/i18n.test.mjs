// SPDX-License-Identifier: AGPL-3.0-only

import assert from 'node:assert/strict';
import test from 'node:test';
import { copy, dayQuery, localeFor, money, preferredDay, selectDay, translate, when } from './ui/app.js';

function check(lang, table) {
  const tokens = (text) => text.match(/{\w+}/g)?.sort() ?? [];
  assert.deepEqual(Object.keys(table).sort(), Object.keys(copy.en).sort(), 'missing or extra key');
  for (const [key, english] of Object.entries(copy.en)) {
    const plural = typeof english === 'object';
    if (plural)
      assert.deepEqual(
        Object.keys(table[key]).sort(),
        new Intl.PluralRules(lang).resolvedOptions().pluralCategories.sort(),
        'plural categories',
      );
    for (const text of plural ? Object.values(table[key]) : [table[key]]) {
      assert.ok(text.trim(), 'blank string');
      assert.deepEqual(tokens(text), tokens(plural ? english.other : english), 'placeholder mismatch');
      if (lang !== 'en')
        assert.ok(!(plural ? Object.values(english) : [english]).includes(text), 'untranslated string');
    }
  }
}

test('translation coverage, placeholders and plural forms', () => {
  for (const [lang, table] of Object.entries(copy)) {
    check(lang, table);
    for (const n of [0, 1, 2, 3, 11, 100, 1000000]) {
      const result = translate(lang, 'dates', { n });
      assert.ok(result.includes(new Intl.NumberFormat(lang).format(n)));
      assert.doesNotMatch(result, /undefined|[{}]/);
    }
    assert.match(when(lang, '2027-06-19')[1], /UTC$/);
  }
  assert.match(when('en', '2027-06-19')[0], /19/);
  assert.match(when('en', '2027-06-19')[1], /14:00/);
  assert.equal(money('en', 8500), '$85');
  assert.match(money('es', 8550), /85,50/);
  assert.match(money('ar', 8500), /USD/);
  assert.equal(localeFor('/ar/'), 'ar');
  assert.equal(localeFor('/constructor/'), 'en');
  assert.equal(localeFor('/fr/'), 'en');
  assert.equal(translate('fr', 'reserve'), copy.en.reserve);
});

test('bad dictionaries fail for the intended reason', () => {
  const { reserve, ...missing } = copy.es;
  assert.throws(() => check('es', missing), /missing or extra key/);
  assert.throws(() => check('es', { ...copy.es, reserve: copy.en.reserve }), /untranslated string/);
  assert.throws(() => check('es', { ...copy.es, cost: 'Precio {amount}' }), /placeholder mismatch/);
  assert.throws(() => check('ar', { ...copy.ar, dates: copy.es.dates }), /plural categories/);
});

test('a day link can select only a single offered choice', () => {
  const days = ['2034-02-01', '2034-11-30', '2035-01-07'].map((value, i) => ({ value, checked: i === 1 }));
  const selected = () => days.filter(day => day.checked);
  selectDay('?other=1', days);
  assert.deepEqual(selected(), [days[1]]);
  for (const day of days) {
    selectDay('?day=' + day.value, days);
    assert.deepEqual(selected(), [day]);
  }
  days[1].disabled = true;
  for (const arg of ['', 'stale', days[1].value, days[0].value + '&day=' + days[2].value, '%00']) {
    days[0].checked = true;
    selectDay('?day=' + arg, days);
    assert.deepEqual(selected(), []);
  }
  selectDay('?day=anything', []);
});

test('public links distinguish no choice from rejected input without copying unrelated parameters', () => {
  const offered = ['2034-02-01', '2034-11-30'];
  for (const [query, expected] of [
    ['?language=en', ''], ['?day=stale', '?day='], ['?day=&source=omit', '?day='],
    ['?day=' + offered[0] + '&day=' + offered[0], '?day='],
    ['?source=omit&day=' + offered[1], '?day=' + offered[1]],
  ]) assert.equal(dayQuery(preferredDay(query, offered)), expected);
});

test('Arabic prices stay isolated without a sentence stop against their digits', () => {
  for (const cents of [8500, 12345]) {
    const price = money('ar', cents);
    assert.match(price, /^\u2066.*USD.*\u2069$/u);
    for (const [key, text] of Object.entries(copy.ar)) {
      if (typeof text !== 'string' || !text.includes('{price}')) continue;
      const rendered = translate('ar', key, { price });
      assert.ok(rendered.endsWith(price), key);
    }
  }
});
