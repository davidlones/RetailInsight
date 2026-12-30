'use strict';
(async function () {
  let token = location.hash.slice(1);
  const looksLikeTicket = (value) => /^[A-Za-z0-9_-]{43}$/.test(value);
  if (token === 'main') token = '';
  history.replaceState(null, '', location.pathname);
  // Browsers can navigate only the fragment when a link opens in an existing tab.
  // Boot from a clean document. Ignore normal anchors such as Skip to content.
  window.addEventListener('hashchange', () => {
    if (looksLikeTicket(location.hash.slice(1))) location.reload();
  });
  let auth = {};
  let expiry;
  let ended = false;
  const clearStored = () => {
    try {
      sessionStorage.removeItem('ri-access');
    } catch {}
  };
  function stored() {
    try {
      return JSON.parse(sessionStorage.getItem('ri-access') || '{}') || {};
    } catch {
      return {};
    }
  }
  let manifestURL;
  async function installManifest() {
    // Some browsers omit cookies for a manifest link even with use-credentials.
    // Read the protected asset using this authenticated tab instead.
    const response = await fetch('manifest.webmanifest', {
      credentials: 'same-origin',
      cache: 'no-store',
    });
    if (!response.ok) return;
    const data = await response.json();
    data.start_url = data.scope = new URL('./', location.href).href;
    data.icons.forEach((icon) => {
      icon.src = new URL(icon.src, location.href).href;
    });
    if (ended) return;
    manifestURL = URL.createObjectURL(
      new Blob([JSON.stringify(data)], { type: 'application/manifest+json' }),
    );
    const tag = document.createElement('link');
    tag.rel = 'manifest';
    tag.href = manifestURL;
    document.head.append(tag);
  }
  function end(reason = 'closed') {
    if (ended) return;
    ended = true;
    clearTimeout(expiry);
    document.querySelector('link[rel=manifest]')?.remove();
    if (manifestURL) URL.revokeObjectURL(manifestURL);
    window.dispatchEvent(new Event('ri-close'));
    if (window.vault) window.vault.lock();
    if (reason !== 'interrupted') clearStored();
    auth = {};
    document.title = 'Private session';
    document.body.replaceChildren();
    document.body.style.background = '#f7f6f0';
    const card = document.createElement('main');
    card.id = 'recovery';
    Object.assign(card.style, {
      margin: '8vh auto',
      maxWidth: '26rem',
      padding: '1.25rem',
      background: '#fffefa',
      border: '1px solid #d6dfd8',
      borderRadius: '18px',
      color: '#192f2d',
      font: '100%/1.5 system-ui,sans-serif',
    });
    document.body.append(card);
    function add(tag, text) {
      const x = document.createElement(tag);
      x.textContent = text;
      card.append(x);
      return x;
    }
    const temporary = reason === 'interrupted';
    const title = add('h1', temporary ? 'Connection interrupted' : 'Private session closed');
    title.style.fontSize = '1.5rem';
    const explanation = {
      interrupted: 'The app couldn’t finish opening. Check your connection and try again.',
      invalid:
        'This invitation was not accepted. Check that you copied the entire link, or ask the owner to check its expiration.',
      expired:
        'The session expired or access changed. Reopen your full invitation. If this keeps happening, allow cookies for this site and check with the owner.',
      closed:
        'Open the full invitation again, or paste it here. The short address in the browser omits the private part of the link.',
    };
    add('p', explanation[reason]);
    function button(id, text, run) {
      const b = add('button', text);
      Object.assign(b.style, {
        background: '#15584e',
        color: 'white',
        padding: '.75rem 1rem',
        borderRadius: '12px',
        border: 'none',
        font: 'inherit',
        cursor: 'pointer',
        minHeight: '48px',
      });
      b.type = 'button';
      b.id = id;
      b.onclick = run;
    }
    function openTicket(value) {
      history.replaceState(null, '', location.pathname + '#' + value);
      location.reload();
    }
    if (temporary)
      button('retry', 'Try again', () =>
        looksLikeTicket(token) ? openTicket(token) : location.reload(),
      );
    const label = add('label', 'Full invitation link');
    label.htmlFor = 'invitation';
    Object.assign(label.style, { display: 'block', marginTop: '1rem', fontWeight: '600' });
    const input = add('input', '');
    input.id = 'invitation';
    input.type = 'password';
    input.autocomplete = 'off';
    input.autocapitalize = 'off';
    input.spellcheck = false;
    Object.assign(input.style, {
      display: 'block',
      boxSizing: 'border-box',
      width: '100%',
      font: 'inherit',
      padding: '.65rem',
      margin: '.35rem 0 .8rem',
      border: '1px solid #536762',
      borderRadius: '10px',
      color: '#192f2d',
      background: '#fff',
    });
    const error = add('div', '');
    error.setAttribute('role', 'alert');
    function submit() {
      const value = input.value.trim();
      const prefix = location.origin + location.pathname + '#';
      input.value = '';
      if (!value.startsWith(prefix) || !looksLikeTicket(value.slice(prefix.length))) {
        error.textContent =
          'Use the complete invitation for this page, including the part after #.';
        input.focus();
        return;
      }
      openTicket(value.slice(prefix.length));
    }
    input.onkeydown = (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        submit();
      }
    };
    button('reopen', 'Open invitation', submit);
    add(
      'p',
      'Keep this link private. Anyone with it can use its access until it expires or is revoked.',
    );
  }
  async function post(path, data = {}) {
    const r = await fetch(path, {
      method: 'POST',
      cache: 'no-store',
      headers: {
        'Content-Type': 'application/json',
        'X-RI-Session': auth.sid || '',
        'X-RI-CSRF': auth.csrf || '',
      },
      body: JSON.stringify(data),
    });
    if (r.status === 403) {
      token = '';
      end(path === 'session' ? 'invalid' : 'expired');
      throw Error('Session ended.');
    }
    const d = await r.json();
    if (!r.ok) throw Error(d.error || 'Request unavailable');
    return d;
  }
  try {
    if (token && !looksLikeTicket(token)) return end('invalid');
    auth = token ? await post('session', { token }) : stored();
    token = '';
    if (!auth.sid) return end();
    try {
      sessionStorage.setItem('ri-access', JSON.stringify(auth));
    } catch {}
    expiry = setTimeout(() => end('expired'), Math.max(0, auth.expires * 1000 - Date.now()));
    window.call = (name, data) => post('call/' + name, data);
    window.signOut = async () => {
      try {
        await post('logout');
      } finally {
        end();
      }
    };
    const { markup } = await post('shell');
    document.title = 'Retail Insight';
    for (const [rel, href] of [
      ['stylesheet', 'theme.css'],
      ['icon', 'mark.svg'],
    ]) {
      const tag = document.createElement('link');
      tag.rel = rel;
      tag.href = href;
      document.head.append(tag);
    }
    installManifest().catch(() => {}); // Installation is optional.
    document.body.innerHTML = markup;
    for (const src of ['journal.js', 'search.js', 'app.js']) {
      await new Promise((resolve, reject) => {
        const tag = document.createElement('script');
        tag.src = src;
        tag.onload = resolve;
        tag.onerror = reject;
        document.body.append(tag);
      });
    }
    addEventListener('pageshow', (e) => {
      if (e.persisted) location.reload();
    });
  } catch (e) {
    end('interrupted');
  }
})();
