'use strict';
const $ = (id) => document.getElementById(id),
  esc = (x) =>
    String(x ?? '').replace(
      /[&<>"']/g,
      (k) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[k],
    );
const box = (x) => `<section class="box">${x}</section>`,
  note = (x) => `<p class="note">${esc(x)}</p>`,
  alertBox = (x) => `<p class="alert">${esc(x)}</p>`,
  small = (x) => `<p class="sub">${esc(x)}</p>`,
  tag = (x) => `<span class="tag">${esc(x)}</span>`,
  pretty = (o) => `<pre>${esc(JSON.stringify(o, null, 2))}</pre>`;
const detail = (title, x, open = false) =>
  `<details ${open ? 'open' : ''}><summary>${esc(title)}</summary>${x}</details>`;
const btn = (id, title, cls = '') =>
  `<button type="button" class="${cls}" id="${id}">${esc(title)}</button>`;
const field = (id, label, v = '', type = 'text', extra = '') =>
  `<label>${esc(label)}${type == 'area' ? `<textarea id="${id}" ${extra}>${esc(v)}</textarea>` : type == 'check' ? `<input type="checkbox" id="${id}" ${v ? 'checked' : ''}>` : `<input id="${id}" type="${type}" value="${esc(v)}" ${extra}>`}</label>`;
const select = (id, label, values, current = '') =>
  `<label>${esc(label)}<select id="${id}">${values.map((x) => `<option value="${esc(x)}" ${x === current ? 'selected' : ''}>${esc(x || 'All')}</option>`).join('')}</select></label>`;
const val = (id) => $(id).value.trim(),
  link = (u, t) =>
    /^https:\/\//i.test(u)
      ? `<a href="${esc(u)}" target="_blank" rel="noreferrer noopener">${esc(t)} ↗</a>`
      : esc(t);
const paths = [
  'M5 18l-2 3 1-6a9 9 0 1 1 4 4z M8 10h8m-8 4h5',
  'M12 21 3 12a5.5 5.5 0 0 1 8-8l1 1 1-1a5.5 5.5 0 0 1 8 8Z M6 12h4l2-4 2 7 2-3h2',
  'M4 3h12l4 4v14H4z M8 9h5m-5 4h8m-8 4h7',
  'M3 7l9-4 9 4v11l-9 4-9-4z M3 7l9 4 9-4m-9 4v11M8 5l9 4',
  'M5 3h14v18H5z M9 10a3 3 0 1 0 6 0 3 3 0 1 0-6 0 M8 17q4-5 8 0 M3 7h3m-3 5h3',
  'M5 4h14v17H5z M9 4v17 M12 9h4m-4 4h4 M3 8h3m-3 8h3',
  'M3 4h4v16H3z M10 4v16m3-15 4-1 4 15-4 1z',
  'M10 3a7 7 0 1 0 0 14 7 7 0 0 0 0-14 M15 15l6 6 M7 10h6m-3-3v6',
  'M3 6h6m4 0h8M3 12h10m4 0h4M3 18h3m4 0h11M9 4v4m8 2v4M6 16v4',
  'M12 2v3m0 14v3M2 12h3m14 0h3M5 5l2 2m10 10 2 2M5 19l2-2M17 7l2-2 M12 5a7 7 0 1 0 0 14 7 7 0 0 0 0-14 M12 10a2 2 0 1 0 0 4 2 2 0 1 0 0-4',
  'M4 11h16v10H4z M7 11V8a5 5 0 0 1 10 0v3 M12 15v2',
];
const icon = (n) =>
  `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[n]}"/></svg>`;
const titles = [
  'Ask Retail Insight',
  'Workplace Assistance',
  'Policies and Regulations',
  'Inventory and Products',
  'Contacts',
  'Personal Journal',
  'Knowledge Library',
  'Research Workspace',
  'Source Manager',
  'Settings',
];
const examples = [
  'My dad is in hospital. How do I take tomorrow off to help him?',
  'Will using PPTO remove my attendance point?',
  'My manager wants me to use a baler with a broken safety sensor.',
  'Where is the little thing that keeps a fitted sheet from coming off the mattress?',
];
let user,
  level,
  page = 0,
  turn = 0,
  notice,
  cam,
  profile = JSON.parse(localStorage.getItem('ri-preferences') || '{}');
const theme = () => {
  document.documentElement.dataset.theme =
    profile.theme === 'System' || !profile.theme
      ? matchMedia('(prefers-color-scheme:dark)').matches
        ? 'dark'
        : 'light'
      : profile.theme.toLowerCase();
  document.documentElement.classList.toggle('large', !!profile.large);
};
function toast(s) {
  clearTimeout(notice);
  $('signal').textContent = s;
  $('signal').hidden = false;
  notice = setTimeout(() => {
    if ($('signal')) $('signal').hidden = true;
  }, 6000);
}
async function run(fn, target) {
  if (target) target.disabled = true;
  try {
    await fn();
  } catch (e) {
    if ($('signal')) toast(e.message || 'This action is unavailable.');
  } finally {
    if (target) target.disabled = false;
  }
}
function on(id, fn, event = 'click') {
  if ($(id))
    $(id)['on' + event] = (e) => {
      e.preventDefault();
      run(() => fn(e), event === 'click' ? e.currentTarget : null);
    };
}
function each(sel, fn) {
  document.querySelectorAll(sel).forEach((b, j) => (b.onclick = () => run(() => fn(b, j), b)));
}
function download(name, data, type = 'application/json') {
  const a = document.createElement('a');
  a.download = name;
  a.href = URL.createObjectURL(
    new Blob([typeof data === 'string' ? data : JSON.stringify(data, null, 2)], { type }),
  );
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
const heading = (title, subtitle = '') =>
  `<div class="headline"><div class="cover"></div><h1>${esc(title)}</h1>${subtitle ? small(subtitle) : ''}</div>`;
function nav() {
  const b = (i, label) =>
    `<button data-page="${i}" ${page === i ? 'class="active" aria-current="page"' : ''}>${icon(i)}${esc(label)}</button>`;
  $('tools').innerHTML = titles.map((x, i) => b(i, x)).join('');
  $('bottom').innerHTML = [0, 1, 3, 5, 9]
    .map((x, i) => b(x, ['Ask', 'Workplace', 'Products', 'Journal', 'More'][i]))
    .join('');
  each('[data-page]', (el) =>
    el.parentElement.id === 'bottom' && el.textContent === 'More' ? toggle() : go(+el.dataset.page),
  );
  $('profile').textContent = profile.employer + ' · ' + profile.state;
  $('identity').textContent = user.role + ' · v' + user.version;
}
function toggle() {
  let x = $('drawer').classList.toggle('open');
  $('menu').setAttribute('aria-expanded', x);
  if (x) {
    scrollTo(0, 0);
    $('tools').firstChild.focus();
  } else $('menu').focus();
}
function stopCamera() {
  cam?.getTracks().forEach((t) => t.stop());
  cam = null;
}
function go(n, arg = '') {
  turn++;
  stopCamera();
  vault.lock();
  page = n;
  nav();
  $('drawer').classList.remove('open');
  $('menu').setAttribute('aria-expanded', 'false');
  $('main').innerHTML = '';
  scrollTo(0, 0);
  $('main').focus({ preventScroll: true });
  return [
    askPage,
    workplace,
    library,
    products,
    contacts,
    journalPage,
    library,
    research,
    sources,
    settings,
    owner,
  ][n](arg);
}
const scope = (question, more = {}) => ({
  question,
  employer: profile.employer,
  jurisdiction: profile.state,
  large_text: !!profile.large,
  ...more,
});
const bar = (placeholder, value = '', title = 'Search') =>
  `<form class="bar" id="find"><input aria-label="${esc(placeholder)}" id="query" type="search" placeholder="${esc(placeholder)}" value="${esc(value)}" maxlength="300"><button class="main">${title}</button></form>`;
function cite(h) {
  return `<article class="cite"><div class="cap">${esc(h.authority)} · ${esc(h.id)}${h.historical ? ' · HISTORICAL' : ''}${h.preview ? ' · PREVIEW' : ''}</div><h3>${link(h.url, h.title)}</h3><p>${esc(h.text)}</p>${small([h.publisher, h.version].join(' · '))}</article>`;
}
function inspect(d) {
  return detail(
    'Inspect evidence',
    small(
      `${d.ms} ms · ${d.semantic ? 'Local semantic + keywords' : 'Keyword fallback'} · ${d.tokens} of ${d.budget} estimated tokens (3 bytes each)`,
    ) +
      '<h3>Direct references</h3>' +
      d.direct.map((x) => small(x.id + ' · ' + x.tokens + ' tokens · ' + x.text)).join('') +
      '<h3>Ranked passages</h3>' +
      d.hits
        .map(
          (h) =>
            cite(h) +
            small(
              'Score ' +
                h.score +
                ' · Similarity ' +
                h.semantic +
                ' · passage ' +
                (h.seq + 1) +
                (h.omitted ? ' · omitted for budget' : ''),
            ),
        )
        .join('') +
      detail('Excluded sources', pretty(d.excluded)) +
      detail(
        'Assembled evidence',
        `<pre>${esc(JSON.stringify(JSON.parse(d.evidence), null, 2))}</pre>`,
      ),
  );
}
function directory(items, phone = false) {
  return items
    .map((x) =>
      box(
        `<div class="flex"><h3>${esc(x.name)}</h3><span class="num">${phone ? `<a href="tel:${esc(x.value)}">${esc(x.value)}</a>` : esc(x.value)}</span></div>${link(x.url, 'Reference ' + x.source)}`,
      ),
    )
    .join('');
}
// Conversations live in this document only. Draft edits never enter the request body.
let thread = null;
function clearThread() {
  thread = null;
}
window.addEventListener('ri-close', clearThread);
window.addEventListener('pageshow', (event) => {
  if (event.persisted && thread) {
    clearThread();
    if (page === 0 && $('main')) go(0);
  }
});
function localDay() {
  const d = new Date();
  return [
    d.getFullYear(),
    String(d.getMonth() + 1).padStart(2, '0'),
    String(d.getDate()).padStart(2, '0'),
  ].join('-');
}
function actions(rows) {
  if (!rows.length) return '';
  return (
    '<ol class="steps">' +
    rows
      .map(
        (row) =>
          '<li><h3>' +
          esc(row.title) +
          '</h3><p>' +
          esc(row.text) +
          '</p>' +
          (row.phone
            ? '<a class="dial" href="tel:+' +
              esc(row.phone.replace(/\D/g, '')) +
              '">Walmart attendance<br>' +
              esc(row.phone) +
              '</a>'
            : '') +
          '<div class="resources">' +
          row.links.map((x) => link(x.url, x.label)).join('') +
          '</div></li>',
      )
      .join('') +
    '</ol>'
  );
}
function composer(input = '', reply = false) {
  return (
    '<form class="box compose" id="ask" autocomplete="off">' +
    (reply ? '<h2>Tell me more</h2><p id="clarify">' + esc(thread.answer.clarify) + '</p>' : '') +
    '<textarea aria-label="' +
    (reply ? 'Your reply' : 'Your question') +
    '" maxlength="1500" id="question" required placeholder="' +
    (reply ? 'Add details or ask a follow-up…' : 'Tell me in your own words…') +
    '" rows="3">' +
    esc(input) +
    '</textarea>' +
    '<div class="flex"><span class="sub">' +
    (reply
      ? 'Replies include earlier messages in this tab.'
      : 'Private session<br>Omit names and IDs.') +
    '</span>' +
    '<button class="main" id="submit">' +
    (reply ? 'Reply' : 'Ask Insight') +
    ' &nbsp; ↑</button></div><div role="status" id="progress"></div></form>'
  );
}
function askPage(arg = '') {
  if (arg) clearThread();
  if (thread) {
    renderThread();
    return;
  }
  $('main').innerHTML =
    '<div class="hero"><div class="cover"></div><div class="cap">Ask Retail Insight</div><h1>What happened, or what do you need help with?</h1></div>' +
    composer(arg) +
    '<div id="answer" aria-live="polite"></div><div id="ideas"><div class="cap spaced">Try a question</div><div class="examples">' +
    examples
      .map((x, i) => '<button data-ex="' + i + '">' + icon([1, 2, 8, 3][i]) + esc(x) + '</button>')
      .join('') +
    '</div>' +
    small('Guidance and editable drafts. No employer access or automatic submissions.') +
    small(
      'Independent of Walmart and other employers. Questions go to this server. Avoid personal identifiers.',
    ) +
    '</div>';
  each('[data-ex]', (_, i) => {
    $('question').value = examples[i];
    $('ask').requestSubmit();
  });
  bindComposer();
  if (arg) $('ask').requestSubmit();
}
function bindComposer() {
  on('ask', answer, 'submit');
  $('question').onkeydown = (e) => {
    if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) $('ask').requestSubmit();
  };
  $('question').oninput = (e) => {
    if (thread) thread.input = e.target.value;
  };
}
function renderThread() {
  const a = thread.answer;
  const chosen = a.inference?.source && a.hits.find((h) => h.id === a.inference.source);
  const extra = chosen
    ? detail(
        'More from ' + chosen.publisher,
        esc(a.inference.answer) + small(a.inference.question) + link(chosen.url, chosen.title),
      )
    : a.inference
      ? note('Model ' + a.inference.status)
      : '';
  const edited = thread.edited !== undefined;
  const history = thread.turns
    .map(
      (t, i) =>
        '<p class="message"><strong>' +
        (i ? 'Reply ' + i : 'Your question') +
        '</strong><br>' +
        esc(t.text) +
        '</p>',
    )
    .join('');
  const maxed = thread.turns.length >= 13;
  $('main').innerHTML =
    '<div class="flex"><h1 class="topic" id="responseTitle" tabindex="-1">' +
    esc(a.topics[0]) +
    '</h1>' +
    btn('newQuestion', 'New question', 'bare') +
    '</div>' +
    '<div id="answer">' +
    detail(
      'Your messages (' + thread.turns.length + ')',
      history + small('New question clears this conversation. Reloading the page clears it too.'),
    ) +
    box(
      (a.topics.length > 1
        ? '<div class="cap">' + esc(a.topics.slice(1).join(' · ')) + '</div>'
        : '') +
        '<h2>What you can do now</h2><p>' +
        esc(a.step) +
        '</p>' +
        actions(a.actions) +
        small(a.limits) +
        extra,
    ) +
    box(
      '<div class="flex"><h2>Request for assistance</h2>' +
        tag('Draft') +
        '</div>' +
        field(
          'draft',
          'Edit before using',
          edited ? thread.edited : a.draft,
          'area',
          'rows="7" autocomplete="off"',
        ) +
        (edited && thread.different
          ? '<div id="suggestion">' +
            note(
              'Your edits are saved in this tab. Review the new suggestion before replacing them.',
            ) +
            detail(
              'Compare updated draft',
              '<p>' + esc(a.draft) + '</p>' + btn('replaceDraft', 'Use updated draft'),
            ) +
            '</div>'
          : '') +
        '<div class="row">' +
        btn('copyDraft', 'Copy draft', 'main') +
        btn('saveDraft', 'Save text') +
        '</div>' +
        small('Only you can send this. Copying places text on your clipboard.'),
    ) +
    (maxed
      ? note('Conversation limit reached. Save your draft before starting a new question.')
      : composer(thread.input, true)) +
    '<h2 class="spaced">What the sources say</h2>' +
    (!a.semantic
      ? alertBox('Semantic search unavailable. Showing keyword and topic matches.')
      : '') +
    (a.hits.map(cite).join('') ||
      small('No reviewed match. Check your scope or ask a more specific question.')) +
    btn('searchTopic', 'Explore this topic across sources', 'main') +
    inspect(a) +
    '</div>';
  on('searchTopic', () =>
    go(7, {
      topic: thread.turns
        .map((t) => t.text)
        .join(' ')
        .slice(0, 400),
    }),
  );
  if (!maxed) bindComposer();
  $('draft').oninput = (e) => {
    thread.edited = e.target.value === a.draft ? undefined : e.target.value;
  };
  on('replaceDraft', () => {
    $('draft').value = a.draft;
    thread.edited = undefined;
    thread.different = false;
    $('suggestion').remove();
    $('draft').focus();
  });
  on('copyDraft', async () => {
    await navigator.clipboard.writeText(val('draft'));
    toast('Draft copied');
  });
  on('saveDraft', () => download('request.txt', val('draft'), 'text/plain'));
  on('newQuestion', () => {
    clearThread();
    go(0);
    $('question').focus();
  });
}
async function answer() {
  const q = val('question'),
    form = $('ask'),
    out = $('answer'),
    progress = $('progress'),
    submit = $('submit'),
    input = $('question');
  if (!q || submit.disabled) return;
  const old = thread,
    day = localDay();
  progress.innerHTML = note('Looking up references…');
  submit.disabled = true;
  input.readOnly = true;
  try {
    if (!old) {
      const query = { query: q.slice(0, 300), employer: profile.employer };
      const plu = /code|plu|^\d|banana/i.test(q) ? await call('lookup_plu', query) : null;
      if (!form.isConnected) return;
      if (plu?.items.length) {
        out.innerHTML =
          directory(plu.items) + small('Starter references. Check variety and store codes.');
        $('ideas').hidden = true;
        return;
      }
      if (
        /phone|number|hotline|contact|call who|whom.*call/i.test(q) &&
        !/hospital|caregiv|need .*off|miss my shift/i.test(q)
      ) {
        const a = await call('lookup_contact', query);
        if (!form.isConnected) return;
        if (a.items.length) {
          out.innerHTML = directory(a.items, true);
          $('ideas').hidden = true;
          return;
        }
      }
      if (
        /where (is|are|can i)|mattress|adapter|television|aisle|product|sku|barcode|^ri-|^\d{4,}|bag of|similar to/i.test(
          q,
        )
      ) {
        const a = await call('search_inventory', query);
        if (!form.isConnected) return;
        if (a.items?.length) {
          out.innerHTML = productCards(a) + btn('moreProducts', 'Browse inventory');
          $('ideas').hidden = true;
          bindProducts();
          on('moreProducts', () => go(3, q));
          return;
        }
      }
    }
    const prior = old?.turns || [];
    const a = await call('ask', scope(q, { model: !!profile.model, prior, local_date: day }));
    if (!form.isConnected || old !== thread) return;
    thread = {
      answer: a,
      turns: [...prior, { text: q, day }],
      input: '',
      edited: old?.edited,
      different: old?.edited !== undefined && old.edited !== a.draft,
    };
    renderThread();
    scrollTo(0, 0);
    $('responseTitle').focus({ preventScroll: true });
  } catch (e) {
    if (form.isConnected) progress.innerHTML = alertBox(e.message || 'Unable to reply. Try again.');
  } finally {
    if (form.isConnected) {
      submit.disabled = false;
      input.readOnly = false;
      if (!progress.querySelector('.alert')) progress.replaceChildren();
    }
  }
}
const promptList = [
  'Freight is blocking the emergency exit again.',
  examples[2],
  'I reported a safety issue last week and now my schedule has changed.',
  examples[0],
  'I need someone to explain this process in writing because of a medical condition.',
  'Can my coworkers and I discuss our wages?',
  examples[1],
  'I need intermittent leave for my own treatment.',
  'I was asked to work after I clocked out.',
  'I worked 45 hours and saw no overtime.',
  'My paycheck is short.',
  'I am experiencing harassment at work.',
  'I found a chemical spill.',
  'I lost my job and need unemployment benefits.',
  'I was suspended and want to appeal.',
  'My schedule was changed.',
  'How do I request PTO?',
  'How do I report an absence?',
  'Nobody will help me raise an ethics concern.',
  'How do I organize employment records?',
];
function workplace() {
  $('main').innerHTML =
    heading(titles[1], 'Choose what is closest. Edit the example to fit your situation.') +
    alertBox('Immediate danger in the US? Move to safety and call 911.') +
    `<div class="examples">${user.topics.map((x, i) => `<button data-path>${icon(1)}${esc(x)}</button>`).join('')}</div>`;
  each('[data-path]', (_, j) => go(0, promptList[j]));
}
async function contacts() {
  $('main').innerHTML =
    heading(titles[4], 'US directory · tap a number to open the dialer.') +
    bar('Find a contact') +
    '<div id="results"></div>';
  const find = async () => {
    const out = $('results');
    out.innerHTML =
      directory(
        (await call('lookup_contact', { query: val('query'), employer: profile.employer })).items,
        true,
      ) || small('No match.');
  };
  on('find', find, 'submit');
  await find();
}
async function library() {
  $('main').innerHTML =
    heading(
      titles[page],
      'Search reviewed references by phrase or ID. A historical date requires documented effective dates.',
    ) +
    bar('Try “wage claims” or “S04”') +
    '<div class="fields">' +
    select('authority', 'Authority', [
      '',
      'legislation',
      'regulation',
      'agency',
      'employer',
      'reference',
      'contribution',
      'community',
    ]) +
    field('asof', 'As of', '', 'date') +
    '</div><div id="results" aria-live="polite"></div>';
  const find = async () => {
    const out = $('results');
    if (!val('query')) return;
    const a = await call(
      'search_knowledge',
      scope(val('query'), { authority: val('authority'), as_of: val('asof') || null }),
    );
    out.innerHTML = (a.hits.map(cite).join('') || note('No matches in this scope.')) + inspect(a);
  };
  on('find', find, 'submit');
  const out = $('results'),
    list = (await call('contexts')).items;
  if (!out.innerHTML)
    out.innerHTML = list
      .filter(
        (x) =>
          x.enabled &&
          !x.deleted &&
          [profile.employer, '*'].includes(x.employer) &&
          ['US', profile.state].includes(x.jurisdiction) &&
          (page !== 2 || ['legislation', 'regulation', 'employer', 'agency'].includes(x.authority)),
      )
      .map((x) =>
        detail(
          x.id + ' · ' + x.title,
          tag(x.authority) +
            small(x.historical ? 'Historical only' : x.version) +
            `<p>${esc(x.summary)}</p>${link(x.url, x.publisher)}`,
        ),
      )
      .join('');
}
function productCards(a) {
  if (!a.items?.length) return note(a.error || 'No simulated match. Try an item name, SKU or UPC.');
  return (
    small('SIMULATED · ' + a.employer + ' • sample locations, stock and prices') +
    a.items
      .map((x) =>
        box(
          `<div class="flex">${tag(x.department)}${tag(x.availability)}</div><h2>${esc(x.name)} · $${Number(x.price).toFixed(2)}</h2><div class="num">Aisle ${esc(x.aisle)} <small>Section ${esc(x.section)}</small></div><p>${esc(x.description)}</p>${small(x.sku + ' · UPC ' + x.upc)}${detail('Aliases and attributes', small(x.aliases) + pretty(x.attributes))}<button data-similar="${esc(x.sku)}">Similar products</button>`,
        ),
      )
      .join('')
  );
}
function bindProducts() {
  each('[data-similar]', async (b) => {
    const out = $('results') || $('answer');
    out.innerHTML = productCards(
      await call('search_inventory', { employer: profile.employer, similar: b.dataset.similar }),
    );
    bindProducts();
    out.scrollIntoView();
  });
}
async function products(query = '') {
  $('main').innerHTML =
    heading(titles[3], 'Describe the item or enter a barcode. Store data is simulated.') +
    bar('Search a product, PLU or UPC', query) +
    select('mode', 'Search in', ['Inventory', 'Produce codes', 'USDA products', 'CPSC recalls']) +
    '<div id="camera"></div><div id="results" aria-live="polite"></div>';
  let serial = 0;
  async function find() {
    const current = ++serial,
      q = val('query'),
      out = $('results'),
      mode = val('mode');
    if (mode === 'Produce codes' || /plu|code for/i.test(q) || /^\d{4}$/.test(q)) {
      const a = await call('lookup_plu', { query: q });
      if (serial !== current) return;
      out.innerHTML =
        small('State WIC reference lists. Match the variety and store procedure.') +
        (directory(a.items) || note('No code found.'));
      return;
    }
    if (mode === 'USDA products') {
      const a = await call('search_public_products', { query: q });
      if (serial !== current) return;
      out.innerHTML =
        note(
          a.source +
            ' · cached ' +
            a.retrieved.slice(0, 10) +
            ' · limited catalog, no store stock information.',
        ) +
        (a.items
          .map((x) =>
            box(
              link(x.url, x.name) + small(x.brand + ' · UPC ' + x.upc + ' · published ' + x.date),
            ),
          )
          .join('') || small('No match in the cached sample.'));
      return;
    }
    if (mode === 'CPSC recalls') {
      const a = await call('search_recalls', { query: q });
      if (serial !== current) return;
      out.innerHTML =
        alertBox(a.warning) +
        small(a.start + ' through ' + a.end + ' · ' + a.rows.length + ' matches') +
        link('https://www.cpsc.gov/Recalls', 'Check current CPSC recalls') +
        a.rows.map((x) => box(link(x.url, x.name) + small(x.date + ' · ' + x.number))).join('');
      return;
    }
    const result = await call('search_inventory', { query: q, employer: profile.employer });
    if (serial !== current) return;
    out.innerHTML = productCards(result);
    bindProducts();
  }
  on('find', find, 'submit');
  on('mode', find, 'change');
  if ('BarcodeDetector' in window && navigator.mediaDevices) {
    $('camera').innerHTML =
      btn('scan', 'Scan barcode') + '<video hidden id="feed" playsinline muted></video>';
    on('scan', async () => {
      if (cam) {
        stopCamera();
        $('feed').hidden = true;
        $('scan').textContent = 'Scan barcode';
        return;
      }
      const detector = new BarcodeDetector(),
        v = $('feed');
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'environment' },
      });
      if (!v.isConnected) {
        stream.getTracks().forEach((t) => t.stop());
        return;
      }
      cam = stream;
      v.srcObject = cam;
      v.hidden = false;
      await v.play();
      $('scan').textContent = 'Stop camera';
      const detect = async () => {
        if (cam !== stream) return;
        try {
          const [code] = await detector.detect(v);
          if (code && /^\d{8,14}$/.test(code.rawValue)) {
            $('query').value = code.rawValue;
            $('scan').click();
            await find();
            return;
          }
          setTimeout(detect, 300);
        } catch {
          stopCamera();
          toast('Camera unavailable. Enter the code instead.');
        }
      };
      detect();
    });
  } else
    $('camera').innerHTML = small('Camera scanning unavailable here. Type or paste a barcode.');
  await find();
}

