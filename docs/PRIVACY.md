# Privacy and security architecture

Use fictional examples for review. A deployment operator controls the server, software and model configuration. Use a trusted instance, a dedicated origin, a private browser profile and a device with a screen lock. Avoid names, identification numbers, medical details, customer records and confidential employer material.

## Where information goes

| Information | Storage and disclosure |
| --- | --- |
| Questions and replies | The open document keeps the active conversation in memory. Each reply sends earlier user messages in that conversation to this application server. The app has no conversation table. Optional loopback model processes can receive the query or assembled evidence. Infrastructure operators may have their own logging. |
| Edited requests | The editable text stays in the page. A follow-up sends message text, excluding the edited draft. Copy and Save deliberately move text to the system clipboard or a file. These may be synced by your device. |
| Session | The invitation travels in a URL fragment. The browser removes it from the address, then exchanges it in a same-origin POST. Session ID and CSRF data use tab storage, paired with an HttpOnly, SameSite Strict cookie. HTTPS uses Secure cookies. A new session requires a full invitation or an owner ticket. |
| Preferences | Theme, employer, scope, text size and optional model preference use local storage. A shared profile can reveal these preferences. |
| Journal | Encrypted local storage on the browser origin. No journal ingestion into search, analytics, proposals or model calls. Plaintext is available to the page while unlocked. |
| Research workspace | A separate server-side collection. Guest drafts expire within eight hours and logout removes the collection. Member drafts belong to the grant. Everyone with the same member invitation can see that collection. Do not put personal records here. |
| Contributions | Submissions, review comments, revisions, provenance and audit history persist on the server. Administrative approval can make material available to all users. |
| External links | Selecting a telephone number opens the device dialer. Selecting a source opens that site, which receives a normal visit. No automatic complaints, calls, texts, employer transactions or leave submissions occur. |

Closing a tab or choosing **New question** clears the active conversation. A reload also clears it. **Lock & close** ends the session when the server is reachable. If connectivity is interrupted, local closure alone cannot guarantee server logout. A shared invitation can be reused until it expires or the owner revokes it. Never post one publicly.

## Access and isolation

The HTTP server checks Host and Origin, rejects cross-site requests, validates JSON schemas, checks session credentials and enforces the minimum role for every operation. The [operation catalog](openapi.json) declares `x-minimum-role`. Owner tickets are one-use, short-lived and distinct from viewer grants. The server checks the current grant revision, enabled state and expiry on protected calls. Revoking or rotating a grant invalidates its sessions.

The owner controls grants and local model settings. Administrators manage approved content and provider declarations. Reviewers comment on and evaluate proposals. Contributors can submit work for review. Workspace users have persistent grant-scoped collections. Viewers have temporary collections. Roles are hierarchical. The review workflow records decisions. It does not verify independent identities. Use distinct people and invitations for independent review.

The SQLite store includes bearer invitations in recoverable form so the owner can copy them. It also contains session digests, grant labels, settings and research records. Protect the database, WAL, backups, process environment and host account. A person with local operator access can create owner sessions. The server backup command creates a plaintext SQLite copy. See [restore precautions](INSTALL.md).

## Journal boundaries

The browser derives an AES-256-GCM key from the passphrase using Web Crypto PBKDF2-SHA-256 with 600,000 iterations and a random 16-byte salt. Each encryption uses a new random 12-byte IV. Automatic locking follows three minutes of inactivity, leaving the journal, hiding the page or relevant storage changes. The app provides an encrypted backup and a separate, explicit plaintext export. The service cannot reset a forgotten passphrase.

All invitations on the same origin and browser profile share the encrypted journal slot. Access expiry or site-data deletion can make data inaccessible. Keep an encrypted backup offline. Test recovery using fictional entries before relying on the journal. Local encryption cannot protect an unlocked browser, compromised device or malicious application update. Printing and plaintext downloads leave the journal boundary. Deleting local storage does not erase exports, caches or backups elsewhere.

## External access

Local models are disabled until configured. Network access for source comparison is limited to directly reviewed registry URLs with public destinations, validated TLS, no redirects and bounded reads. The app treats documents as untrusted data, renders text with escaping and keeps uploaded material separate from approved knowledge. PDF and image conversion require a constrained subprocess. Never relax the sandbox to make a document open.

Enterprise operations use synthetic data. Direct Reddit API lookup requires the operator’s approved OAuth configuration, a separate search and explicit user consent. The search terms then go to Reddit. No workplace question or journal entry is automatically forwarded. Leave the Reddit API configuration unset for local review. This repository includes no tracking scripts or third-party analytics.

## Reviewing and reporting issues

Inspect network activity with fictional questions only. During journal entry, no record contents should leave the browser. Check that revoked sessions fail on their next protected request. Check that public and unauthenticated requests cannot retrieve the shell. Report suspected security or privacy issues privately to the maintainer. Exclude live links, recordings, personal details and tokens from public issue reports.

## Research boundary in 2.1.1

[Research](RESEARCH.md) offers local retrieval, interactive browser links and optional public providers. Search terms, history supplied as context and temporary imports are visible to the application host. The journal stays in the browser. For external search, review the allowlisted topic preview, selected domain and provider before confirming. The provider receives those public terms and network metadata. Public results may be cached in process for five minutes. The separate direct Reddit integration still requires operator authorization. Never put personal information in an approved search or share private exports. Downloaded JSON and Markdown are plaintext. Local model execution occurs on the application host.

The separate PullPush option searches an independent index via the server. Only confirmed topic words and one selected community go to that provider. The browser does not fetch Reddit posts, images or trackers. Opening an original link contacts its destination. The external provider can see the public request, server address and time. Public results may still contain personal information. The host reuses public result rows and model-specific passage vectors in memory for up to five minutes. Expired entries are pruned on subsequent access. The transient index is discarded after search. No journal entries or private drafts are added. Use local search alone when handling sensitive circumstances.
