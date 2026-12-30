# Source provenance

The [registry](../retail_insight/data/sources.json) records the URL, publisher, authority, jurisdiction, employer, review status, tags, time of access, verification method and reuse notes for each reference. See the [source-by-source report](SOURCES.md) for delivery status and review decisions.

This snapshot has 66 candidates. Of 44 enabled summaries, 30 were checked by direct retrieval and 14 through an official page viewed separately. Two enabled publications are explicitly historical. The remaining 22 candidates are restricted or link-only. A failed HTTP probe can coexist with a separately reviewed summary. An unknown date stays unknown. An available webpage alone is insufficient for trust.

| Data | Origin and limitations |
| --- | --- |
| Workplace references | Five legislation records, four regulations, 24 agency records, seven employer publications and four further references. Summaries are short editorial paraphrases. The registry records both official links and material that could not be enabled. |
| Absence actions | The [US employer directory](https://www.walmartethics.com/content/walmartethics/en_us/contact-us/global-helpline-numbers.html) supports the attendance number under W04. [OneWalmart leave](https://one.walmart.com/LOA) is an employer sign-in destination only. The [Department of Labor family care guide](https://www.dol.gov/agencies/whd/fact-sheets/28p-taking-leave-when-you-or-family-has-health-condition) is separate agency guidance. No authenticated employer content is included. |
| Produce codes | [Directory](../retail_insight/directory.py) maps each code to R09 or R11. Check size, variety and store-specific practices. |
| Synthetic inventory | [Catalog generator](../retail_insight/inventory.py) produces 120 examples across ten departments. Store locations, quantities, identifiers and prices are fictional. |
| Product examples | [USDA sample](../retail_insight/data/products.json) contains 60 FoodData Central results with source URLs and response digests by query. The file identifies the data terms. Product data cannot establish store inventory. |
| Recall examples | [CPSC snapshot](../retail_insight/data/recalls.json) holds 25 notices in a January 2025 query window, with publisher links and a response digest. Consult the [current recalls database](https://www.cpsc.gov/Recalls) for current notices. Absence from the sample cannot establish safety. |

`origin_sha256` identifies source bytes when a direct capture was available. `content_hash` identifies a summary’s UTF-8 bytes. A hash can detect a mismatch with the captured version. It cannot independently verify the accuracy, completeness or applicability of that version. Source texts and private employer manuals are not redistributed. Terms recorded for an individual reference do not select a software license for this repository.

## Updating evidence

1. Check the publisher and current use conditions. Record changed URLs and dates explicitly. Leave login-only or uncertain material disabled until appropriate review.
2. Authorized reviewers can run a read-only comparison for a directly reviewed catalog URL. Allowed destinations are fixed, redirects refused and response size bounded. A change requires a separate review.
3. Create a research copy or proposal with attribution. Keep personal facts and unrelated employee details out of this workspace. Preview a relevant question, check exclusions, compare revisions and submit for review.
4. An administrator approves reviewed material or rejects it with an explanation. Test retrieval across employer and date boundaries. Retain old versions and supersede them by revision when necessary.

Initialization seeds missing IDs. Editing the bundled JSON does not overwrite an existing database revision.