const attributes = {
  title: 'Title',
  summary: 'Short summary',
  url: 'Full source URL',
  publisher: 'Publisher',
  version: 'Source version',
  employer: 'Employer (* for all)',
  keywords: 'Activation phrases, comma separated',
  semantic: 'Semantic cue',
  exclusions: 'Exclusions, comma separated',
  priority: 'Priority (0–100)',
  budget: 'Summary token budget',
  effective_from: 'Effective from',
  effective_until: 'Effective through',
  expires: 'Expires',
  passages: 'Supporting passages',
  enabled: 'Enabled',
  historical: 'Historical only',
};
const authorities = [
  'contribution',
  'reference',
  'legislation',
  'regulation',
  'employer',
  'agency',
  'community',
  'developer',
];
const blank = () => ({
  id: '',
  revision: 0,
  employer: '*',
  version: '1',
  publisher: 'Workspace',
  budget: 160,
  priority: 50,
  enabled: true,
  approval: 'draft',
  jurisdiction: 'US',
  authority: 'contribution',
});
const kinds = [
  'Document',
  'Public URL',
  'Policy',
  'Legislation',
  'Product',
  'Telephone directory',
  'Terminology',
  'Alternative summary',
  'Correction',
  'Source integration',
  'Test question',
  'Counterexample',
];
function differences(a, b) {
  return (
    Object.keys(b)
      .filter((k) => JSON.stringify(a[k]) !== JSON.stringify(b[k]))
      .map(
        (k) =>
          `<h3>${esc(attributes[k] || k)}</h3>${small('Earlier · ' + (a[k] ?? '—'))}<p>Revised · ${esc(b[k] ?? '—')}</p>`,
      )
      .join('') || small('Identical records')
  );
}
async function sources() {
  const out = $('main'),
    t = turn;
  out.innerHTML =
    heading(titles[8], 'Review availability and reuse limits independently of model eligibility.') +
    btn('manage', 'Open Context Manager', 'main') +
    bar('Filter by ID, title or authority') +
    '<div id="list"></div>';
  on('manage', () => go(7));
  const a = (await call('sources')).items;
  if (t !== turn) return;
  function draw() {
    const filtered = a.filter((x) =>
      (x.source_id + x.title + x.authority + x.publisher + x.review_status)
        .toLowerCase()
        .includes(val('query').toLowerCase()),
    );
    $('list').innerHTML =
      small(filtered.length + ' candidates · click a title for provenance') +
      filtered
        .map((x) =>
          detail(
            x.source_id + ' · ' + x.title,
            tag(x.review_status) +
              ' ' +
              tag(x.availability) +
              small(x.license) +
              link(x.url, 'Publisher') +
              pretty(x) +
              (level >= 3 && x.enabled && x.verification === 'direct'
                ? `<button data-verify="${x.source_id}">Recheck public source</button><div></div>`
                : ''),
          ),
        )
        .join('');
    each('[data-verify]', async (b) => {
      b.nextElementSibling.innerHTML = small('Checking public source…');
      try {
        b.nextElementSibling.innerHTML =
          pretty(await call('validate_source', { id: b.dataset.verify })) +
          small('Review any changes before editing the context.');
      } catch (e) {
        b.nextElementSibling.innerHTML = alertBox(e.message);
      }
    });
  }
  on('find', draw, 'submit');
  on('query', draw, 'input');
  draw();
}
async function research(arg) {
  const t = turn;
  $('main').innerHTML =
    heading(
      'Research Workspace',
      'Experiment privately, compare references and propose corrections.',
    ) +
    '<div class="row">' +
    btn('explore', 'Search evidence', 'main') +
    btn('ctx', 'Context Manager') +
    btn('collection', 'My collection') +
    btn('side', 'Compare sources') +
    (level >= 2 ? btn('review', 'Review queue') : '') +
    '</div><div id="lab"></div>';
  on('explore', () => searchWorkspace());
  on('ctx', () => editor());
  on('collection', collection);
  on('side', discussion);
  on('review', queue);
  if (t === turn && arg?.topic) return searchWorkspace(arg.topic);
  if (t === turn) await editor(arg || blank());
}
async function editor(initial = blank()) {
  const lab = $('lab');
  lab.innerHTML =
    box(
      '<h2>Context Manager</h2>' +
        note(
          'Sandbox edits affect only your preview. Upload only public, non-personal excerpts you have permission to use.',
        ) +
        '<label>Load a record<select id="pick"><option value="">New record</option></select></label><div class="row">' +
        btn('duplicate', 'Duplicate') +
        btn('revision', 'Revision history') +
        '</div>',
    ) + '<div id="revs"></div><div id="fields"></div>';
  const list = (await call('contexts')).items;
  if (!lab.isConnected || !$('pick')) return;
  list.forEach((x) =>
    $('pick').append(new Option(x.id + ' · ' + x.title + (x.deleted ? ' (deleted)' : ''), x.id)),
  );
  let current;
  on('pick', () => render(list.find((x) => x.id === val('pick')) || blank()), 'change');
  function read() {
    const x = { ...current };
    for (let k in attributes) {
      const node = $('c_' + k);
      x[k] =
        node.type === 'checkbox'
          ? node.checked
          : node.type === 'number'
            ? Number(node.value)
            : node.type === 'date'
              ? node.value || null
              : node.value.trim();
    }
    for (const k of ['authority', 'jurisdiction', 'approval']) x[k] = val('c_' + k);
    return x;
  }
  function render(d) {
    current = { ...blank(), ...d };
    $('pick').value = d.id || '';
    $('revs').innerHTML = '';
    const input = (k) =>
      field(
        'c_' + k,
        attributes[k],
        current[k],
        ['budget', 'priority'].includes(k)
          ? 'number'
          : ['expires', 'effective_from', 'effective_until'].includes(k)
            ? 'date'
            : ['summary', 'passages'].includes(k)
              ? 'area'
              : ['enabled', 'historical'].includes(k)
                ? 'check'
                : 'text',
      );
    $('fields').innerHTML =
      box(`<div class="flex"><h2>${esc(current.id || 'New reference')}</h2>${tag('Revision ' + current.revision)}</div>${small('Reviewer · ' + (current.reviewer || 'unassigned') + ' · ' + (current.verified || 'unverified'))}${input('title')}${input('summary')}${input('url')}${field('file', 'Extract a public file (1.5 MB maximum)', '', 'file', 'accept=".html,.txt,.md,.pdf,.csv,.json,.xml,.png,.jpg"')}${input('passages')}
 ${detail('Activation and source details', '<div class="fields">' + ['publisher', 'version', 'employer'].map(input).join('') + select('c_jurisdiction', 'Jurisdiction', ['US', 'TX'], current.jurisdiction) + select('c_authority', 'Classification', authorities, current.authority) + ['priority', 'budget', 'effective_from', 'effective_until', 'expires', 'enabled', 'historical'].map(input).join('') + '</div>' + ['keywords', 'semantic', 'exclusions'].map(input).join(''))}
 ${select('c_approval', 'Approval status', ['draft', 'approved', 'rejected'], current.approval)}
 <div class="row">${level >= 4 && !current.deleted ? btn('save', 'Save revision', 'main') + (current.id ? btn('disable', 'Disable') + btn('delete', 'Delete', 'danger') : '') : ''}${btn('stash', 'Keep in my collection') + btn('export', 'Export package')}</div>${field('import', 'Import package as a new sandbox record', '', 'file', 'accept=".json"')}`) +
      box(
        '<h2>Test a question</h2>' +
          field(
            'sample',
            'Sample question',
            current.title || 'What should I do if I miss a shift?',
          ) +
          field('budget', 'Evidence token budget', 1500, 'number') +
          btn('preview', 'Compare before & after', 'main') +
          '<div id="effect"></div>',
      ) +
      (level >= 2
        ? box(
            '<h2>Contribute</h2>' +
              small(
                'Submitting shares the record with reviewers under your grant label. Approval is separate.',
              ) +
              select('kind', 'Contribution type', kinds) +
              btn('propose', 'Submit proposal'),
          )
        : small(
            'This editor clears when you leave. Guest collections last for this session only. Export a package to keep your changes. A contributor invitation enables persistent proposals.',
          ));
    if (level < 4) $('c_approval').disabled = true;
    on('stash', async () => {
      await call('private_workspace', { action: 'save', record: read() });
      toast('Kept in your isolated collection');
    });
    on('export', () => download('context.json', { format: 2, record: read() }));
    on(
      'import',
      async () => {
        const f = $('import').files[0];
        if (!f || f.size > 150000) throw Error('Invalid package size');
        let data;
        try {
          data = JSON.parse(await f.text());
        } catch {
          throw Error('Corrupt package');
        }
        if (data.format !== 2 || !data.record?.title || !data.record?.summary)
          throw Error('Invalid package');
        const copy = {
          ...data.record,
          id: '',
          revision: 0,
          approval: 'draft',
          deleted: false,
          reviewer: '',
          verified: null,
        };
        await call('preview_context', scope('test', { overlay: copy }));
        render(copy);
        toast('Imported as an untrusted draft');
      },
      'change',
    );
    on(
      'file',
      async () => {
        const f = $('file').files[0];
        if (!f || f.size > 1536000) throw Error('Maximum file size is 1.5 MB');
        const reader = new FileReader();
        const data = await new Promise((ok, no) => {
          reader.onload = () => ok(reader.result.split(',')[1]);
          reader.onerror = no;
          reader.readAsDataURL(f);
        });
        const result = await call('extract_document', { name: f.name, data });
        $('c_passages').value = result.text;
        if (!val('c_title')) $('c_title').value = f.name;
        toast('Extracted text. Review and summarize it.');
      },
      'change',
    );
    on('preview', async () => {
      const d = await call(
        'compare_retrieval_results',
        scope(val('sample'), { overlay: read(), budget: Number(val('budget')) }),
      );
      $('effect').innerHTML =
        '<div class="compare">' +
        ['before', 'after']
          .map((k) =>
            box(
              '<h3>' +
                k +
                '</h3>' +
                small(d[k].hits.map((h) => h.id).join(' · ')) +
                d[k].direct.map((x) => small(x.id + ' · ' + x.text)).join('') +
                inspect(d[k]),
            ),
          )
          .join('') +
        '</div>';
    });
    on('save', async () => {
      const x = await call('save_context', read());
      await editor(x.record);
      toast('Revision saved');
    });
    for (const action of ['delete', 'disable'])
      on(action, async () => {
        if (
          action === 'delete' &&
          !confirm('Withdraw this record? Its revision history is retained.')
        )
          return;
        const x = await call('change_context', {
          id: current.id,
          current: current.revision,
          action,
        });
        await editor(x.record);
        toast('Record withdrawn');
      });
    on('propose', async () => {
      const x = await call('submit_source_proposal', { kind: val('kind'), record: read() });
      toast('Queued · ' + x.validation);
    });
  }
  on('duplicate', () =>
    render({
      ...read(),
      id: '',
      revision: 0,
      deleted: false,
      reviewer: '',
      verified: null,
      approval: 'draft',
      title: val('c_title') + ' copy',
    }),
  );
  on('revision', async () => {
    if (!current.id) return toast('Select an existing record');
    const vs = (await call('compare_policy_versions', { id: current.id })).items;
    $('revs').innerHTML = box(
      '<h2>Revision history</h2>' +
        vs
          .map((x, j) =>
            detail(
              'Revision ' + x.revision + ' · ' + x.operation,
              small(x.changed + ' · ' + x.actor) +
                pretty(x) +
                (vs[j + 1] ? differences(vs[j + 1], x) : '') +
                (level >= 4 && j
                  ? `<button data-restore="${x.revision}">Restore this revision</button>`
                  : ''),
            ),
          )
          .join(''),
    );
    each('[data-restore]', async (b) => {
      const x = await call('change_context', {
        action: 'restore',
        id: current.id,
        current: current.revision,
        revision: Number(b.dataset.restore),
      });
      await editor(x.record);
      toast('Restored in a new revision');
    });
  });
  render(initial);
}
async function queue() {
  const lab = $('lab');
  lab.innerHTML = heading('Review queue');
  const rows = (await call('proposals')).items;
  lab.innerHTML +=
    rows
      .map((x, i) =>
        box(`${tag(x.status)}<h3>${esc(x.body.title)}</h3>${small(x.kind + ' · ' + x.actor + ' · ' + x.stamp)}<p>${esc(x.body.summary)}</p>${link(x.body.url, 'Check source')}${detail('Package', pretty(x.body))}${small(x.comment)}
 <div class="row"><button data-dl="${i}">Export</button><button data-test="${i}">Test in sandbox</button>${x.body.id ? `<button data-diff="${i}">Compare</button>` : ''}</div><div id="diff${i}"></div>
 ${level >= 3 && ['pending', 'reviewed'].includes(x.status) ? field('comment' + i, 'Review comment') + '<div class="row">' + ['reviewed', 'rejected', ...(level >= 4 && x.status === 'reviewed' ? ['approved'] : [])].map((a) => `<button data-action="${a}" data-index="${i}">${{ approved: 'Approve', reviewed: 'Mark reviewed', rejected: 'Reject' }[a]}</button>`).join('') + '</div>' : ''}`),
      )
      .join('') || small('No submissions yet.');
  each('[data-dl]', (b) =>
    download('contribution.json', { format: 2, record: rows[b.dataset.dl].body }),
  );
  each('[data-test]', (b) => editor(rows[b.dataset.test].body));
  each('[data-diff]', async (b) => {
    const x = rows[b.dataset.diff].body;
    $('diff' + b.dataset.diff).innerHTML = differences(
      (await call('retrieve_document', { id: x.id })).record,
      x,
    );
  });
  each('[data-action]', async (b) => {
    let i = b.dataset.index;
    await call('review_proposal', {
      id: rows[i].id,
      action: b.dataset.action,
      comment: val('comment' + i),
    });
    await queue();
  });
  if (level >= 3) {
    const a = await call('audit_history');
    lab.insertAdjacentHTML('beforeend', detail('Audit history', pretty(a.items)));
  }
}
function discussion() {
  $('lab').innerHTML =
    box(
      '<h2>Compare perspectives</h2>' +
        field('topic', 'Workplace question', 'Can we discuss wages?') +
        btn('compare', 'Compare references', 'main'),
    ) +
    box(
      '<h2>Community experience</h2>' +
        small(
          'A separate search. Only the search terms below go to Reddit if live access is explicitly selected and configured.',
        ) +
        field('terms', 'Non-personal search terms', 'intermittent leave') +
        '<div class="fields">' +
        field('subreddit', 'Subreddit', 'walmart') +
        select('sort', 'Sort', ['relevance', 'new', 'top']) +
        field('from', 'From', '', 'date') +
        field('until', 'Through', '', 'date') +
        '</div>' +
        field('live', 'Send this search to Reddit using approved live access', false, 'check') +
        btn('reddit', 'Search discussions'),
    ) +
    '<div class="compare"><div id="policy"></div><div id="laws"></div><div id="agency"></div><div id="community"></div><div id="unknown"></div></div>';
  on('compare', async () => {
    const q = scope(val('topic'));
    const a = await call('ask', q);
    for (let [id, title, types] of [
      ['policy', 'Employer policy', ['employer']],
      ['laws', 'Applicable law to check', ['legislation', 'regulation']],
      ['agency', 'Agency guidance', ['agency']],
    ]) {
      const hits = a.hits.filter((h) => types.includes(h.authority));
      $(id).innerHTML = box(
        '<h3>' + title + '</h3>' + (hits.map(cite).join('') || small('No matching evidence.')),
      );
    }
    $('unknown').innerHTML = box('<h3>Unresolved questions</h3>' + esc(a.clarify));
  });
  on('reddit', async () => {
    const live = $('live').checked;
    const a = await call('search_reddit', {
      subreddit: val('subreddit'),
      query: val('terms'),
      sort: val('sort'),
      start: val('from') || null,
      end: val('until') || null,
      live,
      consent: live,
    });
    $('community').innerHTML = box(
      '<h3>Community experience</h3>' +
        tag(a.status) +
        (a.items
          .map(
            (x) =>
              `<h3>${link(x.permalink, x.title)}</h3>${small(x.date + ' · r/' + a.subreddit)}<p>${esc(x.discussion)}</p>`,
          )
          .join('') || small('No discussions found.')),
    );
  });
}

