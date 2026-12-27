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

test('an exact catalog outranks an inferred script even when that script is unavailable', () => {
  const { options } = fixture();
  options.supported = { ...supported, 'zh-Hans': 'ltr', 'sr-Latn': 'ltr', sr: 'ltr' };
  options.catalogs['zh-Hans'] = {};
  options.preferences = () => ['zh'];
  const app = language(options);
  assert.equal(app.view().lang, 'zh');
  const direct = app.navigate('ZH-u-nu-hanidec');
  assert.deepEqual([direct.lang, direct.format, direct.missing], ['zh', 'zh-u-nu-hanidec', false]);
  assert.equal(match(['sr-Latn-RS'], options.supported).name, 'sr-Latn');
  assert.equal(match(['sr-Cyrl-RS'], options.supported).name, 'sr');
  assert.equal(match(['en'], { 'en-Latn': 'ltr' }).name, 'en-Latn');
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

// Opt in with an existing Playwright installation. Only the guide and its module are served in memory.
test('browser keeps the edit and lets a reader persist any link choice', {
  skip: !process.env.KOLBE_PLAYWRIGHT && 'Set KOLBE_PLAYWRIGHT to run the Chromium exercise',
}, async t => {
  const { createRequire } = await import('node:module');
  const { readFile } = await import('node:fs/promises');
  const { chromium } = createRequire(import.meta.url)(process.env.KOLBE_PLAYWRIGHT);
  const browser = await chromium.launch({ executablePath: process.env.CHROME_BIN,
    args: ['--disable-extensions', '--disable-background-networking', '--host-resolver-rules=MAP * ~NOTFOUND'] });
  t.after(() => browser.close());
  const page = await browser.newPage({ locale: 'en-CA', viewport: { width: 240, height: 480 }, serviceWorkers: 'block' });
  page.setDefaultTimeout(4000);
  const source = file => readFile(new URL(file, import.meta.url), 'utf8');
  let html = (await source('../references/language.md')).split('```html\n')[1].split('\n```')[0];
  const module = await source('language.mjs');
  const base = 'https://example.invalid';
  const path = base + '/order?item=a%2Fb&item=9#notes';
  const link = path.replace('?', '?lang=de&');
  await page.route('**/*', route => {
    const url = route.request().url();
    if (url === base + '/language.mjs') return route.fulfill({ contentType: 'text/javascript', body: module });
    if ([path, link].some(address => url === address.split('#')[0]))
      return route.fulfill({ contentType: 'text/html; charset=utf-8', body: html });
    return route.abort();
  });
  const picker = page.locator('#picker'), notes = page.locator('#notes'), status = page.getByRole('status');
  const saved = () => page.evaluate(() => localStorage.getItem('orders.language'));
  await page.goto(path);
  await picker.press('f');
  assert.equal(await saved(), 'fr');
  await page.goto(link);
  assert.equal(await page.locator('html').getAttribute('lang'), 'de');
  assert.equal(await saved(), 'fr');
  await picker.press('d');
  assert.equal(await saved(), 'de');
  await page.goto(path);
  assert.equal(await picker.inputValue(), 'de');
  await picker.selectOption({ value: '' });
  await notes.pressSequentially('Keep 12');
  await notes.press('Shift+ArrowLeft');
  const edit = () => page.evaluate(() => {
    const field = document.getElementById('notes');
    return [field.value, field.selectionStart, field.selectionEnd, document.activeElement.id,
      location.href, document.documentElement.scrollWidth <= innerWidth];
  });
  const expected = ['Keep 12', 6, 7, 'notes', path, true];
  assert.deepEqual(await edit(), expected);
  await page.evaluate(() => {
    Object.defineProperty(navigator, 'languages', { value: ['ar-EG'] });
    dispatchEvent(new Event('languagechange'));
  });
  assert.deepEqual(await edit(), expected);
  assert.equal(await page.locator('html').getAttribute('lang'), 'ar');
  assert.equal(await notes.evaluate(() => getComputedStyle(document.body).direction), 'rtl');
  const formatted = options => new Intl.NumberFormat('ar-EG', options);
  assert.equal(await page.locator('#weight').textContent(), formatted({ style: 'unit', unit: 'kilogram' }).format(2.5));
  assert.equal(await page.locator('#price').textContent(),
    formatted({ style: 'currency', currency: 'CAD', currencyDisplay: 'code' }).format(19.95));

  for (const [method, value, previous, warning] of [
    ['setItem', 'fr', null, 'Choix non enregistré. Réessayez pour le conserver.'],
    ['removeItem', '', 'fr', 'الوضع التلقائي مؤقت. قد تعود اللغة السابقة عند إعادة التشغيل. أعد المحاولة لحفظ اختيارك.'],
  ]) {
    await page.evaluate(name => {
      const original = Storage.prototype[name];
      Storage.prototype[name] = () => {
        Storage.prototype[name] = original;
        throw new Error('Storage denied');
      };
    }, method);
    await picker.selectOption({ value });
    assert.equal(await status.textContent(), warning);
    assert.equal(await saved(), previous);
    assert.deepEqual(await edit(), expected);
    await page.getByRole('button').press('Enter');
    assert.equal(await saved(), value || null);
    assert.equal(await status.textContent(), '');
    assert.ok(await page.getByRole('button').isHidden());
    assert.deepEqual(await edit(), ['Keep 12', 6, 7, 'picker', path, true]);
    await notes.focus();
  }

  // Simulate resuming this frozen editor after another page saved a choice.
  await page.evaluate(() => {
    localStorage.setItem('orders.language', 'de');
    dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true }));
  });
  assert.deepEqual(await edit(), expected);
  assert.equal(await picker.inputValue(), 'de');
  await page.evaluate(() => {
    const get = Storage.prototype.getItem;
    Storage.prototype.getItem = () => { throw Error('denied'); };
    try { dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true })); }
    finally { Storage.prototype.getItem = get; }
  });
  assert.equal(await picker.inputValue(), ':unread');
  await picker.selectOption({ value: '' });
  assert.equal(await saved(), null);
  await page.reload();
  assert.equal(await picker.inputValue(), '');
  await notes.pressSequentially('Keep 12');
  await notes.press('Shift+ArrowLeft');
  // A renderer can preserve the visible string and still destroy an active edit.
  assert.deepEqual(await edit(), expected);
  await page.evaluate(() => {
    addEventListener('languagechange', () => {
      const field = document.querySelector('textarea');
      field.replaceWith(field.cloneNode(true));
    }, { once: true });
    dispatchEvent(new Event('languagechange'));
  });
  const broken = await edit();
  assert.equal(broken[0], expected[0]);
  assert.notEqual(broken[3], 'notes');
  assert.throws(() => assert.deepEqual(broken, expected), assert.AssertionError);
  html = html.replace('function arrive()', `
    const label = catalogs.de.retry;
    delete catalogs.de.retry;
    window.recover = () => { catalogs.de.retry = label; };
    function arrive()`);
  await page.goto(link);
  assert.equal(await page.locator('html').getAttribute('lang'), 'en');
  assert.equal(await page.locator('#visit').textContent(), 'This link · Deutsch');
  await page.evaluate(() => window.recover());
  await page.getByRole('button').click();
  assert.equal(await page.locator('html').getAttribute('lang'), 'de');
  assert.equal(await page.locator('#visit').textContent(), 'Dieser Link · Deutsch');
  assert.equal(await saved(), null);
});


