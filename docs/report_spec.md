# Report specification - revenue assurance reconciliation

## Model
`FactRatedCdr` (one row per chargeable event) and `FactInvoiceLine` (one row per invoice line), joined
by `cdr_id` in a FULL OUTER JOIN. `DimService` carries the per-service tolerance, `DimExceptionType`
carries the direction (Leakage / Over-billing / Matched), `DimDate` carries the usage week for aging.
One view, `vw_Reconciliation`, classifies every CDR; every report reads that view, so the exception
report and the control totals cannot disagree.

## Page 1 - Control totals
- Waterfall: rated -> leakage -> over-billing -> invoiced.
- Cards: rated revenue, invoiced revenue, difference, leakage rate, over-billing, tie-out residual.
- A status indicator on the residual: anything other than 0.00 is a defect in the reconciliation, not
  a finding, and stops publication.

## Page 2 - Exception report
- Table by exception type: records, absolute value, net value, direction, with drill-through to the
  CDR-level rows.
- Bar: exceptions by service, split leakage and over-billing.
- Matrix: service x exception type.

## Page 3 - Aging and follow-up
- Stacked column: exception value by usage week, leakage vs over-billing.
- Table: top 20 exceptions by absolute value with subscriber and event date, for the follow-up list.

## Operational use
A monthly control, not a dashboard people browse: it runs after the invoice run, the analyst works the
exception list, and the tie-out residual is the first thing checked. A non-zero residual stops the
process.
