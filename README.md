# Retail Insight

**A retail worker’s assistant** · [Release 2.1.1](https://github.com/davidlones/RetailInsight/releases/tag/v2.1.1)

Retail Insight helps an associate describe a problem, find the relevant references and prepare an editable request. It can also find a produce code, search a simulated store, compare policy versions and keep an encrypted journal on the device.

**Retail Insight is independent of Walmart and all other employers.** No employer sponsors, endorses, administers or operates this project. Names identify the organizations discussed in public sources. The app has no access to employer records. It does not decide eligibility, grant leave, resolve discipline or submit a request.

[Research](docs/RESEARCH.md) can search public Reddit discussion references through an independent index. Review the public words and community before sending. See the [seven-topic measurements](docs/COMMUNITY.md) for response times, dated links and coverage limits.

## Start locally

The reference environment is Linux with CPython 3.10, SQLite 3.35 or newer with FTS5, and a current browser. No account, model download or API key is needed. From a terminal on the computer where you want to use the app, run

```bash
git clone --branch v2.1.1 https://github.com/davidlones/RetailInsight.git
cd RetailInsight
python3.10 -m venv .venv
. .venv/bin/activate
python -m pip install --require-hashes --only-binary=:all: -r requirements.lock
python -m retail_insight standalone
```

The server listens on loopback. Your browser opens with a one-use owner ticket. Choose **Launch** on the viewer card for the associate experience. Keep the original owner tab private. In the worker tab, select **Ask** and try “I need tomorrow off to care for my dad after surgery.” Follow up with “My shift starts at 8 am. One day.” Compare your draft with the cited references. You control what gets copied or saved. The dialer and external links open only when selected.

Stop the process with Ctrl+C. Restarting keeps your local database. Use the [installation guide](docs/INSTALL.md) for headless access, dedicated state, optional PDF/OCR dependencies, testing, model setup, manually operated hosting and recovery.

## What works without configuration

| Area | Included |
| --- | --- |
| Workplace assistance | Descriptive routing, next steps, employer-specific links, conversational replies and editable drafts |
| Evidence | 66 source records, 44 reviewed summaries, exact identifiers, FTS5, date and scope filters, revisions and a collapsible inspector |
| Research | [Semantic Search](docs/RESEARCH.md), side-by-side perspectives, local follow-ups, consent-based public search and result exports |
| Technical review | Python CLI, [54 operation contracts](docs/openapi.json), contribution review, isolated context preview, approval and rollback |
| Personal journal | Local encrypted records, auto-lock, encrypted backup and restore, explicit plaintext export |
| Product lookup | 19 produce codes, 120 synthetic items, a small USDA sample and a historical CPSC recall snapshot |
| Provider demonstrations | Simulated worker services. Community citations link to public material. Direct API use requires authorization |

The starter corpus focuses on US federal sources and selected Texas resources. Coverage is incomplete. A historical publication cannot confirm current internal policy. Check the original source, your location, deadlines and applicable rules. Empty recall results do not establish product safety. For an immediate danger, use local emergency services.

## Review the implementation

- [Architecture, API and extension boundaries](docs/ARCHITECTURE.md)
- [Retrieval, ranking and evaluation](docs/RETRIEVAL.md)
- [Source provenance](docs/PROVENANCE.md) and [per-source availability](docs/SOURCES.md)
- [Privacy, security and limitations](docs/PRIVACY.md)
- [Accessibility checks and manual review](docs/ACCESSIBILITY.md)
- [Verification and regression results](docs/VERIFICATION.md)
- [Release changes](CHANGELOG.md)

The public tree contains the standalone application and fictional tests. It contains no hosted demonstration access, production state, site-specific adapters or operational history. For feedback, use a synthetic example and the release version. Keep incidents, credentials, screenshots of real cases and journal exports out of public issues.

**Licensing remains undecided.** No software license has been selected for this release. Third-party references, data and dependencies retain their own terms.
