# Metric dictionary

| Metric | Definition | Formula | Caveat |
|---|---|---|---|
| Rated revenue | What mediation/rating says was earned | `SUM(FactRatedCdr.amount)` | The denominator for every leakage rate |
| Invoiced revenue | What billing actually charged | `SUM(FactInvoiceLine.amount)` | Includes lines with no rated CDR behind them |
| Difference | Invoiced minus rated | `invoiced - rated` | Negative means the operator under-billed the month |
| Leakage | Rated usage that never reached the bill, plus under-billing | `SUM(-amount_delta WHERE amount_delta < 0)` | An over-billed rate mismatch is not leakage, it is over-billing |
| Over-billing | Invoiced above the rated amount, duplicates, phantom lines | `SUM(amount_delta WHERE amount_delta > 0)` | Commercially worse than leakage: it is a complaint and a credit note |
| Leakage rate | Leakage / rated revenue, per service | `leakage_value / service_rated_revenue` | Per service: a blended rate hides a Data leak behind small services |
| Tolerance | Allowed rounding difference per service | `services.csv: tolerance_amount` | Inside tolerance = matched; changing it changes the exception count, not the money |
| Tie-out residual | `difference - (over_billing - leakage)` | must be 0.00 | The integrity check: non-zero means the reconciliation is wrong |
| Detection recall | Seeded issues the rules caught | `caught / seeded` against the answer key | The reconciliation never reads `seeded_issues.csv`; the check joins it afterwards |
