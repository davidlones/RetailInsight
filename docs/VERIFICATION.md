# Release verification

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
