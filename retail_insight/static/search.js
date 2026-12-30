'use strict';
async function searchWorkspace(topic = '') {
  const target = $('lab');
  const views = {
    law: 'Government & law',
    employer: 'Employer publications',
    workers: 'Worker reports & indexed posts',
    other: 'Independent reporting & other sources',
  };
  const communities = [
    'reddit.com/r/walmart',
    'reddit.com/r/walmartemployees',
    'reddit.com/r/retail',
    'reddit.com/r/target',
    'reddit.com/r/lowes',
    'reddit.com/r/homedepot',
  ];
  const options = {
    pullpush: 'Reddit index (PullPush)',
    wikipedia: 'Wikipedia',
    commons: 'Wikimedia Commons',
    register: 'Federal Register',
    fda: 'FDA food enforcement',
    hn: 'Hacker News',
    'hn-links': 'Hacker News URL index',
  };
  const availability = { live: 'Live lookup', cached: 'Cached', local: 'Local' };
  const item = (x) => {
    const discussion = x.source === 'pullpush' || x.source === 'indexed discussion';
    const hn = x.source === 'hn-links' || x.source === 'hn';
    const source = hn ? 'Hacker News index' : options[x.source] || x.source;
    const coverage = x.coverage === 'link' ? 'title & link' : x.coverage;
    const age = x.freshness_days;
    const published = x.published
      ? (hn ? 'Submitted ' : 'Published ') + x.published.slice(0, 10)
      : 'Publication date unknown';
    const retrieved = x.retrieved?.replace('T', ' ').replace(/(Z|\+00:00)$/, ' UTC');
    return (
      '<article class="finding">' +
      '<h4>' +
      link(x.url, x.title) +
      '</h4>' +
      '<div class="finding-labels">' +
      tag(availability[x.availability] || 'Availability unknown') +
      tag(x.kind) +
      tag(discussion ? 'Indexed ' + coverage : x.coverage) +
      '</div>' +
      (x.text ? '<p>' + esc(x.text) + '</p>' : '') +
      small([source, x.publisher].filter(Boolean).join(' · ')) +
      small(
        published +
          (Number.isFinite(age) ? ' · ' + age + (age === 1 ? ' day old' : ' days old') : ''),
      ) +
      small(retrieved ? 'Retrieved ' + retrieved : 'Retrieval time unknown') +
      detail(
        'Source details',
        small(
          (x.jurisdiction || 'Jurisdiction unknown') + ' · ' + (x.revision || 'No revision supplied'),
        ) +
          small('Corroboration unverified. Factual confidence unassessed.') +
          (x.thread ? link(x.thread, 'Index discussion') : ''),
      ) +
      '</article>'
    );
  };
  target.innerHTML =
    box(
      '<div class="cap">Evidence search</div><h2>Look at the same issue from different sides</h2>' +
        small(
          'Start locally, then choose whether to search indexed Reddit posts. Journal entries and private workspaces stay separate.',
        ) +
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
    '<div id="searchProgress" role="status" tabindex="-1"></div><div id="findings"></div>' +
    detail('Search service & provider status', '<div id="sourceState">Checking this index…</div>');
  const progress = $('searchProgress');
  let previous = '',
    last,
    sequence = 0;
  const review = (preview) => {
    $('outside').innerHTML = detail(
      'Search outside this server · Reddit discussion index & more',
      '<div class="fields">' +
        '<label>Provider<select id="destination">' +
        Object.entries(options)
          .map(([k, v]) => '<option value="' + esc(k) + '">' + esc(v) + '</option>')
          .join('') +
        '</select></label>' +
        '<label><span id="siteLabel">Reddit community</span><select id="sendSite">' +
        '<optgroup label="Reddit communities">' +
        communities
          .map(
            (site) =>
              '<option value="' + esc(site) + '">' + esc(site.replace('reddit.com/', '')) + '</option>',
          )
          .join('') +
        '</optgroup><optgroup label="Other sites for links">' +
        '<option value="">All sites</option><option value="reddit.com">reddit.com</option>' +
        '</optgroup></select></label></div>' +
        field(
          'previewTerms',
          'Public topic words · edit before sending',
          preview,
          'text',
          'maxlength="150" autocomplete="off" spellcheck="false" aria-describedby="sendPrivacy"',
        ) +
        '<p id="sendPrivacy" class="sub">Keep personal details out. Your question, history, imports, dates and filters stay on this server.</p>' +
        '<div class="note"><strong id="sendReview"></strong><p id="providerHelp" class="sub"></p></div>' +
        '<div class="row">' +
        '<button type="button" id="outsideSend" class="main" aria-describedby="sendReview providerHelp">Send reviewed search</button>' +
        btn('outsideLinks', 'Prepare browser links') +
        '</div>' +
        small(
          'Browser links use the words and site above. They contact a search engine only when you open a link.',
        ),
    );
    const update = () => {
      const provider = val('destination');
      const site = val('sendSite');
      const terms = val('previewTerms');
      const reddit = provider === 'pullpush';
      const urlIndex = provider === 'hn-links';
      $('siteLabel').textContent = reddit
        ? 'Reddit community'
        : urlIndex
          ? 'Site for URL index'
          : 'Site for browser links';
      $('providerHelp').textContent = reddit
        ? 'Only these words and the community go to PullPush. Its independent index can lag behind Reddit. It does not use the live Reddit API.'
        : urlIndex
          ? 'Only the site goes to the Hacker News URL index. It covers links submitted to Hacker News.'
          : 'Only these public words go to the provider.';
      const summary = $('sendReview');
      if (!terms) summary.textContent = 'Enter public topic words to continue.';
      else if (reddit && !communities.includes(site))
        summary.textContent = 'Choose a community for PullPush or prepare browser links.';
      else if (urlIndex && !site) summary.textContent = 'Choose a site for the URL index.';
      else {
        const words = urlIndex ? '' : '“' + terms + '”';
        summary.textContent = [options[provider], words, reddit || urlIndex ? site : '']
          .filter(Boolean)
          .join(' · ');
      }
    };
    let linkSite = '';
    $('destination').onchange = () => {
      $('sendSite').value =
        val('destination') === 'pullpush' && !communities.includes(linkSite)
          ? communities[0]
          : linkSite;
      update();
    };
    $('sendSite').onchange = () => {
      linkSite = val('sendSite');
      update();
    };
    $('previewTerms').oninput = update;
    update();
    on('outsideLinks', () => show('interactive'));
    on('outsideSend', () => show('external'));
  };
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
      if (!terms) {
        $('previewTerms').focus();
        throw Error('Enter public topic words first.');
      }
      if (access === "external" && provider === "pullpush" && !active.includes("workers")) {
        $("pickworkers").focus();
        throw Error("Select worker reports before searching community discussions.");
      }
      if (access === 'external' && provider === 'pullpush' && !communities.includes(site)) {
        $('sendSite').focus();
        throw Error('Choose a Reddit community for PullPush.');
      }
      if (access === 'external' && provider === 'hn-links' && !site) {
        $('sendSite').focus();
        throw Error('Choose a site for the URL index.');
      }
      Object.assign(payload, {
        public_terms: terms,
        provider,
        public_site:
          access === 'interactive' || ['pullpush', 'hn-links'].includes(provider) ? site : '',
        consent: true,
      });
    } else $('outside').replaceChildren();
    const mark = ++sequence;
    progress.textContent = 'Looking for evidence…';
    try {
      const r = await call('semantic_search', payload);
      if (!progress.isConnected || mark !== sequence) return;
      last = r;
      const communitySearch = access === 'external' && payload.provider === 'pullpush';
      const order =
        communitySearch && active.includes('workers')
          ? ['workers', ...active.filter((k) => k !== 'workers')]
          : active;
      const groups = order.map((k) => {
        let hits = r.items.filter((x) => x.perspective === k);
        return box(
          '<h3>' +
            esc(views[k]) +
            ' · ' +
            hits.length +
            '</h3>' +
            (k === 'workers'
              ? note(
                  'Indexed worker posts are anecdotal. Open the original discussion to check context. Live lookup refers to the index. Reddit’s live API is not used.',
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
                (communitySearch ? small(payload.public_site) : '') +
                r.providers
                  .map((h) =>
                    small(
                      [
                        options[h.provider] || h.provider,
                        h.status,
                        h.ms + ' ms',
                        h.received + ' received',
                      ].join(' · '),
                    ),
                  )
                  .join('') +
                (communitySearch && !active.includes('workers')
                  ? small('Worker reports are hidden by your local perspective filters.')
                  : ''),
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
      const providerStatus = r.providers
        .map((h) => (options[h.provider] || h.provider) + ' · ' + h.status + '. ')
        .join('');
      progress.textContent =
        providerStatus +
        r.items.length +
        (r.items.length === 1 ? ' match. ' : ' matches. ') +
        (r.diagnostics.warning || '') +
        (r.items.length
          ? ''
          : ' Try fewer filters. An empty recall search cannot establish safety.');
      if (access === 'local') review(r.preview);
      else if (document.activeElement === document.body) progress.focus();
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
      if (!progress.isConnected || mark !== sequence) return;
      progress.textContent = e.message || 'Search failed. Try again locally.';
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
      sequence++;
      progress.textContent = '';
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
            'PullPush searches an independent index of Reddit discussions. SearXNG is configured separately by the operator.',
          ) +
          pretty(x.index.models);
    })
    .catch(() => {
      state.textContent = 'Index status unavailable.';
    });
  if (topic) await show();
}
