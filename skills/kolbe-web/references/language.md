# Change language without losing work

Start in the reader's language from the first complete screen. Ship reviewed message catalogs with the app.
Keep a labeled language switch in the same place on every route, including errors and signed-out pages.
Use each language's own name and script. A flag, IP address, time zone or account name cannot choose for someone.

## Choose once per navigation

1. A supported language in a direct link wins for that visit. Opening a German link with French saved shows
   German. The next unlocalized page and its restart show French. Reloading the German link requests German again.
   Give the link its own temporary entry in the switch. Choosing any language, even the displayed one,
   replaces that entry and saves the choice without rewriting the URL.
2. Otherwise use the user's explicit choice. Keep the same storage key through updates. Automatic removes
   the override. A failed write or removal affects this session only. Show the failure and let the reader retry.
   If removal fails, explain that the old setting may return after restart. A read error must never
   overwrite the saved choice. If storage accepted the change but reading it back failed, keep the
   in-session language and retry the read. Another tab may already have saved a newer preference.
3. In Automatic, try the browser's languages in order, then a complete fallback. Ignore malformed or unsupported
   links. Try the exact canonical name first. Try its specific parents, a likely script and a compatible base
   language before moving to the next preference. This example adds a likely-script check
   to [RFC 4647 lookup](https://www.rfc-editor.org/rfc/rfc4647#section-3.4) with
   [Intl.Locale](https://tc39.es/ecma402/#sec-Intl.Locale.prototype.maximize). Offer explicit script catalogs
   where necessary. For example, zh-TW can use zh-Hant. Do not silently substitute zh-Hans or a sibling region.
4. When a chosen resource disappears, keep the choice and show one complete fallback with a warning.
   Restore the catalog before retrying. If the fallback itself is broken, stop the release.

On a server, honor the site's explicit choices before negotiating a neutral URL. Parse Accept-Language
weights, exclusions and wildcards with an HTTP library. Send the actual Content-Language. Separate cached
responses by the inputs used, or make personalized pages private. Keep direct links reachable without a
redirect loop. Avoid logging the preference list. See [W3C language negotiation](https://www.w3.org/International/questions/qa-when-lang-neg).

## Try the browser reference

Run `node --test skills/kolbe-web/scripts/language.test.mjs` at the repository root. For the optional
offline browser test, set `KOLBE_PLAYWRIGHT` to an existing Playwright module name or absolute path and
`CHROME_BIN` to the executable if using an existing Chromium build. Rerun the same command.
It loads the example below in memory, exercises keyboard input and simulates storage failures.

For a manual trial, copy
[language.mjs](../scripts/language.mjs) and the following `index.html` into one empty directory.
Serve it locally with `python3 -m http.server 8000 --bind 127.0.0.1` from that directory.
Open `http://127.0.0.1:8000/?order=7#notes`. Choose Français, visit `/?lang=de&order=7#notes`,
then return to the first URL. Repeat, this time choosing Deutsch on the German page. Check which
language survives each return. No translation account is needed. The sample copy needs fluent review.

```html
<!doctype html>
<html lang="en" dir="ltr">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Notes</title>
<style>
  body { font: 1rem/1.5 system-ui, sans-serif; margin: 1rem; max-inline-size: 32rem; }
  button, select, textarea { box-sizing: border-box; font: inherit; max-inline-size: 100%; }
  button, select { min-block-size: 2.5em; padding-inline: .4em; }
  select, textarea { display: block; inline-size: 100%; }
  textarea { min-block-size: 6em; }
</style>
<label><span id="language">Language</span>
  <select id="picker">
    <option value="">Automatic</option>
    <option value="en" lang="en">English</option>
    <option value="fr" lang="fr">Français</option>
    <option value="de" lang="de">Deutsch</option>
    <option value="ar" lang="ar" dir="rtl">العربية</option>
    <option id="visit" value=":visit" disabled hidden></option>
    <option id="unread" value=":unread" disabled hidden></option>
    <option id="retired" disabled hidden></option>
  </select>
</label>
<p role="status" id="status"></p>
<button id="retry" type="button" hidden>Retry</button>
<p><bdi id="weight"></bdi> · <bdi id="price"></bdi></p>
<label for="notes" id="caption">Notes</label>
<textarea id="notes" dir="auto"></textarea>
<script type="module">
import { language } from '/language.mjs';
const el = id => document.getElementById(id);
const picker = el('picker'), retry = el('retry'), retired = el('retired');
const fields = ['language', 'auto', 'caption', 'retry', 'visit', 'missing', 'read', 'write', 'remove'];
const row = (...values) => Object.fromEntries(fields.map((k, i) => [k, values[i]]));
const catalogs = {
  en: row('Language', 'Automatic', 'Notes', 'Retry', 'This link',
    'Language unavailable.', 'Cannot read preference.', 'Choice not saved. Retry to keep it.',
    'Automatic is temporary. Your old choice may return on restart. Retry to save.'),
  fr: row('Langue', 'Automatique', 'Notes', 'Réessayer', 'Ce lien',
    'Langue indisponible.', 'Préférence illisible.', 'Choix non enregistré. Réessayez pour le conserver.',
    'Mode automatique temporaire. Votre ancien choix peut revenir au redémarrage. Réessayez pour enregistrer.'),
  de: row('Sprache', 'Automatisch', 'Notizen', 'Erneut versuchen', 'Dieser Link',
    'Sprache nicht verfügbar.', 'Einstellung nicht lesbar.', 'Auswahl nicht gespeichert. Versuchen Sie es erneut.',
    'Automatisch gilt nur vorübergehend. Nach dem Neustart kann die alte Auswahl zurückkehren. Bitte erneut versuchen.'),
  ar: row('اللغة', 'تلقائي', 'ملاحظات', 'حاول مجددًا', 'هذا الرابط',
    'اللغة غير متاحة.', 'تعذرت قراءة التفضيل.', 'لم يُحفظ اختيارك. أعد المحاولة لحفظه.',
    'الوضع التلقائي مؤقت. قد تعود اللغة السابقة عند إعادة التشغيل. أعد المحاولة لحفظ اختيارك.'),
};
const app = language({ supported: { en: 'ltr', fr: 'ltr', de: 'ltr', ar: 'rtl' },
  key: 'orders.language', catalogs, fields, fallback: 'en' });
function render({ lang, dir, text, format, choice, link, missing, pending }) {
  document.documentElement.lang = lang;
  document.documentElement.dir = dir;
  document.title = text.caption;
  for (const id of ['language', 'caption', 'retry']) el(id).textContent = text[id];
  picker.options[0].textContent = text.auto;
  retired.value = retired.textContent = choice;
  retired.hidden = !choice || [...picker.options].some(o => o !== retired && o.value === choice);
  const visit = el('visit');
  visit.hidden = !link;
  const name = [...picker.options].find(option => option.lang === link);
  visit.textContent = link ? text.visit + ' · ' + name.textContent : '';
  const unread = el('unread');
  unread.hidden = pending !== 'read' || !!link;
  unread.textContent = text.read;
  picker.value = link ? visit.value : unread.hidden ? choice : unread.value;
  const issue = pending === 'write' && !choice ? 'remove' : pending;
  el('status').textContent = [missing && text.missing, issue && text[issue]].filter(Boolean).join(' ');
  if (!missing && !pending && document.activeElement === retry) picker.focus();
  retry.hidden = !missing && !pending;
  const amount = options => new Intl.NumberFormat(format, options);
  el('weight').textContent = amount({ style: 'unit', unit: 'kilogram' }).format(2.5);
  el('price').textContent = amount({ style: 'currency', currency: 'CAD', currencyDisplay: 'code' }).format(19.95);
}
function arrive() { render(app.navigate(new URL(location.href).searchParams.get('lang'))); }
picker.addEventListener('change', () => render(app.choose(picker.value)));
retry.addEventListener('click', () => render(app.retry()));
addEventListener('pageshow', event => {
  if (event.persisted) render(app.restore());
});
addEventListener('popstate', arrive);
addEventListener('languagechange', () => render(app.view()));
arrive();
</script>
</html>
```

A cached history entry keeps the existing editor. Refresh the saved preference on a persisted
`pageshow`, keeping any unsaved choice and any active link. A read failure leaves Automatic selectable.
Call `arrive()` after your router pushes a URL. Use the same choice rules on the server and client.
The sample reads the [languagechange event](https://developer.mozilla.org/en-US/docs/Web/API/Window/languagechange_event)
and changes labels in place. Keep the editor, selection, undo stack, validation and route intact.
A reload needs the app's own consented draft storage. Never store a draft with the language preference.
Set [lang](https://www.w3.org/International/questions/qa-html-language-declarations) and
[dir](https://www.w3.org/International/questions/qa-html-dir) on the document, isolate mixed text with
`bdi`, use logical CSS properties and test keyboard order, focus, 320 px width and 200% zoom.

## Review the meaning

Give translators a screenshot, action, audience, tone, available width, glossary and consequence for each
stable message ID. Include errors, accessibility labels, offline screens, notifications and receipts.
In [Inkfield](../examples/inkfield/i18n.md), reserving a place does not charge the fee. Have an independent
fluent reader complete the task without the source text and explain what was charged, when and how to undo it.
Record language, script, region, disputed wording, reviewer, correction and retest. Hold any unverified locale.

Keep whole sentences and named parameters together. Check keys, placeholders, markup and every required
[CLDR plural category](https://unicode.org/reports/tr35/tr35-numbers.html#Language_Plural_Rules)
in CI. Select forms with `Intl.PluralRules` or the platform's message formatter. Exercise zero, fractions and
category boundaries. Use a known instant and explicit time zone with `Intl.DateTimeFormat`. Test decimal
separators, digit shapes, long text, screen readers and mixed-script names. A new display format must never
convert the underlying amount, currency, unit or time. Treat generated translations as drafts.

## Native software

- On Apple platforms, use [String Catalogs](https://developer.apple.com/documentation/xcode/localizing-and-varying-text-with-a-string-catalog)
  for localizable strings, translator comments and plural variations. Follow the app's selected language in Settings.
- On Android, declare supported resources and use [per-app languages](https://developer.android.com/guide/topics/resources/app-languages).
  Keep one source of preference. Restore the draft and selection after activity recreation.
- For Windows packaged apps, consult [ApplicationLanguages](https://learn.microsoft.com/en-us/uwp/api/windows.globalization.applicationlanguages.primarylanguageoverride).
  For Linux, use [GLib gettext](https://docs.gtk.org/glib/i18n.html) or [Qt translation support](https://doc.qt.io/qt-6/i18n-source-translation.html).
  Keep the same message IDs in custom renderers and rebuild accessible labels from localized resources.

Test on each target with a fresh install, an upgrade, a suspended editor and a cold restart. Switch while
typing, remove a translation, restore it and retry. Confirm the caret, unfinished composition, back stack,
money and units. A browser pass cannot establish native behavior or translation accuracy.
