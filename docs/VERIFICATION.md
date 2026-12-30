# Release verification

## Version 2.1.1 on 2026-12-30

- 27 offline unit and service tests, a separate owner and viewer process check, and 24 browser checkpoints passed. The hosted application preserved the existing viewer session across the upgrade. Both mobile Chromium and WebKit reopened invitations and exercised context, editable drafts, direct contact links, evidence disclosure, Research and logout. These are browser emulations. Manual device and assistive technology testing remains separate.
- The 66 original guided test questions still found the intended source within the first five. The separate generic Research ranker found 50 of 66 on the 74-record reproducible base corpus, with MRR@5 of 0.6230 and nDCG@5 of 0.6569.
- A read-only run on a 114-record deployment index with local Nomic embeddings, 40 additional CPSC feed entries and the same labels found 56 of 66, with MRR@5 of 0.6621, nDCG@5 of 0.7093, median time of 168.31 ms and 95th percentile of 347.91 ms. The two configurations have different corpora. The difference does not isolate the effect of the embedding model. Ten labels were missed in this run, including a retaliation item and an employer contact.
- The [separate hosted index run](COMMUNITY.md) reports all seven live community searches, earlier timeouts and a cached repeat. No workplace request, email, payment or employer transaction was submitted.

## Version 2.1.0 on 2026-12-30

- The standalone release passed 26 unit and service tests, the owner/viewer process test and 24 browser checkpoints. Chromium and WebKit exercised mobile invitations, same-tab recovery, Research and preservation of edited drafts. The full workflow also covered journal encryption, import failure, historical lookup, proposal rollback and synthetic providers.
- The previous active invitation and an existing session survived the upgrade. Separate authenticated mobile browser checks exercised session reopening, tab switching, reload, topic search and return. No physical device was attached for this release check.
- Guided Ask retrieved the designated reference in 66 of 66 top-five results, 58 at rank one. Run [the documented commands](INSTALL.md) with live adapters disabled.
- Generic Research using the same labels on the 74-record local snapshot retrieved 50 of 66 in the first five and 35 at rank one. MRR@5 was 0.6230, nDCG@5 was 0.6569, median query time was 11.89 ms and p95 was 16.66 ms. With a local Nomic model and 40 extra CPSC feed records, the result was 56 of 66, 35 at rank one, 0.6621 MRR@5, 0.7093 nDCG@5, 125.66 ms median and 182.06 ms p95. The two runs used different corpora. The difference cannot be attributed to embeddings alone.
- Examples of misses include selecting F18 when F08 was expected and F05 when W04 was expected. Coverage, attorney review and eligibility remain independent of these metrics. The [engine evaluation](https://github.com/davidlones/SOL-SemanticSearch/blob/v1.0.0/docs/EVALUATION.md) uses a separate 30-question fixture.
- Of 44 enabled source destinations in a bounded HTTP recheck, 32 returned 200 and four returned 403. Eight were deferred after same-host access denials. HTTP status alone does not validate a source's current substance. [Research provenance](RESEARCH.md) covers time-limited snippets and optional feeds.

## Version 2.0.1 historical baseline

The maintainer exercised version 2.0.1 on Ubuntu 22.04, CPython 3.10.12 and SQLite with FTS5. The [installation guide](INSTALL.md) gives the commands. Use a new state directory so your own changes cannot skew ranking. Browser checks use fictional records and never complete a phone call, leave filing, employer transaction or community post.

| Check | Result | Scope |
| --- | --- | --- |
| Dependency isolation | Passed | New virtual environments, hash-pinned runtime and development dependencies, package consistency and wheel installation |
| Unit and service tests | 22 passed | Workplace routing, dates, versioned chunks, employer boundaries, models unavailable, ingestion, role checks, proposal lifecycle, private collections, grant rotation, expiry and owner ticket reuse |
| Standalone smoke test | Passed | New database, separately launched process, single-use owner access file, viewer session, editable request and active-session revocation |
| Browser checks | 22 checkpoints passed across two engines | Chromium and WebKit at 390 × 844, with extra layout checks at 768 and 1290 pixels. The longer workflow suite runs in Chromium. |
| Accessibility review | No automatic violations in four sampled views | axe-core 4.11.0, Chromium, question and caregiving answer in light and dark mode. The contrast rule needed manual review. See [accessibility](ACCESSIBILITY.md). |
| Source snapshot | 66 distinct records, 44 enabled | All enabled summary digests matched their local UTF-8 text. A digest check does not validate current policy. |

The browser tests cover same-tab invitation reopening, short-address recovery, bad link rejection, interrupted session retry, profile changes, follow-up and draft comparison, inspector disclosure, inventory suggestions, produce, product and recall lookups. The longer run also creates a local journal, verifies that a fictional marker is absent from network bodies and ciphertext, reloads, restores and deletes records, rejects damaged imports, approves and reverts a contribution and installs a synthetic retailer.

## Retrieval regression

These measurements used workflow and keyword retrieval with models disabled. The two author-written suites cover different phrasings. Each case names one reference in advance. The test measures the designated source's rank among distinct references.

| Suite | Questions | First result | Within five | Median search time |
| --- | ---: | ---: | ---: | ---: |
| [Core](../tests/benchmark.py) | 36 | 33 | 36 | 1 ms |
| [Alternative wording](../tests/holdout.py) | 30 | 25 | 30 | 1 ms |
| Combined | 66 | 58 | 66 | — |

Times are rounded server-side search durations on the test host. They exclude the browser and transport. No model latency was measured for this offline baseline.

Eight questions ranked another reference first. The following table identifies the expected and returned IDs so reviewers can reproduce them against the [source table](SOURCES.md).

| Suite | Expected → first result |
| --- | --- |
| Core | F01 → F04, F06 → F07, W02 → W04 |
| Alternative wording | F05 → F19, F04 → F01, S03 → S02, F09 → F18, C01 → T07 |

A legal entitlement query can rank a family-care explanation above the statute. A missing-pay contact query can rank state wage guidance ahead of the desired phone directory. These are useful review cases. Top-five inclusion does not establish correct legal interpretation, approval or completeness. Different models and edited sources can change the order.

## Review boundaries

No physical handset, emergency response, employer service, third-party community integration, legal opinion, or independent accessibility certification is attested by these checks. The test suite verifies a controlled application and selected examples. External reviewers should use synthetic cases, check the source text independently and report discrepancies without personal details.
