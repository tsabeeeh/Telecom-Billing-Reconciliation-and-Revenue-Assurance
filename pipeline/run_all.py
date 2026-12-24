"""Reconcile rated CDRs against invoice lines, prove the tie-out, and report the exceptions.

Usage: python3 pipeline/run_all.py
The reconciliation is a FULL OUTER JOIN on cdr_id: everything rated but not invoiced, invoiced but not
rated, invoiced twice, and invoiced at a different amount. sql/ holds the SQL Server implementation.
"""
import json, os, re
import duckdb
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
RAW = os.path.join(ROOT, "data", "raw"); OUT = os.path.join(ROOT, "results")
os.makedirs(OUT, exist_ok=True)


def load(con):
    con.execute(f"""CREATE TABLE stg_service AS SELECT * FROM read_csv_auto('{RAW}/services.csv')""")
    con.execute(f"""CREATE TABLE stg_rated AS SELECT cdr_id, subscriber_id,
        CAST(event_ts AS TIMESTAMP) AS event_ts, CAST(CAST(event_ts AS DATE) AS DATE) AS event_date,
        service, quantity, unit, unit_rate, amount FROM read_csv_auto('{RAW}/rated_cdr.csv')""")
    con.execute(f"""CREATE TABLE stg_invoice AS SELECT invoice_id, cdr_id, subscriber_id, service,
        CAST(invoice_date AS DATE) AS invoice_date, amount FROM read_csv_auto('{RAW}/invoice_line.csv')""")
    con.execute(f"""CREATE TABLE stg_issues AS SELECT * FROM read_csv_auto('{RAW}/seeded_issues.csv')""")
    con.execute("""CREATE TABLE inv_agg AS
        SELECT cdr_id, COUNT(*) AS invoice_lines, SUM(amount) AS invoiced_amount,
               MIN(service) AS service, MAX(invoice_date) AS invoice_date
        FROM stg_invoice GROUP BY cdr_id""")
    con.execute("""CREATE TABLE recon AS
        SELECT COALESCE(r.cdr_id, i.cdr_id) AS cdr_id,
               r.amount AS rated_amount, i.invoiced_amount, i.invoice_lines,
               COALESCE(r.service, i.service) AS service, r.event_date, i.invoice_date,
               s.tolerance_amount, s.unit_rate,
               COALESCE(i.invoiced_amount, 0) - COALESCE(r.amount, 0) AS amount_delta,
               CASE
                 WHEN r.amount IS NULL THEN 'Invoiced without rated CDR'
                 WHEN i.invoiced_amount IS NULL THEN 'Missing invoice line'
                 WHEN i.invoice_lines > 1 THEN 'Duplicate invoice line'
                 WHEN ABS(COALESCE(i.invoiced_amount,0) - COALESCE(r.amount,0)) <= s.tolerance_amount
                      AND ABS(COALESCE(i.invoiced_amount,0) - COALESCE(r.amount,0)) > 0 THEN 'Matched - rounding'
                 WHEN ABS(COALESCE(i.invoiced_amount,0) - COALESCE(r.amount,0)) <= s.tolerance_amount THEN 'Matched'
                 WHEN i.invoiced_amount < r.amount THEN 'Under-billed amount'
                 ELSE 'Over-billed amount'
               END AS exception_type
        FROM stg_rated r FULL OUTER JOIN inv_agg i ON i.cdr_id = r.cdr_id
        LEFT JOIN stg_service s ON s.service = COALESCE(r.service, i.service)""")


def blocks(path):
    txt = open(path).read()
    parts = re.split(r"^-- @@(\w+)\s*$", txt, flags=re.M)
    return {parts[i]: parts[i + 1].strip() for i in range(1, len(parts), 2)}


def main():
    con = duckdb.connect(); load(con)
    qs = blocks(os.path.join(HERE, "sql", "measures.sql"))
    metrics = {}
    for name, sql in qs.items():
        df = con.execute(sql).fetch_df()
        metrics[name] = json.loads(df.to_json(orient="records"))
        df.to_csv(os.path.join(OUT, f"{name}.csv"), index=False)

    ct = metrics["control_totals"][0]
    residual = ct["difference"] - (ct["over_billing_total"] - ct["leakage_total"])
    assert abs(residual) < 0.02, f"tie-out identity broken by {residual}"
    print(f"tie-out holds: invoiced - rated = {ct['difference']:,.2f}; over-billing - leakage = "
          f"{ct['over_billing_total'] - ct['leakage_total']:,.2f}; residual {residual:,.2f}")

    # detection check against the generator's answer key
    key = con.execute("""
        SELECT k.issue, COUNT(*) AS seeded,
               SUM(CASE WHEN r.exception_type NOT LIKE 'Matched%'
                         OR r.exception_type = 'Matched - rounding' THEN 1 ELSE 0 END) AS caught_by_any_rule,
               SUM(CASE WHEN r.exception_type = CASE k.issue
                        WHEN 'missing_invoice_line' THEN 'Missing invoice line'
                        WHEN 'rounding' THEN 'Matched - rounding'
                        WHEN 'duplicate_invoice' THEN 'Duplicate invoice line'
                        WHEN 'amount_mismatch' THEN 'Under-billed amount'
                        ELSE 'none' END THEN 1 ELSE 0 END) AS caught_by_expected_rule
        FROM stg_issues k LEFT JOIN recon r ON r.cdr_id = k.cdr_id
        WHERE k.issue <> 'phantom_line_seeded' GROUP BY 1 ORDER BY 1""").fetch_df()
    phantom_detected = con.execute(
        "SELECT COUNT(*) FROM recon WHERE exception_type = 'Invoiced without rated CDR'").fetchone()[0]
    phantom_seeded = con.execute(
        "SELECT COUNT(*) FROM stg_issues WHERE issue = 'phantom_line_seeded'").fetchone()[0]
    key = pd.concat([key, pd.DataFrame([{"issue": "phantom_line_seeded", "seeded": phantom_seeded,
                                         "caught_by_any_rule": phantom_detected,
                                         "caught_by_expected_rule": phantom_detected}])], ignore_index=True)
    key["recall_any_rule_pct"] = (100.0 * key.caught_by_any_rule / key.seeded).round(1)
    key["recall_expected_rule_pct"] = (100.0 * key.caught_by_expected_rule / key.seeded).round(1)
    metrics["detection"] = json.loads(key.to_json(orient="records"))
    key.to_csv(os.path.join(OUT, "detection.csv"), index=False)
    json.dump(metrics, open(os.path.join(OUT, "metrics.json"), "w"), indent=2, default=str)

    pd.set_option("display.width", 200)
    print("\nCONTROL TOTALS"); print(pd.DataFrame([ct]).T.to_string())
    print("\nEXCEPTIONS"); print(pd.DataFrame(metrics["exception_summary"]).to_string(index=False))
    print("\nLEAKAGE BY SERVICE"); print(pd.DataFrame(metrics["leakage_by_service"]).to_string(index=False))
    print("\nDETECTION vs SEEDED KEY"); print(key.to_string(index=False))
    print("\nAGING (by usage week)"); print(pd.DataFrame(metrics["aging"]).to_string(index=False))


if __name__ == "__main__":
    main()
