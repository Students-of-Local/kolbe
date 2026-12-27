// SPDX-License-Identifier: AGPL-3.0-only
export const copy = {
  en: {
    languages: 'Language',
    kicker: 'Screen printing workshop',
    intro: 'Layer three inks to print your own mountain landscape. Take your print home.',
    poster: 'A golden sun between green peaks, reflected in a winding river.',
    dates: { one: 'Choose a date · {n} option', other: 'Choose a date · {n} options' },
    reserve: 'Reserve a seat',
    cost: 'Reserve for free. Workshop fee {price}.',
    held: 'Seat reserved',
    payment: 'Workshop fee {price}. No payment taken.',
    check: 'Check payment status',
    open: 'Checkout open · {price}. Finish in English or check the payment status.',
    pending: 'Payment of {price} is processing.',
    paid: 'Paid {price}.',
    failed: 'Payment failed. Amount due {price}.',
    expired: 'Checkout expired. Amount due {price}.',
    calendar: 'Add to calendar',
    cancel: 'Cancel reservation',
    checkout: 'Pay workshop fee',
    retry: 'Try again',
    picked: 'Selected',
    fallback: 'To check availability or manage a reservation, enable JavaScript and reload this page.',
    cookies: 'Enable cookies and check your reservation again.',
    full: 'That date is full. Choose another date.',
    unavailable: 'This date is unavailable. Choose a listed date.',
    loading: 'Checking your reservation…',
    saving: 'Saving…',
    failure: 'Could not confirm your reservation. Check again.',
    signin: 'Sign in to reserve',
    signout: 'Sign out',
    removed: 'Reservation canceled.',
  },
  es: {
    languages: 'Idioma',
    kicker: 'Taller de serigrafía',
    intro: 'Superpón tres tintas para crear un paisaje de montaña. Llévate tu estampa a casa.',
    poster: 'Un sol dorado entre picos verdes se refleja en un río sinuoso.',
    dates: {
      one: 'Elige una fecha · {n} opción',
      many: 'Elige una fecha · {n} opciones',
      other: 'Elige una fecha · {n} opciones',
    },
    reserve: 'Reservar una plaza',
    cost: 'Reserva gratis. Precio del taller {price}.',
    held: 'Plaza reservada',
    payment: 'Precio del taller {price}. No se ha hecho ningún cobro.',
    check: 'Consultar el pago',
    open: 'Sesión de pago abierta · {price}. Completa el pago en inglés o consulta su estado.',
    pending: 'Se está procesando el pago de {price}.',
    paid: 'Has pagado {price}.',
    failed: 'Error en el pago. Importe pendiente {price}.',
    expired: 'La sesión de pago caducó. Importe pendiente {price}.',
    calendar: 'Añadir al calendario',
    cancel: 'Cancelar reserva',
    checkout: 'Pagar el taller (en inglés)',
    retry: 'Volver a intentarlo',
    picked: 'Fecha elegida',
    fallback: 'Para consultar plazas o gestionar una reserva, activa JavaScript y vuelve a cargar esta página.',
    cookies: 'Activa las cookies y vuelve a consultar tu reserva.',
    full: 'Esa fecha está completa. Elige otra.',
    unavailable: 'La fecha no está disponible. Elige una de la lista.',
    loading: 'Consultando tu reserva…',
    saving: 'Guardando…',
    failure: 'No se pudo confirmar la reserva. Vuelve a consultarla.',
    signin: 'Iniciar sesión para reservar',
    signout: 'Cerrar sesión',
    removed: 'Reserva cancelada.',
  },
  ar: {
    languages: 'اللغة',
    kicker: 'ورشة الطباعة بالشاشة الحريرية',
    intro: 'اطبع منظراً جبلياً بثلاثة ألوان من الحبر وخذ طبعتك معك إلى المنزل.',
    poster: 'شمس ذهبية بين قمم خضراء تنعكس على نهر متعرج.',
    dates: {
      zero: 'لا توجد مواعيد ({n})',
      one: 'موعد واحد ({n})',
      two: 'اختر أحد الموعدين ({n})',
      few: 'اختر من بين {n} مواعيد',
      many: 'اختر من بين {n} موعداً',
      other: 'عدد المواعيد {n}',
    },
    reserve: 'احجز مقعداً',
    cost: 'الحجز مجاني. رسوم الورشة {price}',
    held: 'تم حجز مقعدك',
    payment: 'لم يتم خصم أي مبلغ. رسوم الورشة {price}',
    check: 'تحقق من حالة الدفع',
    open: 'صفحة الدفع مفتوحة. أكمل الدفع بالإنجليزية أو تحقق من حالته. المبلغ {price}',
    pending: 'تجري معالجة دفعة بقيمة {price}',
    paid: 'تم دفع {price}',
    failed: 'لم ينجح الدفع. المبلغ المستحق {price}',
    expired: 'انتهت جلسة الدفع. المبلغ المستحق {price}',
    calendar: 'أضف إلى التقويم',
    cancel: 'إلغاء الحجز',
    checkout: 'ادفع رسوم الورشة (بالإنجليزية)',
    retry: 'حاول مجدداً',
    picked: 'الموعد المختار',
    fallback: 'للتحقق من توفر المقاعد أو إدارة حجز، فعّل JavaScript وأعد تحميل الصفحة.',
    cookies: 'فعّل ملفات تعريف الارتباط وتحقق من حجزك مجددًا.',
    full: 'هذا الموعد مكتمل. اختر تاريخًا آخر.',
    unavailable: 'هذا الموعد غير متاح. اختر موعدًا من القائمة.',
    loading: 'جارٍ التحقق من الحجز…',
    saving: 'جارٍ الحفظ…',
    failure: 'تعذر تأكيد الحجز. تحقق مرة أخرى.',
    signin: 'سجّل الدخول للحجز',
    signout: 'تسجيل الخروج',
    removed: 'تم إلغاء الحجز.',
  },
};

