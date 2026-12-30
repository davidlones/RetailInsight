# Community search • 30 December 2026

**LIVE VERIFIED** through the hosted Retail Insight 2.1.1 Research page and SOL Semantic Search 1.1.0. Mobile Chromium used a 390-pixel viewport. All seven public topics produced dynamically retrieved r/walmart references in a single sequential run. No paid API or Reddit login was used.

| Local question | Reviewed terms | Received | Shown | Index s | Total s | Newest post | Example post by date |
|---|---|---:|---:|---:|---:|---|---|
| Walmart attendance and points | attendance | 12 | 12 | 44.456 | 47.922 | 2026-10-11 | [2026-10-03](https://www.reddit.com/r/walmart/comments/1wwgktk/) |
| Sedgwick leave | sedgwick | 12 | 12 | 8.697 | 13.500 | 2026-10-13 | [2026-10-10](https://www.reddit.com/r/walmart/comments/1x28l0f/) |
| family caregiving leave | family leave | 12 | 12 | 31.242 | 42.058 | 2026-09-07 | [2026-08-05](https://www.reddit.com/r/walmart/comments/1vfu8iv/) |
| workplace accommodations | accommodation | 12 | 9 | 8.204 | 11.423 | 2026-10-13 | [2026-09-28](https://www.reddit.com/r/walmart/comments/1wssjnd/) |
| management retaliation | retaliation | 11 | 11 | 17.036 | 20.114 | 2026-10-05 | [2026-07-31](https://www.reddit.com/r/walmart/comments/1vbds3u/) |
| workplace safety | safety | 12 | 12 | 17.088 | 21.562 | 2026-10-11 | [2026-09-29](https://www.reddit.com/r/walmart/comments/1wt01a7/) |
| employee termination | termination | 10 | 10 | 14.761 | 19.233 | 2026-10-06 | [2026-10-06](https://www.reddit.com/r/walmart/comments/1wzg888/) |

Received counts normalized submissions from the independent [PullPush index](https://api.pullpush.io/). Shown counts matching links rendered in the community section, including expandable results. Other sources, preloaded examples and cached records were excluded. Each URL was checked against its rendered anchor. The example column links to one topical record per query. The retaliation example is the second ranked live result, selected for its management context. These links are anecdotal references. The check did not probe the original posts for continuing availability or verify any individual account.

- 81 records received, 78 shown and 70 distinct post IDs across topics. No repeated ID within any single result. A single post can relate to several topics.
- 74 results with excerpts and 4 with title and link only. No full-thread or comment retrieval. UTC publication dates come from the index. Index retrieval took place between 21:56:17 and 21:58:38 UTC. The newest returned post was dated 2026-10-13. Newer posts may be missing.
- Median provider time 17.036 seconds. Median end-to-end time 20.114 seconds with a range of 11.423 to 47.922 seconds. End-to-end includes click, HTTPS transport, retrieval, local ranking and response parsing. Timing ends before the final visual checks.
- **CACHED VERIFIED** in mobile WebKit. Repeating the attendance request returned all 12 identical post IDs in 3.458 seconds with zero external lookup time. Each run passed the width check, with no browser errors or browser requests to third-party sites.
- **Earlier failures** on the same day. A first run using a 22-second provider timeout and up to 20 records succeeded for 1 of seven. The other six returned an unavailable-provider state. We raised the isolated read timeout to 45 seconds, reduced the batch size to 12 and shortened the reviewed terms for attendance and Sedgwick. The comparison changes several factors, including when the remote index was queried. It cannot establish a single cause or guarantee future uptime.

## Reproduce the method

Use the deployed or independently installed application. Open Research with the default perspectives and hybrid ranking, enter each local question and first search locally. Expand the external controls. Select the Reddit index and r/walmart. Check and edit the public terms shown in the table before explicitly sending. Keep the local filters at their defaults. Wait at least ten seconds between outbound calls and respect any provider cooldown. Compare provider diagnostics with the unique live community links and their publication dates. Repeating a public lookup during the next five minutes can produce cached results. Network conditions and post availability change.

Only the reviewed words and community are user-supplied parameters to this provider. The browser does not fetch third-party material. A user who opens a discussion contacts its destination. No original excerpts, authors, private queries or invitation values are included here. These measurements establish discovery and UI behavior. They are separate from the labeled offline retrieval evaluation. There is no relevance gold set for the open web.
