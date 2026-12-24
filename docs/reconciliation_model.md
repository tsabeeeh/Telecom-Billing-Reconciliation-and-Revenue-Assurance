# Reconciliation model (documented assumptions behind the synthetic data)

## What is being reconciled
Two systems, one month:

- **Mediation / rating** produces one `rated_cdr` per chargeable event, with quantity, unit rate and
  the amount it believes it billed.
- **Billing** produces `invoice_line` rows, each pointing at the CDR it charged for.

Revenue assurance asks one question: does the money on the invoice equal the money the rating engine
says was earned? Everything else is the exception report.

## Volume
42,000 rated CDRs and 41,902 invoice lines for November 2026, invoiced 2 Dec 2026. Four services:
Voice 55%, Data 32%, SMS 8%, VAS 5%.

## Seeded discrepancies
| Issue | Rate | What it means commercially |
|---|---|---|
| Rated, never invoiced | 0.45% | pure leakage: the usage happened, the bill does not contain it |
| Amount mismatch | 0.35% | billed at 62%, 75%, 118% or 131% of the rated amount - leakage when under, over-billing when over |
| Duplicate invoice line | 0.20% | the same CDR billed twice: over-billing and a complaint waiting to happen |
| Phantom invoice line | 0.10% | a line with no rated CDR behind it: over-billing, or a rating feed that never landed |
| Rounding inside tolerance | 0.15% | matched, but flagged so the tolerance rule is visible in the numbers |

512 seeded issues in total. `data/raw/seeded_issues.csv` is the answer key: the reconciliation is
built from the two operational extracts only, then checked against the key.

## Tolerance rule
Per service, in `services.csv`: Voice 0.01, Data 0.05, SMS 0.01, VAS 0.01. A difference inside
tolerance is **matched**, not an exception - otherwise rounding noise buries the real leakage.

## Tie-out identity
```
invoiced_total - rated_total = over_billing_total - leakage_total
```
If that identity does not hold, the reconciliation is wrong. The pipeline asserts it on every run and
prints the residual, so a broken join cannot pass silently.

## What this is not
Not a model of any real mediation or billing system. It has no rating re-runs, no credit notes, no
tax lines and no inter-operator settlement - each of which would be its own reconciliation.