async function settings() {
  $('main').innerHTML =
    heading('Settings', 'Changes to display and search preferences stay in this browser.') +
    box(
      '<h2>Your workplace</h2>' +
        select('employer', 'Employer', user.employers, profile.employer) +
        select(
          'state',
          'Jurisdiction (US federal or Texas + federal)',
          ['US', 'TX'],
          profile.state,
        ) +
        select('theme', 'Appearance', ['System', 'Light', 'Dark'], profile.theme) +
        field('large', 'Large type', profile.large, 'check') +
        field(
          'model',
          'Let the server’s local model select a passage and ask a follow-up',
          profile.model,
          'check',
        ) +
        small(
          'Search runs on this server. Optional models run on the server host. The journal stays on this device. External AI and phone inference are off.',
        ) +
        btn('prefs', 'Save preferences', 'main'),
    ) +
    box(
      '<h2>Associate services</h2>' +
        tag('SIMULATED') +
        small('Examples only. No access to your employer account.') +
        select(
          'service',
          'Example',
          user.capabilities.filter((c) => c.startsWith('get_')),
        ) +
        btn('try', 'Run example') +
        '<div id="sampleResult"></div>',
    ) +
    (level >= 4
      ? box('<h2>Providers</h2>' + btn('providers', 'Manage providers') + '<div id="config"></div>')
      : '') +
    box(
      '<h2>System health</h2><div id="health">Checking…</div>' + btn('schema', 'Download OpenAPI'),
    ) +
    (level === 5 ? btn('admin', 'Owner access', 'main') : '') +
    btn('closeSession', 'Close session');
  on('prefs', () => {
    if (
      profile.employer !== val('employer') ||
      profile.state !== val('state') ||
      !!profile.model !== $('model').checked
    )
      clearThread();
    profile = {
      employer: val('employer'),
      state: val('state'),
      theme: val('theme'),
      large: $('large').checked,
      model: $('model').checked,
    };
    localStorage.setItem('ri-preferences', JSON.stringify(profile));
    theme();
    nav();
    toast('Saved');
  });
  on('try', async () => {
    $('sampleResult').innerHTML = pretty(await call(val('service'), { employer: val('employer') }));
  });
  on('providers', manageProviders);
  on('admin', () => go(10));
  on('schema', async () => download('openapi.json', await call('openapi')));
  on('closeSession', signOut);
  await showHealth();
}
async function showHealth() {
  const dest = $('health'),
    a = await call('health'),
    m = a.models;
  if (!dest?.isConnected) return;
  dest.innerHTML = `<div class="flex">${tag('v' + a.version)}${tag('Service · ' + a.service)}</div>${small(a.enabled + ' enabled records · ' + a.sources + ' candidates · ' + a.direct + ' direct reads · ' + a.review_due + ' due for review')}${small('Local generation · ' + (m.ready ? 'ready' : 'unavailable or disabled') + ' • ' + m.selected.language)}${small('Semantic search · ' + (m.semantic ? 'ready' : 'keyword fallback') + ' • ' + m.vectors + ' vectors • ' + m.selected.embedding)}${level === 5 ? detail('Local models', select('llm', 'Generation', ['disabled', ...m.language], m.selected.language) + select('embedding', 'Embedding', ['disabled', ...m.embedding], m.selected.embedding) + btn('applyModels', 'Set local models')) : ''}`;
  on('applyModels', async () => {
    await call('configure_models', { language: val('llm'), embedding: val('embedding') });
    await showHealth();
  });
}
async function manageProviders() {
  const list = (await call('providers')).items;
  const config = $('config');
  if (!config) return;
  config.innerHTML =
    select('provider', 'Select or add', ['New provider', ...list.map((x) => x.name)]) +
    '<div id="providerFields"></div>';
  function draw() {
    const x = list[$('provider').selectedIndex - 1] || { capabilities: user.capabilities };
    $('providerFields').innerHTML =
      small(
        'Simulators use built-in examples. Configuring a URL never installs executable code. Production adapters require server installation.',
      ) +
      '<div class="fields">' +
      field('pName', 'Name', x.name) +
      field('pEmployer', 'Employer', x.employer) +
      select('pType', 'Provider type', user.slots, x.type) +
      select('pAdapter', 'Adapter', ['synthetic', 'pending'], x.adapter) +
      field('pDocs', 'Documentation URL', x.documentation) +
      field('pURL', 'Authorized base URL', x.base_url) +
      select(
        'pAuth',
        'Authentication',
        ['none', 'OAuth2', 'mTLS', 'server token'],
        x.authentication,
      ) +
      field('pRef', 'Credential reference only (no secrets)', x.credential_reference) +
      field('pScopes', 'Scopes', x.scopes || 'read') +
      field('pClass', 'Data classification', x.classification || 'Synthetic') +
      field('pTimeout', 'Timeout in seconds', x.timeout || 5, 'number') +
      field('pRate', 'Requests/minute', x.rate || 60, 'number') +
      '</div>' +
      field('pCaps', 'Capabilities (comma separated)', x.capabilities.join(', '), 'area') +
      field('pMap', 'Field mapping as JSON', JSON.stringify(x.mapping || {})) +
      field('pEnabled', 'Enabled', x.enabled, 'check') +
      '<div class="row">' +
      btn('install', 'Save adapter', 'main') +
      (x.id ? btn('testConnection', 'Test saved connection') : '') +
      '</div><div id="pState">' +
      small([x.sync, x.last_success, x.error].filter(Boolean).join(' · ')) +
      '</div>';
    on('install', async () => {
      const a = await call('save_provider', {
        id: x.id || '',
        name: val('pName'),
        employer: val('pEmployer'),
        type: val('pType'),
        adapter: val('pAdapter'),
        documentation: val('pDocs'),
        base_url: val('pURL'),
        authentication: val('pAuth'),
        credential_reference: val('pRef'),
        scopes: val('pScopes'),
        classification: val('pClass'),
        timeout: +val('pTimeout'),
        rate: +val('pRate'),
        capabilities: val('pCaps')
          .split(',')
          .map((t) => t.trim())
          .filter(Boolean),
        mapping: JSON.parse(val('pMap')),
        enabled: $('pEnabled').checked,
      });
      user = await call('session_info');
      await settings();
      await manageProviders();
      $('provider').value = a.provider.name;
      $('provider').dispatchEvent(new Event('change'));
      toast('Adapter saved');
    });
    on('testConnection', async () => {
      $('pState').innerHTML = pretty((await call('test_provider', { id: x.id })).provider);
    });
  }
  on('provider', draw, 'change');
  draw();
}
async function owner() {
  $('main').innerHTML =
    heading('Owner access', 'Retail Insight · Private access') +
    box(
      '<h2>Retail Insight — Associate Assistance Demonstration</h2><div id="health">Checking service…</div>' +
        btn('adminLaunch', 'Open administration', 'main'),
    ) +
    '<div id="links"></div>' +
    detail(
      'Issue a role invitation',
      small(
        'Anyone with this link receives its role. Use a distinct grant per contributor. Revocation ends access for every holder.',
      ) +
        field('grantLabel', 'Attribution label') +
        select('role', 'Role', ['private', 'contributor', 'reviewer', 'administrator', 'viewer']) +
        field('grantDays', 'Expires in days', 7, 'number') +
        btn('issue', 'Create invitation'),
    );
  on('adminLaunch', () => go(9));
  const render = async (data) => {
    const d = await call('access_links', data);
    if (!$('links')) return;
    $('links').innerHTML = d.items
      .map((x, j) =>
        box(`<div class="flex">${tag(x.role)}${tag(x.active ? 'Active' : 'Inactive')}</div><h3>${esc(x.label)}</h3>${small((x.active ? 'Expires ' : 'Ended ') + new Date(x.expires * 1000).toLocaleString())}
 ${x.active ? `<div class="row"><a href="${esc(x.url)}" target="_blank" rel="noreferrer noopener">Launch</a><button data-copy="${j}">Copy demonstration URL</button><button data-preview="${j}">Preview</button></div>` : ''}
 ${detail('Expiration and access', field('days' + j, 'Days', 7, 'number') + `<div class="row">${(x.active ? ['extend', 'expire', 'revoke', 'rotate'] : ['rotate']).map((a) => `<button data-grant="${a}" data-i="${j}">${{ extend: 'Extend', expire: 'Expire now', revoke: 'Revoke', rotate: 'Regenerate' }[a]}</button>`).join('')}</div>`)}`),
      )
      .join('');
    each('[data-copy]', async (b) => {
      await navigator.clipboard.writeText(d.items[b.dataset.copy].url);
      toast('Private invitation copied');
    });
    each('[data-preview]', (b) =>
      window.open(
        d.items[b.dataset.preview].url,
        '_blank',
        'noopener,noreferrer,width=390,height=844',
      ),
    );
    each('[data-grant]', async (b) => {
      const i = b.dataset.i,
        x = d.items[i],
        action = b.dataset.grant;
      if (
        action !== 'extend' &&
        !confirm('This ends all existing sessions for this link. Continue?')
      )
        return;
      await render({ id: x.id, revision: x.revision, action, days: +val('days' + i) });
    });
  };
  on('issue', () =>
    render({
      action: 'issue',
      label: val('grantLabel'),
      role: val('role'),
      days: +val('grantDays'),
    }),
  );
  await Promise.all([render({}), showHealth()]);
}
async function init() {
  theme();
  user = await call('session_info');
  level = ['viewer', 'private', 'contributor', 'reviewer', 'administrator', 'owner'].indexOf(
    user.role,
  );
  if (level === 5) titles.push('Owner access');
  if (!user.employers.includes(profile.employer)) profile.employer = 'Walmart';
  profile.state = profile.state || 'US';
  on('menu', toggle);
  on('logout', signOut);
  on('profile', () => go(9));
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && $('drawer')?.classList.contains('open')) toggle();
  });
  await go(level === 5 ? 10 : 0);
}
run(init);

