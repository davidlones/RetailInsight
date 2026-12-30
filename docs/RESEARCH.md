# Research in 2.1.0

From an assistance result, choose the research action. Try a question about intermittent leave. Check law and regulators, employer publications or worker reports in any combination. Compare the source, date, coverage and language with the situation. A discrepancy is a question to investigate. A worker's description cannot decide another person's case. Return to the draft to edit it. The search does not contact an employer.

The bundled `sol_search` package matches [Semantic Search 1.0.0](https://github.com/davidlones/SOL-SemanticSearch/tree/v1.0.0). Its [ranking guide](https://github.com/davidlones/SOL-SemanticSearch/blob/v1.0.0/docs/ARCHITECTURE.md) describes the candidate window, FTS5, sparse concept vectors, optional dense vectors, reciprocal rank fusion and diversity. The original Ask workflow continues to select evidence by issue. Generic search ranks independently. Local search can use private terms. External search is always a separate decision.

The code in [discovery.py](../retail_insight/discovery.py) builds a separate, replaceable `research-210.db` from 44 enabled public summaries, 25 recall records and five time-limited discussion references. It never reads private journal, conversation or workspace tables. The browser can add a temporary permitted excerpt to a search. Model enhancement is optional. Use `RI_RESEARCH_EMBED=http://127.0.0.1:11434` with an installed nomic-embed-text model. Build the optional dense cache under the same state directory using `python -c 'from retail_insight.discovery import prepare; print(prepare(embed=True))'`. For upgrades, stop this copy of the app and back up any separately added subscriptions before rebuilding its derived index. Preserve the main database and browser journal separately.

## Provenance and retention

The [discussion manifest](../retail_insight/data/discussions.json) records public post identifiers, apparent publication dates, descriptive titles, original paraphrases of indexed excerpts and reporting categories. Links below identify the sources reviewed on 2026-12-30. No author names, comment archive or account information are included. The search index excludes this snapshot after 2027-01-29. Refresh from authorized sources before re-enabling, honor removals and review publication dates. Test fixtures freeze the search clock to exercise this snapshot after expiry.

- [Intermittent leave and attendance](https://www.reddit.com/r/walmart/comments/1e1b90r/)
- [Exit access](https://www.reddit.com/r/walmart/comments/1ofeixz/)
- [Reporting concerns](https://www.reddit.com/r/walmart/comments/1ywes5d/)
- [Appeal questions](https://www.reddit.com/r/walmart/comments/f12vd0/)
- [Accommodation timing](https://www.reddit.com/r/walmart/comments/1sganw3/)

A separate installation can add authorized feeds. The reference deployment indexed 40 current CPSC feed entries. A conditional second request returned 304 with zero changes. These entries are outside the reproducible base corpus. See [provider compatibility](https://github.com/davidlones/SOL-SemanticSearch/blob/v1.0.0/docs/PROVIDERS.md) for network checks, browser links and unavailable sources. Independence from Walmart and all other employers applies to every provider.
