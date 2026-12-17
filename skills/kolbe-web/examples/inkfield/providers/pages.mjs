// SPDX-License-Identifier: AGPL-3.0-only
export function policy(domain, checkout = false) {
  const auth = domain
    ? ' https://' + domain + ' https://challenges.cloudflare.com https://*.protect.clerk.com'
    : '';
  const pay = checkout ? ' https://*.stripe.com https://*.link.com https://*.stripe.network' : '';
  return (
    "default-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; " +
    "style-src 'self' 'unsafe-inline'; img-src 'self' data: https://img.clerk.com" +
    pay +
    "; script-src 'self'" +
    auth +
    pay +
    "; connect-src 'self'" +
    (domain ? ' https://' + domain + ' https://*.protect.clerk.com:*' : '') +
    pay +
    "; frame-src 'self'" +
    auth +
    pay +
    "; worker-src 'self' blob:"
  );
}

export function page(auth, booking, state, attempt = '') {
  const copy = {
    paid: 'Payment confirmed. Your place is booked.',
    pending: 'Payment processing. Check back here before trying again.',
    expired: 'Checkout canceled or expired. Your reservation is still held.',
    failed: 'Payment failed. Try another method.',
  };
  const disabled = ['paid', 'pending'].includes(state);
  return `<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>${booking ? 'Checkout' : 'Account'} | INKFIELD</title>
<style>*{box-sizing:border-box}body{margin:auto;width:min(92%,70rem);background:#f8f5ed;color:#102e2d;font:17px/1.5 Arial,sans-serif}
header{display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid;padding:18px 0}
a{color:inherit;display:inline-block;padding:12px 0}main>form button,main>div>button{padding:14px;font:inherit;background:#102e2d;color:white;width:100%;border:0;cursor:pointer;margin-top:12px}
main>form button[type=button]{color:#102e2d;background:none;border:1px solid}button:disabled{opacity:.6}h1{font:normal 3rem/1 Georgia,serif;letter-spacing:-.05em}
main{display:block;max-width:32rem;margin:auto}h1{font-size:clamp(2.2rem,8vw,3.4rem)}button:focus-visible{outline:3px solid #b44200;outline-offset:4px}</style>
${auth ? '<script defer src="/account.js"></script>' : ''}
<header><strong>INKFIELD</strong><a href="/">Back to the studio</a></header>
<main><h1>Sunprint Studio</h1>
${
  booking
    ? `<p>One place · ${new Date(booking.day).toLocaleDateString('en-US', { dateStyle: 'long', timeZone: 'UTC' })} · $85 USD</p>
<strong>Sandbox checkout. No real charges.</strong>
<p id="feedback" role="status">${copy[state] || 'Use test details only.'}</p>
${
  disabled
    ? ''
    : `<form data-id="${encodeURIComponent(booking.id)}" data-attempt="${encodeURIComponent(attempt)}">
<div id="contact"></div><div id="payment"></div><button>Continue to payment</button>
<button type="button" ${attempt ? '' : 'hidden'}>Cancel checkout</button></form>
<script async src="https://js.stripe.com/endive/stripe.js"></script><script defer src="/checkout.js"></script>`
}`
    : '<p id="feedback" role="status">Loading account...</p><div id="account"></div>'
}
<a href="">Refresh</a></main></html>`;
}

// Sent as standalone scripts. Keep browser dependencies inside each function.
export async function account(domain, key) {
  const target = document.querySelector('#account');
  const message = document.querySelector('#feedback');
  let timer;
  async function load() {
    for (const path of ['ui@1.47.5/dist/ui.browser.js', 'clerk-js@6.50.4/dist/clerk.browser.js']) {
      await new Promise((resolve, reject) => {
        const script = document.createElement('script');
        script.src = 'https://' + domain + '/npm/@clerk/' + path;
        script.crossOrigin = 'anonymous';
        if (path.startsWith('clerk-js')) script.dataset.clerkPublishableKey = key;
        script.onload = resolve;
        script.onerror = reject;
        document.head.append(script);
      });
    }
    await Clerk.load({ ui: { ClerkUI: window.__internal_ClerkUICtor } });
  }
  try {
    await Promise.race([
      load(),
      new Promise((_, reject) => {
        timer = setTimeout(() => reject(Error('Account load timed out')), 15000);
      }),
    ]);
    if (!target) {
      const current = Clerk.session?.id;
      Clerk.addListener(({ session }) => {
        if (session?.id !== current) {
          document.querySelector('main')?.remove();
          location.reload();
        }
      });
      return true;
    }
    message.textContent = '';
    if (location.pathname === '/sign-out') {
      const button = document.createElement('button');
      button.textContent = 'Sign out';
      button.onclick = () =>
        Clerk.signOut({ redirectUrl: '/' }).catch(() => {
          message.textContent = 'Sign-out failed. Try again.';
        });
      target.append(button);
    } else if (Clerk.isSignedIn) location.replace('/');
    else if (location.pathname === '/sign-up')
      Clerk.mountSignUp(target, { signInUrl: '/sign-in', forceRedirectUrl: '/' });
    else Clerk.mountSignIn(target, { signUpUrl: '/sign-up', forceRedirectUrl: '/' });
    return true;
  } catch {
    if (target) message.textContent = 'Account unavailable. Refresh to retry.';
    return false;
  } finally {
    clearTimeout(timer);
  }
}

export function payment(key) {
  const form = document.querySelector('form');
  const [pay, cancel] = form.querySelectorAll('button');
  const message = document.querySelector('#feedback');
  let attempt = form.dataset.attempt;
  const post = async (action) => {
    const r = await fetch('/checkout/' + action + '?id=' + form.dataset.id, {
      method: 'POST',
      headers: action !== 'session' ? { 'X-Inkfield-Attempt': attempt } : {},
      signal: AbortSignal.timeout(25000),
    });
    if (!r.ok) throw Error();
    return r.json();
  };
  let actions;
  async function submit(event) {
    event.preventDefault();
    pay.disabled = cancel.disabled = true;
    try {
      if (event.currentTarget === cancel) {
        await post('cancel');
        return location.reload();
      }
      if (!actions) {
        message.textContent = 'Preparing secure payment...';
        const session = await post('session');
        attempt = session.attempt;
        cancel.hidden = false;
        const checkout = Stripe(key).initCheckoutElementsSdk({
          clientSecret: session.clientSecret,
          elementsOptions: {
            appearance: {
              variables: {
                colorPrimary: '#102e2d',
                colorText: '#102e2d',
                borderRadius: '2px',
                fontFamily: 'Arial, sans-serif',
              },
            },
          },
        });
        const result = await checkout.loadActions();
        if (result.type !== 'success') throw Error();
        checkout.createContactDetailsElement().mount('#contact');
        checkout.createPaymentElement().mount('#payment');
        actions = result.actions;
        pay.textContent = 'Pay $85 USD';
        message.textContent = 'Enter your test email and payment details.';
      } else {
        const verified = await post('verify');
        if (verified.attempt !== attempt || form.isConnected === false) throw Error();
        const result = await actions.confirm();
        if (result.type !== 'error') return location.reload();
        message.textContent = result.error.message || 'Payment declined. Try another method.';
      }
    } catch {
      message.textContent = 'Could not finish checkout. Refresh to check payment status.';
    }
    pay.disabled = cancel.disabled = false;
  }
  form.onsubmit = cancel.onclick = submit;
}