async function collection() {
  const lab = $('lab');
  lab.innerHTML = box(
    '<h2>My collection</h2>' +
      small(
        user.role === 'viewer'
          ? 'Temporary for this session. Entries expire after eight hours at most.'
          : 'Saved for this invitation. Anyone sharing the invitation can see its collection.',
      ) +
      alertBox(
        'Research sources only. Keep personal notes in your encrypted journal. These items do not enter shared search.',
      ) +
      bar('Search this collection') +
      '<div id="collectionItems"></div>',
  );
  async function show() {
    const dest = $('collectionItems'),
      q = val('query');
    const a = q ? await call('search_workspace', scope(q)) : await call('private_workspace');
    dest.innerHTML =
      a.items
        .map((x, i) =>
          box(
            `<h3>${esc(x.record.title)}</h3>${small(x.record.summary)}<div class="row"><button data-load="${i}">Open in editor</button><button data-drop="${i}">Remove</button></div>`,
          ),
        )
        .join('') ||
      note(
        q ? 'No matches.' : 'Use “Keep in my collection” in Context Manager to add a record here.',
      );
    each('[data-load]', (b) => editor(a.items[b.dataset.load].record));
    each('[data-drop]', async (b) => {
      await call('private_workspace', { action: 'remove', id: a.items[b.dataset.drop].id });
      await show();
    });
  }
  on('find', show, 'submit');
  await show();
}
