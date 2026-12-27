// SPDX-License-Identifier: MIT

function parse(tag) {
  if (typeof tag !== 'string') return null;
  try { return new Intl.Locale(tag); }
  catch { return null; }
}

// Match one preference at a time. Never silently substitute a different script.
export function match(preferences, supported) {
  for (const tag of preferences) {
    const locale = parse(tag);
    if (!locale) continue;
    const { language, baseName } = locale;
    const { script } = locale.maximize();
    const parts = baseName.split('-');
    const candidates = [baseName];
    while (parts.length > 2) {
      parts.pop();
      candidates.push(parts.join('-'));
    }
    if (script && !locale.script) candidates.push(language + '-' + script);
    if (baseName !== language) candidates.push(language);
    for (const name of candidates) {
      if (Object.hasOwn(supported, name) && new Intl.Locale(name).maximize().script === script)
        return { name, format: locale.toString() };
    }
  }
  return null;
}

export function language({
  supported, catalogs, fields, fallback, key,
  preferences = () => navigator.languages,
  storage = () => localStorage,
}) {
  for (const [name, dir] of Object.entries(supported)) {
    if (parse(name)?.baseName !== name || !['rtl', 'ltr'].includes(dir))
      throw new Error('Expected canonical language tags and explicit directions');
  }
  function complete(name) {
    return Object.hasOwn(supported, name) && Object.hasOwn(catalogs, name) &&
      fields.every(k => typeof catalogs[name]?.[k] === 'string' && catalogs[name][k].trim());
  }
  if (!key || !fields.length || !complete(fallback)) throw new Error('Check storage key and fallback copy');

  let choice = '', link = null, pending = null;
  function read() {
    try {
      choice = parse(storage().getItem(key))?.baseName ?? '';
      pending = null;
    } catch { pending = 'read'; }
  }
  function save() {
    let store;
    try {
      store = storage();
      if (choice) store.setItem(key, choice);
      else store.removeItem(key);
    } catch { pending = 'write'; return; }
    // The mutation returned. If verification is blocked, retry only the read.
    try { pending = store.getItem(key) === (choice || null) ? null : 'write'; }
    catch { pending = 'read'; }
  }
  function view() {
    const explicit = choice && { name: choice, format: choice };
    const selected = link || explicit || match(preferences(), supported) || { name: fallback, format: fallback };
    const missing = !complete(selected.name);
    const lang = missing ? fallback : selected.name;
    if (!complete(lang)) throw new Error('Fallback unavailable');
    return {
      choice, link: link?.name, requested: selected.name, missing, pending,
      lang, dir: supported[lang], text: catalogs[lang], format: missing ? fallback : selected.format,
    };
  }
  read();
  return {
    view,
    restore() {
      // A frozen document may predate choices made in another history entry.
      if (pending !== 'write') read();
      return view();
    },
    navigate(tag) { link = match([tag], supported); return view(); },
    choose(name) {
      if (name !== '' && (typeof name !== 'string' || !Object.hasOwn(supported, name)))
        throw new RangeError('Choose a supported language or Automatic');
      choice = name;
      link = null;
      save();
      return view();
    },
    retry() {
      if (pending === 'read') read();
      else if (pending === 'write') save();
      return view();
    },
  };
}
