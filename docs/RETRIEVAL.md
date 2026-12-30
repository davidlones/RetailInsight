# Retrieval methodology

The ranking orders references. It cannot decide an individual case. The system separates workflow selection from ranking and keeps evidence inspection available even with no model.

## From message to evidence

1. **Conversation.** The browser supplies up to twelve previous user turns, each with an optional local calendar day. The current message and earlier messages together are limited to 3,000 UTF-8 bytes. The original pathway stays in focus when a worker answers a clarifying question. Immediate hazards can take precedence. A relative date remains anchored to the turn that introduced it. Specific phrases supply shift time, relationship and frequency. The wording is editable because ambiguous references, corrections and unusual schedules can be misread.
2. **Routing.** [Pathways](../retail_insight/labor.py) match descriptions of events. The first three matches seed an ordered list of reference IDs. Some terms refine this order, including wage discussions, reporting contacts, intermittent leave, chemical information and state-specific questions. Safety instructions remain available when a relevant reference is missing. The UI identifies gaps in reviewed evidence.
3. **Scope.** Select one eligible revision per source. Honor employer and jurisdiction, authority filters, approval, enabled state, withdrawals, exclusion conditions, expiry and inclusive effective dates. Undated records are excluded from non-current historical queries. A later administrative withdrawal takes precedence. An isolated candidate may participate in preview only.
4. **Indexing.** Split each approved record into passages of up to 900 characters at 840-character intervals. Store each version and sequence number separately. FTS5 uses Porter stemming and Unicode tokenization over title, identifier, keywords and passage. The optional embedding key combines the model identifier and the SHA-256 of title, activation text and passage. Unchanged content can reuse vectors. The enabled revision and scope are checked again at retrieval.
5. **Candidates.** Query up to 30 filtered terms with OR and read up to 500 ranked FTS rows. Use cosine similarity when compatible vectors are available. For ordinary queries, possible signals include exact IDs or titles, whole keywords, workflow seeds, lexical matches and cosine scores of at least 0.59. A configured semantic activation condition can fire from 0.54. When a pathway matches, the candidate gate favors its seeds, exact matches, semantic triggers, contributions and the preview. See [the executable ranking function](../retail_insight/knowledge.py) for details.
6. **Ranking.** Combine the following contributions. Ranks and seed positions start at zero. These are heuristics and do not represent probabilities.

| Signal | Added weight |
| --- | --- |
| Exact source ID or complete title | 5 |
| Workflow seed at position i | 2 / (1 + 0.2 × i) |
| Keyword activation | 0.42 |
| Configured semantic activation | 0.32 |
| Lexical rank r | 3 / (16 + r) |
| Positive semantic rank r | 3 / (16 + r) |
| Record priority | priority / 600 |

7. **Evidence.** Keep the best passage per source, up to five sources. Assemble scoped summaries and passages in order within an estimated token budget. The estimate uses UTF-8 bytes divided by three, rounded up. A summary can be truncated to its record budget. Inspector fields identify omitted passages, scores, authority, reasons for exclusion and the actual serialized evidence. Ranking and token estimates cannot establish legal applicability.
8. **Optional inference.** An opt-in local model receives only the assembled evidence for the current request. The server validates the chosen reference ID against supplied passages and returns the reviewed text from that selection. It ignores model-generated answer text and treats the separate question as untrusted display text. No tool invocation is available. Missing or incompatible models leave deterministic search and drafting usable.

## Measuring changes

Run the [two evaluation sets](VERIFICATION.md) with a fresh database. Each question has one designated expected source. A hit means that ID is present in the returned top five. A first-place hit requires rank one. Both suites use the Texas-plus-federal profile. Read the actual order when changing the seed lists. A related but different first result may still be useful.

Results are small-sample regression checks on authored examples. They do not measure the percentage of correct legal answers or real-world generalization. Compare multiple phrasings, unexpected workplace terminology, employer exclusions and counterexamples. Use **Context Manager** to compare a draft against current results without publishing it.
