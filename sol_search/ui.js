const $ = (s) => document.querySelector(s),
  out = $('section');
function el(tag, text, parent = out) {
  const e = document.createElement(tag);
  e.textContent = text;
  parent.append(e);
  return e;
}
async function api(op, body = {}) {
  let r = await fetch('/v1/' + op, {
    method: 'POST',
    headers: { Authorization: 'Bearer ' + $('#key').value, 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!r.ok)
    throw Error(r.status === 403 ? 'Check your local access key.' : 'Check your query or index.');
  return r.json();
}
$('form').onsubmit = async (e) => {
  e.preventDefault();
  out.replaceChildren();
  try {
    let r = await api('search', { query: $('#query').value, mode: $('#mode').value });
    el('p', r.items.length + ' results');
    for (let x of r.items) {
      let a = el('article', '');
      let h = el('h2', '', a);
      if (x.url.startsWith('https://')) {
        let l = el('a', x.title, h);
        l.href = x.url;
        l.rel = 'noreferrer';
      } else h.textContent = x.title;
      el('small', x.kind + ' · ' + x.coverage + ' · ' + (x.published || 'Date unknown'), a);
      el('p', x.text, a);
    }
  } catch (err) {
    el('p', err.message);
  }
};
$('#status').onclick = async () => {
  out.replaceChildren();
  try {
    el('p', JSON.stringify(await api('status'), null, 2));
    el('p', JSON.stringify(await api('sources'), null, 2));
  } catch (e) {
    el('p', e.message);
  }
};
