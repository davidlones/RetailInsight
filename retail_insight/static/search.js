'use strict';
async function searchWorkspace(topic = '') {
  const target = $('lab');
  const views = {
    law: 'Law & regulators',
    employer: 'Employer publications',
    workers: 'Worker reports',
    other: 'Other sources',
  };
  const options = {
    wikipedia: 'Wikipedia',
    commons: 'Wikimedia Commons',
    register: 'Federal Register',
    fda: 'FDA food enforcement',
    hn: 'Hacker News',
    'hn-links': 'Hacker News URL index',
  };
  const descriptor = (x) =>
    x.source === 'hn-links' || x.source === 'hn' ? 'Hacker News index · submission date' : x.source;
  const item = (x) =>
    '<article class="finding">' +
    '<h4>' +
    link(x.url, x.title) +
    '</h4>' +
    tag(x.kind) +
    ' ' +
    tag(x.coverage) +
    (x.text ? '<p>' + esc(x.text) + '</p>' : '') +
    small(
      [descriptor(x), x.publisher, x.published?.slice(0, 10) || 'Date unknown']
        .filter(Boolean)
        .join(' · '),
    ) +
    detail(
      'Source details',
      small(
        'Retrieved ' +
          x.retrieved.slice(0, 10) +
          ' · ' +
          (x.jurisdiction || 'Jurisdiction unknown') +
          ' · ' +
          (x.revision || 'No revision supplied'),
      ) +
        small('Corroboration unverified. Factual confidence unassessed.') +
        (x.thread ? link(x.thread, 'Index discussion') : ''),
    ) +
    '</article>';
  target.innerHTML =
    box(
      '<div class="cap">Evidence search</div><h2>Look at the same issue from different sides</h2>' +
        small('Start on this server. Journal entries and private workspaces stay separate.') +
        '<form id="evidenceForm">' +
        field(
          'researchQuery',
          'Question or topic',
          topic,
          'area',
          'rows="2" maxlength="400" required',
        ) +
        '<div class="perspectives">' +
        Object.entries(views)
          .map(([k, v]) => field('pick' + k, v, true, 'check'))
          .join('') +
        '</div>' +
        detail(
          'Refine your search',
          field(
            'domains',
            'Sites, separated by commas',
            '',
            'text',
            'placeholder="reddit.com/r/walmart, dol.gov"',
          ) +
            '<div class="fields">' +
            select('rank', 'Ranking', ['hybrid', 'keyword', 'semantic']) +
            select('geo', 'Jurisdiction', ['', 'US', 'TX']) +
            field('startDay', 'Published from', '', 'date') +
            field('endDay', 'Published through', '', 'date') +
            '</div>' +
            field('feedOnly', 'Feed results only', false, 'check') +
            small(
              'Use quotes for a phrase, AND, OR, NOT or site:example.org. Date filters skip undated material.',
            ),
        ) +
        detail(
          'Add a public excerpt for this search',
          small(
            'Only paste public material you may use. This tab sends it to this server for temporary ranking. No URL is fetched.',
          ) +
            field('pasteTitle', 'Source title', '', 'text', 'maxlength="160"') +
            field('pasteUrl', 'Public HTTPS link', '', 'url', 'maxlength="900"') +
            field('pasteText', 'Excerpt', '', 'area', 'maxlength="6000"'),
        ) +
        '<div class="row"><button class="main" id="localSearch">Search locally</button>' +
        btn('resetSearch', 'Clear') +
        (thread ? btn('returnDraft', 'Return to draft') : '') +
        '</div></form>' +
        '<div id="followState"></div><div id="outside"></div>',
    ) +
    '<div id="searchProgress" role="status"></div><div id="findings"></div>' +
    detail('Search service & provider status', '<div id="sourceState">Checking this index…</div>');
  let previous = '',
    last,
    sequence = 0;
  const show = async (access = 'local') => {
    const q = val('researchQuery');
    if (!q) return;
    const active = Object.keys(views).filter((k) => $('pick' + k).checked);
    if (!active.length) throw Error('Select a perspective.');
    const payload = {
      query: q,
      prior: previous,
      domains: val('domains')
        .split(',')
        .map((x) => x.trim())
        .filter(Boolean),
      perspectives: active,
      mode: val('rank'),
      since: val('startDay') || null,
      until: val('endDay') || null,
      jurisdiction: val('geo'),
      feed: $('feedOnly').checked,
      import_title: val('pasteTitle'),
      import_url: val('pasteUrl'),
      import_text: val('pasteText'),
      access,
    };
    if (access !== 'local') {
      const terms = val('previewTerms'),
        provider = val('destination'),
        site = val('sendSite');
      if (!terms) throw Error('Enter public topic words first.');
      Object.assign(payload, { public_terms: terms, provider, public_site: site, consent: true });
    }
    const mark = ++sequence;
    $('searchProgress').textContent = 'Looking for evidence…';
    try {
      let r = await call('semantic_search', payload);
      if (!target.isConnected || !$('findings') || mark !== sequence) return;
      last = r;
      const groups = active.map((k) => {
        let hits = r.items.filter((x) => x.perspective === k);
        return box(
          '<h3>' +
            esc(views[k]) +
            ' · ' +
            hits.length +
            '</h3>' +
            (k === 'workers'
              ? note(
                  'Anecdotes and indexed links. Check the original discussion. No employment finding.',
                )
              : k === 'employer'
                ? small('Public references may differ from current internal policy.')
                : '') +
            (hits.length
              ? hits.slice(0, 3).map(item).join('') +
                (hits.length > 3 ? detail('More matches', hits.slice(3).map(item).join('')) : '')
              : small('No match in the selected sources.')),
        );
      });
      const sourceName = (id) => r.items.find((x) => x.id === id)?.title || id;
      $('findings').innerHTML =
        (r.providers.length
          ? box(
              '<h3>Provider response</h3>' +
                r.providers
                  .map((h) =>
                    small(
                      options[h.provider] + ' · ' + h.status + ' · ' + h.received + ' received',
                    ),
                  )
                  .join(''),
            )
          : '') +
        (r.links
          ? box(
              '<h3>Open a search yourself</h3>' +
                small('The selected site receives your public terms when you open a link.') +
                Object.entries(r.links)
                  .map(([k, v]) => '<p>' + link(v, k) + '</p>')
                  .join(''),
            )
          : '') +
        '<div class="compare">' +
        groups.join('') +
        '</div>' +
        (r.comparisons.length
          ? box(
              '<h3>Questions to check</h3>' +
                r.comparisons
                  .map(
                    (c) =>
                      '<p>' + esc(c.prompt) + '</p>' + small(c.ids.map(sourceName).join(' / ')),
                  )
                  .join('') +
                small(
                  'These are prompts for comparison. Differences can reflect scope, dates or wording.',
                ),
            )
          : '') +
        box(
          '<h3>Continue the search</h3>' +
            field('nextQuery', 'Add a follow-up', '', 'text', 'maxlength="180"') +
            btn('followSearch', 'Search with context') +
            '<div class="row">' +
            r.related
              .map((s, i) => '<button data-related="' + i + '">' + esc(s) + '</button>')
              .join('') +
            '</div>',
        ) +
        box(
          '<h3>Export results</h3>' +
            small('Exports contain result text and public links. Review them before sharing.') +
            btn('resultsJson', 'JSON') +
            btn('resultsMd', 'Markdown'),
        ) +
        detail(
          'Inspect ranking',
          pretty({
            diagnostics: r.diagnostics,
            results: r.items.map((x) => ({
              title: x.title,
              source: x.kind,
              bm25: x.bm25,
              cosine: x.similarity,
              relevance: x.relevance,
              rank: x.rank_score,
            })),
          }),
        );
      $('searchProgress').textContent =
        r.items.length +
        ' matches. ' +
        (r.diagnostics.warning || '') +
        (r.items.length
          ? ''
          : ' Try fewer filters. An empty recall search cannot establish safety.');
      if (access === 'local') {
        $('outside').innerHTML = detail(
          'Search outside this server',
          small(
            'Review the public terms. Only those terms go to the selected provider. Your question, earlier searches and imports stay here. The URL index sends only the selected domain. It covers links submitted to Hacker News.',
          ) +
            field(
              'previewTerms',
              'Public topic words',
              r.preview,
              'text',
              'maxlength="150" autocomplete="off"',
            ) +
            '<label>Provider<select id="destination">' +
            Object.entries(options)
              .map(([k, v]) => '<option value="' + k + '">' + v + '</option>')
              .join('') +
            '</select></label>' +
            select('sendSite', 'Site for browser links or the URL index', [
              '',
              'reddit.com/r/walmart',
              'reddit.com/r/walmartemployees',
              'reddit.com/r/retail',
              'reddit.com',
            ]) +
            '<div class="row">' +
            btn('outsideLinks', 'Prepare browser links') +
            btn('outsideSend', 'Send reviewed search', 'main') +
            '</div>',
        );
        on('outsideLinks', () => show('interactive'));
        on('outsideSend', () => show('external'));
      }
      const follow = async (t) => {
        if (!t) return;
        previous = (previous + ' ' + q).trim().slice(-180);
        $('researchQuery').value = t;
        $('followState').innerHTML =
          small('Including earlier topic · ' + previous) +
          btn('forgetTopic', 'Remove earlier topic');
        on('forgetTopic', () => {
          previous = '';
          $('followState').replaceChildren();
          return show();
        });
        await show();
      };
      on('followSearch', () => follow(val('nextQuery')));
      each('[data-related]', (b, i) => follow(r.related[i]));
      on('resultsJson', () =>
        download('evidence.json', { items: last.items, providers: last.providers }),
      );
      on('resultsMd', () =>
        download(
          'evidence.md',
          last.items
            .map(
              (x) =>
                '## ' +
                x.title.replace(/[^\p{L}\p{N} .,–-]/gu, ' ') +
                '\n\n' +
                x.kind +
                ' · ' +
                x.coverage +
                '\n\n' +
                x.text
                  .split('\n')
                  .map((v) => '    ' + v)
                  .join('\n') +
                '\n\n<' +
                x.url +
                '>',
            )
            .join('\n\n'),
          'text/markdown',
        ),
      );
    } catch (e) {
      if ($('searchProgress'))
        $('searchProgress').textContent = e.message || 'Search failed. Try again locally.';
      throw e;
    }
  };
  on('evidenceForm', () => show(), 'submit');
  on('resetSearch', () => {
    sequence++;
    return searchWorkspace();
  });
  on('returnDraft', () => go(0));
  on(
    'researchQuery',
    () => {
      $('outside').replaceChildren();
    },
    'input',
  );
  const state = $('sourceState');
  call('search_status', {})
    .then((x) => {
      if (state.isConnected)
        state.innerHTML =
          small(x.index.documents + ' documents · ' + x.index.chunks + ' passages') +
          x.feeds.map((f) => small(f.label + ' · HTTP ' + f.status + ' · ' + f.updated)).join('') +
          small('On demand only. Last request status appears with results.') +
          small(Object.values(options).join(' · ')) +
          small(
            'Direct Reddit requires approved credentials. SearXNG is configured separately by the operator.',
          ) +
          pretty(x.index.models);
    })
    .catch(() => {
      state.textContent = 'Index status unavailable.';
    });
  if (topic) await show();
}
