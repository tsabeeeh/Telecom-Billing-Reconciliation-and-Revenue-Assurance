-- @@control_totals
SELECT (SELECT ROUND(SUM(amount), 2) FROM stg_rated) AS rated_total,
       (SELECT ROUND(SUM(amount), 2) FROM stg_invoice) AS invoiced_total,
       ROUND((SELECT SUM(amount) FROM stg_invoice) - (SELECT SUM(amount) FROM stg_rated), 2) AS difference,
       ROUND(SUM(CASE WHEN amount_delta > 0 THEN amount_delta ELSE 0 END), 2) AS over_billing_total,
       ROUND(SUM(CASE WHEN amount_delta < 0 THEN -amount_delta ELSE 0 END), 2) AS leakage_total,
       ROUND(100.0 * SUM(CASE WHEN amount_delta < 0 THEN -amount_delta ELSE 0 END)
             / (SELECT SUM(amount) FROM stg_rated), 4) AS leakage_rate_pct,
       COUNT(*) AS records_compared
FROM recon;
-- @@exception_summary
SELECT exception_type,
       CASE WHEN exception_type LIKE 'Matched%' THEN 'Matched'
            WHEN exception_type IN ('Under-billed amount','Missing invoice line') THEN 'Leakage'
            ELSE 'Over-billing' END AS direction,
       COUNT(*) AS records,
       ROUND(SUM(ABS(amount_delta)), 2) AS abs_value,
       ROUND(SUM(amount_delta), 2) AS net_value
FROM recon GROUP BY 1, 2
ORDER BY CASE WHEN exception_type LIKE 'Matched%' THEN 1 ELSE 0 END, abs_value DESC;
-- @@leakage_by_service
WITH rated AS (SELECT service, SUM(amount) AS rated_amount FROM stg_rated GROUP BY 1),
ex AS (SELECT service, COUNT(*) AS exception_records,
              ROUND(SUM(ABS(amount_delta)), 2) AS abs_value,
              ROUND(SUM(CASE WHEN amount_delta < 0 THEN -amount_delta ELSE 0 END), 2) AS leakage_value,
              ROUND(SUM(CASE WHEN amount_delta > 0 THEN amount_delta ELSE 0 END), 2) AS over_billing_value
       FROM recon WHERE exception_type NOT LIKE 'Matched%' GROUP BY 1)
SELECT ex.service, ex.exception_records, ex.abs_value, ex.leakage_value, ex.over_billing_value,
       ROUND(rated.rated_amount, 2) AS service_rated_revenue,
       ROUND(100.0 * ex.leakage_value / rated.rated_amount, 4) AS leakage_rate_pct
FROM ex JOIN rated USING (service) ORDER BY ex.leakage_value DESC;
-- @@aging
SELECT COALESCE(strftime(date_trunc('week', event_date), '%Y-%m-%d'), 'no rated CDR') AS week_start, service, exception_type,
       COUNT(*) AS records, ROUND(SUM(ABS(amount_delta)), 2) AS abs_value
FROM recon WHERE exception_type NOT LIKE 'Matched%'
GROUP BY 1, 2, 3 ORDER BY 1, 2;
-- @@tolerance_effect
SELECT exception_type, COUNT(*) AS records, ROUND(SUM(ABS(amount_delta)), 2) AS abs_value
FROM recon WHERE exception_type IN ('Matched', 'Matched - rounding')
GROUP BY 1;
-- @@top_exceptions
SELECT cdr_id, service, exception_type, rated_amount, invoiced_amount, invoice_lines,
       ROUND(amount_delta, 2) AS amount_delta, event_date
FROM recon WHERE exception_type NOT LIKE 'Matched%'
ORDER BY ABS(amount_delta) DESC LIMIT 20;
