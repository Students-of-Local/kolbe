// SPDX-License-Identifier: AGPL-3.0-only

import assert from 'node:assert/strict';
import test from 'node:test';
import { copy, localeFor, money, translate, when } from './ui/app.js';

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
