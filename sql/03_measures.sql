/* Reconciliation views. The classification is one view so the exception report, the leakage KPI and
   the control totals cannot disagree. */
USE BI_RevAssure;
GO
CREATE OR ALTER VIEW dbo.vw_Reconciliation AS
WITH inv AS (
    SELECT cdr_id, COUNT(*) AS invoice_lines, SUM(amount) AS invoiced_amount,
           MAX(invoice_date) AS invoice_date, MIN(service_key) AS service_key
    FROM dbo.FactInvoiceLine GROUP BY cdr_id
), joined AS (
    SELECT COALESCE(r.cdr_id, i.cdr_id) AS cdr_id,
           r.amount AS rated_amount, i.invoiced_amount, i.invoice_lines, i.invoice_date,
           COALESCE(r.service_key, i.service_key) AS service_key,
           r.date_key,
           COALESCE(s.tolerance_amount, 0) AS tolerance_amount
    FROM dbo.FactRatedCdr r
    FULL OUTER JOIN inv i ON i.cdr_id = r.cdr_id
    LEFT JOIN dbo.DimService s ON s.service_key = COALESCE(r.service_key, i.service_key)
)
SELECT cdr_id, service_key, date_key, rated_amount, invoiced_amount, invoice_lines, invoice_date,
       tolerance_amount,
       CASE
         WHEN rated_amount IS NULL THEN 'Invoiced without rated CDR'
         WHEN invoiced_amount IS NULL THEN 'Missing invoice line'
         WHEN invoice_lines > 1 THEN 'Duplicate invoice line'
         WHEN ABS(invoiced_amount - rated_amount) <= tolerance_amount
              AND ABS(invoiced_amount - rated_amount) > 0 THEN 'Matched - rounding'
         WHEN ABS(invoiced_amount - rated_amount) <= tolerance_amount THEN 'Matched'
         WHEN invoiced_amount < rated_amount THEN 'Under-billed amount'
         ELSE 'Over-billed amount'
       END AS exception_type,
       ISNULL(invoiced_amount, 0) - ISNULL(rated_amount, 0) AS amount_delta
FROM joined;
GO
/* Control totals: the identity invoiced - rated = over-billing - leakage must hold. */
CREATE OR ALTER VIEW dbo.vw_ControlTotals AS
SELECT (SELECT SUM(amount) FROM dbo.FactRatedCdr) AS rated_total,
       (SELECT SUM(amount) FROM dbo.FactInvoiceLine) AS invoiced_total,
       (SELECT SUM(amount) FROM dbo.FactInvoiceLine) - (SELECT SUM(amount) FROM dbo.FactRatedCdr) AS difference,
       SUM(CASE WHEN amount_delta > 0 THEN amount_delta ELSE 0 END) AS over_billing_total,
       SUM(CASE WHEN amount_delta < 0 THEN -amount_delta ELSE 0 END) AS leakage_total,
       CAST(100.0 * SUM(CASE WHEN amount_delta < 0 THEN -amount_delta ELSE 0 END)
            / (SELECT SUM(amount) FROM dbo.FactRatedCdr) AS DECIMAL(8,4)) AS leakage_rate_pct
FROM dbo.vw_Reconciliation;
GO
CREATE OR ALTER VIEW dbo.vw_ExceptionSummary AS
SELECT r.exception_type, t.direction, COUNT(*) AS records,
       CAST(SUM(ABS(r.amount_delta)) AS DECIMAL(14,2)) AS abs_value,
       CAST(SUM(r.amount_delta) AS DECIMAL(14,2)) AS net_value
FROM dbo.vw_Reconciliation r
JOIN dbo.DimExceptionType t ON t.exception_type = r.exception_type
GROUP BY r.exception_type, t.direction;
GO
CREATE OR ALTER VIEW dbo.vw_LeakageByService AS
WITH rated AS (
    SELECT s.service, SUM(f.amount) AS rated_amount
    FROM dbo.FactRatedCdr f JOIN dbo.DimService s ON s.service_key = f.service_key
    GROUP BY s.service
), ex AS (
    SELECT s.service, COUNT(*) AS records,
           CAST(SUM(ABS(r.amount_delta)) AS DECIMAL(14,2)) AS abs_value,
           CAST(SUM(CASE WHEN r.amount_delta < 0 THEN -r.amount_delta ELSE 0 END) AS DECIMAL(14,2)) AS leakage_value,
           CAST(SUM(CASE WHEN r.amount_delta > 0 THEN r.amount_delta ELSE 0 END) AS DECIMAL(14,2)) AS over_billing_value
    FROM dbo.vw_Reconciliation r JOIN dbo.DimService s ON s.service_key = r.service_key
    WHERE r.exception_type NOT LIKE 'Matched%'
    GROUP BY s.service
)
SELECT ex.service, ex.records, ex.abs_value, ex.leakage_value, ex.over_billing_value,
       CAST(rated.rated_amount AS DECIMAL(14,2)) AS service_rated_revenue,
       CAST(100.0 * ex.leakage_value / rated.rated_amount AS DECIMAL(8,4)) AS leakage_rate_pct
FROM ex JOIN rated ON rated.service = ex.service;
GO
/* Aging: exceptions by the week the usage happened - tells you whether the backlog is old. */
CREATE OR ALTER VIEW dbo.vw_ExceptionAging AS
SELECT d.week_start, s.service, r.exception_type, COUNT(*) AS records,
       CAST(SUM(ABS(r.amount_delta)) AS DECIMAL(14,2)) AS abs_value
FROM dbo.vw_Reconciliation r
JOIN dbo.DimDate d ON d.date_key = r.date_key
JOIN dbo.DimService s ON s.service_key = r.service_key
WHERE r.exception_type <> 'Matched'
GROUP BY d.week_start, s.service, r.exception_type;
GO