export const localeFor = (path) => (Object.hasOwn(copy, path.split('/')[1]) ? path.split('/')[1] : 'en');
export function translate(lang, key, values = {}) {
  let phrase = copy[lang]?.[key] ?? copy.en[key];
  if (typeof phrase === 'object') {
    phrase = phrase[new Intl.PluralRules(lang).select(values.n)] ?? phrase.other;
  }
  return phrase.replace(/{(\w+)}/g, (_, k) =>
    k === 'n' ? new Intl.NumberFormat(lang).format(values.n) : values[k],
  );
}

export function money(lang, cents) {
  const formatted = new Intl.NumberFormat(lang, {
    style: 'currency',
    currency: 'USD',
    currencyDisplay: lang === 'ar' ? 'code' : 'symbol',
    minimumFractionDigits: cents % 100 ? 2 : 0,
  }).format(cents / 100);
  return lang === 'ar' ? '\u2066' + formatted + '\u2069' : formatted;
}

export function when(lang, day) {
  const at = new Date(day + 'T14:00:00Z');
  const fmt = (options) => new Intl.DateTimeFormat(lang, { timeZone: 'UTC', ...options }).format(at);
  return [
    fmt({ weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' }),
    fmt({ hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }) + ' UTC',
  ];
}

// No preference keeps the normal default. A bad or conflicting link requires a new choice.
export function preferredDay(search, offered) {
  const requested = new URLSearchParams(search).getAll('day');
  if (!requested.length) return null;
  return requested.length === 1 && offered.includes(requested[0]) ? requested[0] : '';
}

export function dayQuery(day) {
  return day === null ? '' : '?' + new URLSearchParams({ day });
}

export function selectDay(search, days) {
  const day = preferredDay(search, Array.from(days).filter(d => !d.disabled).map(d => d.value));
  if (day !== null)
    for (const option of days) option.checked = day !== '' && option.value === day && !option.disabled;
}

// Only an authoritative empty read for the same account can resolve a lost cancellation.
export function bookingView({ booking, paymentState = null }, owner, cancelFor, days) {
  const reserved = Array.from(days).find((day) => day.value === booking?.day);
  if (!owner || (booking === null ? paymentState !== null : !booking?.id || !reserved)) throw Error();
  if (![null, 'open', 'pending', 'paid', 'failed', 'expired'].includes(paymentState)) throw Error();
  return { reserved, paymentState, removed: booking === null && owner === cancelFor };
}

// Arrow keys on a radio, edits, shortcuts and activation belong to the browser.
export function direction(event, controls) {
  if (event.defaultPrevented || event.isComposing || event.altKey || event.ctrlKey ||
      event.metaKey || event.shiftKey || !['ArrowDown', 'ArrowUp'].includes(event.key)) return;
  const from = event.target;
  if (from.isContentEditable || !['body', 'h2', 'button', 'a'].includes(from.localName)) return;
  const step = event.key === 'ArrowDown' ? 1 : -1;
  const index = controls.indexOf(from);
  if (index >= 0) return controls[index + step];
  if (from.localName === 'body' || from.localName === 'h2')
    return step > 0 ? controls.find((node) => node.closest('main')) : controls[0];
}

if (typeof document !== 'undefined') {
  const $ = (selector) => document.querySelector(selector);
  const lang = localeFor(location.pathname);
  const price = money(lang, 8500);
  const t = (key) => translate(lang, key, { price });
  $('#languages [lang=' + lang + ']').setAttribute('aria-current', 'page');
  for (const node of document.querySelectorAll('[data-copy]')) node.textContent = t(node.dataset.copy);
  const days = document.querySelectorAll('[name=day]');
  const chosen = () => $('[name=day]:checked:not([disabled])');
  function updateLinks() {
    const query = dayQuery(chosen()?.value ?? '');
    for (const link of document.querySelectorAll('#languages a')) link.search = query;
  }
  selectDay(location.search, days);
  updateLinks();
  $('legend').textContent = translate(lang, 'dates', { n: days.length });
  for (const day of days) {
    const [date, time] = when(lang, day.value);
    const stamp = document.createElement('bdi');
    stamp.textContent = time;
    day.labels[0].replaceChildren(date, stamp);
  }
  $('#cost').textContent = t('cost');
  const form = $('form'),
    dates = $('#dates'),
    saved = $('#confirmation'),
    status = $('#status');
  // The styled label is the visible target for a one-pixel radio.
  function reveal(node) {
    if (!node || node === document.body || !node.getClientRects().length) return;
    const nearest = { block: 'nearest', inline: 'nearest' };
    if (status.textContent && node.closest('article')) status.scrollIntoView(nearest);
    (node.labels?.[0] ?? node).scrollIntoView(nearest);
  }
  function focus(node) {
    node.focus({ preventScroll: true });
    reveal(node);
  }
  // Keep the live message next to the visible choice, even in a short pane.
  function dateNotice(message) {
    const day = chosen() ?? $('[name=day]:enabled');
    if (!day) {
      status.textContent = t(message);
      return focus(status);
    }
    day.before(status);
    day.setAttribute('aria-describedby', status.id);
    status.textContent = t(message);
    focus(day);
  }
  function clearNotice() {
    if (status.parentElement !== dates) return;
    dates.querySelector('[aria-describedby]')?.removeAttribute('aria-describedby');
    status.textContent = '';
    saved.after(status);
  }
  dates.addEventListener('change', () => {
    clearNotice();
    updateLinks();
    $('#reserve').disabled = !chosen();
  });
  document.addEventListener('keydown', (event) => {
    if (!['ArrowDown', 'ArrowUp'].includes(event.key)) return;
    const option = chosen() ?? $('[name=day]:enabled');
    const controls = [...document.querySelectorAll('a[href], button:enabled, input:enabled')]
      .filter(node => node.getClientRects().length && (node.localName !== 'input' || node === option));
    const next = direction(event, controls);
    if (!next) return;
    event.preventDefault();
    focus(next);
  });
  const reflow = () => requestAnimationFrame(() => reveal(document.activeElement));
  // Tab and native radio arrows scroll the input before its visible label.
  dates.addEventListener('focusin', reflow);
  window.addEventListener('resize', reflow);
  for (const axis of ['horizontal', 'vertical'])
    matchMedia('(' + axis + '-viewport-segments: 2)').addEventListener?.('change', reflow);
  let account, cancelFor;
  // Serialize cookie establishment with changes from other tabs of this origin.
  function refresh(...args) {
    const work = () => reconcile(...args);
    return navigator.locks ? navigator.locks.request('inkfield-booking', work) : work();
  }
  async function reconcile(method = 'GET', payload) {
    const retrying = !$('#retry').hidden || !$('#check').hidden;
    clearNotice();
    $('#retry').hidden = $('#check').hidden = true;
    dates.disabled = $('#reserve').disabled = $('#cancel').disabled = true;
    $('#checkout').hidden = true;
    saved.hidden = true;
    status.textContent = t(payload ? 'saving' : 'loading');
    if (payload || retrying) focus(status);
    try {
      if ($('script[src="/account.js"]') && !(await window.inkfieldAccount)) throw Error();
      if (method === 'DELETE') cancelFor = account;
      const response = await fetch('/api/booking', {
        method,
        signal: AbortSignal.timeout(10000),
        cache: 'no-store',
        headers: {
          'Content-Type': 'application/json',
          ...(account ? { 'X-Inkfield-Account': account } : {}),
        },
        body: JSON.stringify(payload),
      });
      // Rebind with a GET using the latest choice. Never replay the rejected write.
      if (response.status === 412 && method !== 'GET')
        return location.replace(location.pathname + dayQuery(chosen()?.value ?? ''));
      // A refused write is final. A failed recovery read still leaves the write unknown.
      if (method === 'DELETE' && response.status >= 400 && response.status < 500) cancelFor = undefined;
      if (response.status === 403 && (await response.text()) === 'cookies') {
        status.textContent = t('cookies');
        $('#retry').hidden = false;
        focus($('#retry'));
        return;
      }
      if (response.status === 401) {
        form.hidden = saved.hidden = $('#signout').hidden = true;
        $('#signin').hidden = false;
        status.textContent = '';
        if (payload || retrying) focus($('#signin'));
        return;
      }
      if (response.status === 409 && method === 'POST' && (await response.text()) === 'full') {
        dates.disabled = $('#reserve').disabled = false;
        dateNotice('full');
        return;
      }
      if (!response.ok) throw Error();
      const result = await response.json();
      const { booking, checkout, signedIn } = result;
      const owner = response.headers.get('X-Inkfield-Account');
      const { reserved, paymentState, removed } = bookingView(result, owner, cancelFor, days);
      account = owner;
      cancelFor = undefined;
      $('#signout').hidden = signedIn !== true;
      form.hidden = !!booking;
      saved.hidden = !booking;
      if (booking) {
        reserved.checked = true;
        updateLinks();
        $('#checkout').href = '/checkout?id=' + encodeURIComponent(booking.id);
        const [date, time] = when(lang, booking.day);
        const stamp = document.createElement('bdi');
        stamp.textContent = time;
        $('#summary').replaceChildren(date + ' · ', stamp);
        $('#calendar').href = '/api/booking/' + encodeURIComponent(booking.id) + '/calendar.ics';
        $('#payment').textContent = t(paymentState ?? 'payment');
        $('#check').hidden = !['open', 'pending'].includes(paymentState);
        $('#cancel').hidden = !$('#check').hidden || paymentState === 'paid';
        $('#checkout').hidden = checkout !== true || ['pending', 'paid'].includes(paymentState);
        $('#cancel').onclick = () => refresh('DELETE', { id: booking.id });
      }
      dates.disabled = $('#cancel').disabled = false;
      $('#reserve').disabled = !chosen();
      if (!booking && !chosen()) return dateNotice('unavailable');
      if (removed) return dateNotice('removed');
      status.textContent = '';
      if (payload || retrying) focus(booking ? $('h2') : $('[name=day]:checked'));
    } catch {
      status.textContent = t('failure');
      $('#retry').hidden = false;
      focus($('#retry'));
    }
  }
  form.onsubmit = (event) => {
    event.preventDefault();
    const day = chosen();
    if (day && !form.hidden && !dates.disabled && !$('#reserve').disabled)
      refresh('POST', { day: day.value });
  };
  // A lost response can hide a completed mutation. Reconcile before offering another.
  $('#check').onclick = $('#retry').onclick = async () => {
    if ($('script[src="/account.js"]') && !(await window.inkfieldAccount)) return location.reload();
    refresh();
  };
  $('#fallback').hidden = true;
  refresh();
}
