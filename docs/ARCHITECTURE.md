# How the application works

An associate can ask a question without using workplace terminology. For example, “My manager wants me to use a cardboard crusher with a faulty guard” reaches the equipment pathway. Only the worker decides whether to copy, edit or deliver a request.

| Boundary | Responsibilities | Files |
| --- | --- | --- |
| Browser | Forms, tab-only conversation, accessible evidence inspector, draft comparison and optional encrypted journal | [UI](../retail_insight/static/app.js), [journal](../retail_insight/static/journal.js) |
| Session | Grant exchange, distinct tab and cookie credentials, expiry, role checks, request limits | [Bootstrap](../retail_insight/static/boot.js), [access](../retail_insight/access.py), [HTTP](../retail_insight/server.py) |
| Service | Typed operations with minimum roles, shared by HTTP and CLI | [Registry](../retail_insight/api.py), [CLI](../retail_insight/__main__.py), [OpenAPI](openapi.json) |
| Assistance | Event patterns, clarifying questions, calendar and relationship facts, reference-backed actions | [Workflows](../retail_insight/labor.py), [conversation](../retail_insight/conversation.py), [contacts](../retail_insight/directory.py) |
| Retrieval | Scope filters, historical review, FTS5, optional local vectors and evidence assembly | [Retrieval](../retail_insight/knowledge.py), [models](../retail_insight/models.py) |
| Persistence | Approval, immutable versions, chunks, vectors, invitations and isolated collections | [Schema](../retail_insight/schema.sql), [storage](../retail_insight/storage.py), [research](../retail_insight/research.py) |
| Integrations | Synthetic workers and store, historical products and recalls, optional community query | [Adapters](../retail_insight/providers.py), [catalog](../retail_insight/inventory.py) |

## Request lifecycle

1. The owner opens a one-use ticket and can create role-specific grants. A grant unlocks an isolated browser session. A second tab gets its own session when it opens an invitation.
2. A worker’s message goes to an operation in the typed registry. Submitted parameters are validated and roles checked on the server. Every path in the schema is relative to the configured application base. The cookie name in the contract uses `<tab>` as a placeholder for a per-session suffix. The schema is a technical reference for the local operations.
3. An `ask` request carries the latest question and optionally earlier turns deliberately supplied by that tab. The date is a local calendar date separate from historical retrieval’s `as_of`. Try this JSON with `python -m retail_insight call ask` in the [installed checkout](INSTALL.md).

```json
{
  "prior": [
    {"text": "I need tomorrow off to help my dad after surgery.", "day": "2027-02-10"}
  ],
  "question": "I start at 9 am. Just one shift.",
  "local_date": "2027-02-10",
  "employer": "Walmart",
  "jurisdiction": "US"
}
```

4. A deterministic workflow creates the suggested wording. The UI keeps manual edits separate from the new suggestion and offers a comparison. Phone and link actions come from curated records and fixed application code. The optional language model can select a passage by ID and suggest a question. It cannot change a draft, submit a request or invoke operations.
5. The client displays the worker’s account, guidance, editable draft and named sources separately. Scores, estimated tokens and the evidence payload are in **Inspect evidence**. The CLI exposes the same fields for auditing.

## Extension points and limits

- Add a retailer using its own employer-scoped records, approved provider capabilities and public contact sources. Verify the alternate employer sees no Walmart actions. Shared jurisdictional guidance remains available. The included Maple Market example is fictional.
- A provider declaration supports scopes, data classification, credential references, a field map, rate and timeout metadata. Only the synthetic adapter runs for enterprise features. A pending adapter cannot be enabled. A trusted developer must install actual request handling and enforce authorization, scopes, rates and timeouts. Never add API secrets to mapped data.
- Research proposals never execute code. Preview a source without activating it, request review and explicitly approve a reviewed proposal. Rollback creates another revision. Third-party claims must stay distinct from legislation, agency guidance and employer statements.
- This is a single-host, modest-concurrency implementation. Rate limiting is process-local. SQLite, an optional indexing thread and loopback HTTP are sufficient for review. Public multi-tenant operation requires separate operational, identity, privacy and load review.