test('history restoration honors a newer preference without dropping an unsaved choice', () => {
  const { start, store } = fixture();
  const frozen = start(), live = start();
  live.choose('fr');
  assert.equal(frozen.restore().lang, 'fr');
  frozen.navigate('ar');
  live.choose('de');
  assert.equal(frozen.restore().lang, 'ar');
  assert.equal(frozen.navigate().lang, 'de');
  store.removeItem = () => { throw Error('denied'); };
  frozen.choose('');
  assert.equal(frozen.restore().pending, 'write');
  assert.equal(frozen.view().lang, 'ar');
  assert.equal(start().view().lang, 'de');
});

test('a returned write with blocked verification never replays over another tab', () => {
  for (const value of ['fr', '']) {
    for (const resume of ['retry', 'restore']) {
      const { store, start } = fixture();
      const app = start();
      app.choose('en');
      const get = store.getItem;
      store.getItem = () => { throw Error('read denied'); };
      assert.equal(app.choose(value).choice, value);
      assert.equal(get(), value || null);
      assert.equal(app.retry().choice, value);
      store.setItem('test.lang', 'de');
      store.getItem = get;
      assert.equal(app[resume]().lang, 'de');
      assert.equal(app.view().pending, null);
      assert.equal(start().view().lang, 'de');
    }
  }
});

test('restoring an unsaved explicit choice keeps it available for a real retry', () => {
  const { start, store } = fixture();
  const app = start();
  app.choose('de');
  const put = store.setItem;
  store.setItem = () => { throw Error('blocked'); };
  assert.equal(app.choose('fr').pending, 'write');
  store.setItem = put;
  assert.equal(app.restore().choice, 'fr');
  assert.equal(start().view().lang, 'de');
  assert.equal(app.retry().pending, null);
  assert.equal(start().view().lang, 'fr');
});
