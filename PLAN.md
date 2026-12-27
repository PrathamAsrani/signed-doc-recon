# Plan

## Now: the prototype
PDF, email and mailbox in, checked in the background; a notification and a dashboard out; an orders CSV at the end. 30 synthetic cases, scored locally, in LangSmith and in Harbor.

**Done when** the Claude reader has zero wrong automatic matches in three runs in a row.

## Next: a pilot with one merchant
| Step | Why | Done when |
|---|---|---|
| Label 200 real documents | Synthetic cases only show the method | Two people agree on every label |
| Learn from `manually_reconciled` records | Payrails already stores what people decided by hand | Those records are eval cases |
| Shadow mode: decide, but match nothing | Real evidence at no risk | 4 weeks with zero wrong automatic matches |
| Upload the CSV through the FileUpload API | Closes the loop with Payrails | A file reaches status `Completed` |
| Read scans | Many signed documents are photos or scans | Quotes can be checked on OCR text |

## Later: part of the product
- The answer on the payout screen, before a payout is sent.
- Supplier bank details checked against a trusted list.
- Signed documents as a fourth reconciliation source, next to `acquirer`, `provider` and `order`.
- Automatic matching switched on per merchant and per reason, each after enough reviewed cases, with a sample still checked by a person.
- Payments without a reference: rank likely documents, and let a person confirm.
- FX differences, using the rate in the settlement data.
- Verified e-signatures (DocuSign, eIDAS certificates) instead of signature text.
- The same document as evidence in a chargeback.

## Not planned
- Letting the model decide a match or change an amount.
- More mailbox or ERP connectors before a pilot asks for one.

## Questions for Payrails
1. How often is a discrepancy explained by a document the platform never sees?
2. Which documents do merchants send your team today, and how?
3. What does one manual reconciliation cost, in minutes?
4. Where must customer documents be processed and stored?
