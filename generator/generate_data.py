"""Synthetic rated-CDR and invoice-line extract with seeded billing discrepancies.

Model: docs/reconciliation_model.md. Deterministic (seed 20261224).
Writes data/raw/{services.csv,tolerance_rules.csv,rated_cdr.csv,invoice_line.csv,seeded_issues.csv}
"""
import os
import numpy as np
import pandas as pd

SEED = 20261224
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "raw")
PERIOD = pd.date_range("2026-11-01", "2026-11-30", freq="D")
INVOICE_DATE = "2026-12-02"
N_CDR = 42000
SERVICES = [
    # service, share, unit, rate, quantity distribution (lognormal mu, sigma), tolerance
    ("Voice", 0.55, "minute", 1.80, (1.1, 0.6), 0.01),
    ("Data", 0.32, "MB", 0.35, (7.2, 1.1), 0.05),
    ("SMS", 0.08, "message", 0.25, (0.7, 0.5), 0.01),
    ("VAS", 0.05, "event", 2.50, (0.3, 0.4), 0.01),
]
# seeded discrepancy rates
RATE_MISSING = 0.0045      # rated, never invoiced  -> leakage
RATE_MISMATCH = 0.0035     # invoiced at a different amount -> leakage or over-billing
RATE_DUPLICATE = 0.0020    # same CDR invoiced twice -> over-billing
RATE_PHANTOM = 0.0010      # invoiced with no rated CDR -> over-billing
RATE_ROUNDING = 0.0015     # difference inside tolerance -> matched but flagged


def main():
    rng = np.random.default_rng(SEED)
    os.makedirs(OUT, exist_ok=True)
    pd.DataFrame([{"service": s, "unit": u, "unit_rate": r, "tolerance_amount": tol}
                  for s, _, u, r, _, tol in SERVICES]).to_csv(f"{OUT}/services.csv", index=False)
    pd.DataFrame([
        {"rule_id": 1, "rule": "Amount difference inside tolerance", "tolerance": "per service (services.csv)", "treatment": "matched, flagged as rounding"},
        {"rule_id": 2, "rule": "Rated CDR with no invoice line", "tolerance": "any", "treatment": "leakage"},
        {"rule_id": 3, "rule": "Invoice line with no rated CDR", "tolerance": "any", "treatment": "over-billing risk"},
        {"rule_id": 4, "rule": "Same CDR invoiced more than once", "tolerance": "any", "treatment": "over-billing"},
        {"rule_id": 5, "rule": "Amount difference above tolerance", "tolerance": "per service", "treatment": "leakage if under-billed, over-billing if over-billed"},
    ]).to_csv(f"{OUT}/tolerance_rules.csv", index=False)

    names = [s[0] for s in SERVICES]; w = np.array([s[1] for s in SERVICES])
    cdr, inv, issues = [], [], []
    inv_id = 0
    for i in range(N_CDR):
        svc, _, unit, rate, (mu, sigma), tol = SERVICES[rng.choice(len(SERVICES), p=w)]
        day = PERIOD[int(rng.integers(0, len(PERIOD)))]
        ts = day + pd.Timedelta(seconds=int(rng.integers(0, 86400)))
        qty = round(float(rng.lognormal(mu, sigma)), 2)
        if svc == "SMS":
            qty = float(int(qty) + 1)
        amount = round(qty * rate, 2)
        cdr_id = f"CDR{i + 1:08d}"
        sub = f"SUB{int(rng.integers(1, 8000)):06d}"
        cdr.append({"cdr_id": cdr_id, "subscriber_id": sub, "event_ts": ts.strftime("%Y-%m-%d %H:%M:%S"),
                    "service": svc, "quantity": qty, "unit": unit, "unit_rate": rate, "amount": amount})

        r = rng.random()
        if r < RATE_MISSING:                      # no invoice line at all
            issues.append({"cdr_id": cdr_id, "issue": "missing_invoice_line"})
            continue
        if r < RATE_MISSING + RATE_PHANTOM:       # phantom: invoice without a rated CDR
            inv_id += 1
            inv.append({"invoice_id": f"INV{inv_id:08d}", "cdr_id": f"CDR9{i + 1:07d}",
                        "subscriber_id": sub, "service": svc, "invoice_date": INVOICE_DATE,
                        "amount": round(float(rng.uniform(3, 60)), 2)})
            issues.append({"cdr_id": cdr_id, "issue": "phantom_line_seeded"})
            continue
        billed = amount
        if r < RATE_MISSING + RATE_PHANTOM + RATE_MISMATCH:
            factor = float(rng.choice([0.62, 0.75, 1.18, 1.31]))
            billed = round(amount * factor, 2)
            issues.append({"cdr_id": cdr_id, "issue": "amount_mismatch"})
        elif r < RATE_MISSING + RATE_PHANTOM + RATE_MISMATCH + RATE_ROUNDING:
            billed = round(amount + float(rng.choice([-1, 1])) * min(tol, 0.009), 2)
            issues.append({"cdr_id": cdr_id, "issue": "rounding"})
        inv_id += 1
        inv.append({"invoice_id": f"INV{inv_id:08d}", "cdr_id": cdr_id, "subscriber_id": sub,
                    "service": svc, "invoice_date": INVOICE_DATE, "amount": billed})
        if rng.random() < RATE_DUPLICATE:          # duplicate invoice line for the same CDR
            inv_id += 1
            inv.append({"invoice_id": f"INV{inv_id:08d}", "cdr_id": cdr_id, "subscriber_id": sub,
                        "service": svc, "invoice_date": INVOICE_DATE, "amount": billed})
            issues.append({"cdr_id": cdr_id, "issue": "duplicate_invoice"})

    pd.DataFrame(cdr).to_csv(f"{OUT}/rated_cdr.csv", index=False)
    pd.DataFrame(inv).to_csv(f"{OUT}/invoice_line.csv", index=False)
    pd.DataFrame(issues).to_csv(f"{OUT}/seeded_issues.csv", index=False)
    print(f"rated CDRs {len(cdr):,}; invoice lines {len(inv):,}; seeded issues {len(issues):,}")
    print(pd.Series([x["issue"] for x in issues]).value_counts().to_string())


if __name__ == "__main__":
    main()
