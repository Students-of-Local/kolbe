// SPDX-License-Identifier: MIT
import assert from 'node:assert/strict';
import test from 'node:test';
import { language, match } from './language.mjs';

const supported = { fr: 'ltr', de: 'ltr', ar: 'rtl', 'zh-Hant': 'ltr', zh: 'ltr', en: 'ltr' };
function fixture() {
  let saved = null;
  const store = {
    getItem: () => saved,
    setItem: (_, name) => { saved = name; },
    removeItem: () => { saved = null; },
  };
  const catalogs = Object.fromEntries(Object.keys(supported).map(k => [k, { label: k, retry: k }]));
  const options = { supported, catalogs, key: 'test.lang', fields: ['label', 'retry'],
    fallback: 'en', storage: () => store, preferences: () => ['ar-EG'] };
  return { store, options, start: () => language({ ...options,
    storage: () => options.storage(), preferences: () => options.preferences() }) };
}

test('ordered preferences retain regional formats, skip malformed tags and respect scripts', () => {
  assert.deepEqual(match([null, 7, 'en_US', '*', 'fr-CA-u-nu-latn', 'de'], supported),
    { name: 'fr', format: 'fr-CA-u-nu-latn' });
  assert.equal(match(['zh-TW'], supported).name, 'zh-Hant');
  assert.equal(match(['zh-Hans-CN'], supported).name, 'zh');
  assert.equal(match(['sr-Latn', 'de-AT'], { sr: 'ltr', de: 'ltr' }).name, 'de');
  assert.equal(match(['pt-BR'], { 'pt-PT': 'ltr' }), null);
  assert.equal(match(['de-CH'], { de: 'ltr', 'de-CH': 'ltr' }).name, 'de-CH');
  assert.equal(match(['constructor', 'toString', '__proto__'], supported), null);
});

test('link applies to this navigation only and never overwrites a choice', () => {
  const { start, options, store } = fixture();
  const app = start();
  assert.equal(app.choose('fr').pending, null);
  assert.equal(app.navigate('de-DE').lang, 'de');
  options.preferences = () => ['zh-TW'];
  assert.equal(app.view().lang, 'de');
  assert.equal(app.navigate().lang, 'fr');
  assert.equal(app.navigate('bad_tag').lang, 'fr');
  assert.equal(start().view().lang, 'fr');
  assert.equal(store.getItem(), 'fr');
  app.navigate('de');
  assert.equal(app.choose('').lang, 'zh-Hant');
  assert.equal(start().view().lang, 'zh-Hant');
  options.preferences = () => ['ar'];
  assert.equal(app.view().dir, 'rtl');
  options.preferences = () => [];
  assert.equal(app.view().lang, 'en');
  assert.throws(() => app.choose('constructor'), RangeError);
});

test('an incomplete catalog falls back as a whole and recovery keeps the preference', () => {
  const { start, options } = fixture();
  const app = start();
  const ar = options.catalogs.ar;
  for (const bad of [null, {}, { label: 'x', retry: ' ' }]) {
    options.catalogs.ar = bad;
    const state = app.choose('ar');
    assert.ok(state.missing);
    assert.deepEqual([state.lang, state.dir, state.format, state.text], ['en', 'ltr', 'en', options.catalogs.en]);
  }
  delete options.catalogs.ar;
  assert.ok(start().view().missing);
  options.catalogs.ar = ar;
  assert.equal(app.retry().dir, 'rtl');
  options.supported = { en: 'ltr' };
  assert.ok(start().view().missing);
  options.supported = supported;
  assert.equal(start().view().lang, 'ar');
  delete options.catalogs.en.retry;
  assert.throws(start, /fallback/);
});

test('failed deletion exposes the old override on restart until retry succeeds', () => {
  const { start, store } = fixture();
  const app = start();
  app.choose('fr');
  const remove = store.removeItem;
  store.removeItem = () => { throw Error('blocked'); };
  assert.equal(app.choose('').pending, 'write');
  assert.equal(app.view().lang, 'ar');
  assert.equal(start().view().lang, 'fr');
  store.removeItem = () => {};
  assert.equal(app.retry().pending, 'write');
  store.removeItem = remove;
  assert.equal(app.retry().pending, null);
  assert.equal(start().view().lang, 'ar');
});

test('blocked reads and writes retry separately and never undo a newer selection', () => {
  const { start, store, options } = fixture();
  store.setItem('test.lang', 'de');
  options.storage = () => { throw Error('denied'); };
  const app = start();
  assert.equal(app.view().pending, 'read');
  options.storage = () => store;
  assert.equal(app.retry().lang, 'de');
  options.storage = () => { throw Error('denied'); };
  const other = start();
  assert.equal(other.choose('fr').pending, 'write');
  options.storage = () => store;
  assert.equal(other.retry().pending, null);
  assert.equal(start().view().lang, 'fr');
});
