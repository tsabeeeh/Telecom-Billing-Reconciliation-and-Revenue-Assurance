"""Render preview images from results/metrics.json."""
import json, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "previews"); os.makedirs(OUT, exist_ok=True)
M = json.load(open(os.path.join(ROOT, "results", "metrics.json")))
INK, MUTED, GRID = "#1f2a37", "#6b7280", "#e5e7eb"
BLUE, TEAL, AMBER, RED, GREY = "#1f4e79", "#2a9d8f", "#e9a23b", "#c0392b", "#8d99ae"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": GRID, "text.color": INK, "xtick.color": MUTED,
                     "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
                     "figure.facecolor": "white", "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8})
SRC = "Source: synthetic rated-CDR and invoice extract, 42,000 CDRs / 41,902 invoice lines, Nov 2026 (seed 20261224)"


def finish(fig, name, note=SRC):
    fig.text(0.01, 0.005, note, fontsize=7.5, color=MUTED)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(os.path.join(OUT, name), dpi=150); plt.close(fig); print("wrote", name)


ct = M["control_totals"][0]
fig, ax = plt.subplots(figsize=(10, 5.2))
steps = [("Rated\n(mediation)", ct["rated_total"], None), ("Leakage", -ct["leakage_total"], "d"),
         ("Over-billing", ct["over_billing_total"], "d"), ("Invoiced\n(billing)", ct["invoiced_total"], None)]
run = 0
for i, (lab, val, kind) in enumerate(steps):
    if kind is None:
        ax.bar(i, val, color=INK, width=0.55); run = val
        ax.annotate(f"{val:,.0f}", (i, val), xytext=(0, 5), textcoords="offset points", ha="center", fontsize=9.5)
    else:
        ax.bar(i, abs(val), bottom=run if val > 0 else run + val, color=RED if val < 0 else TEAL, width=0.55)
        ax.annotate(f"{val:+,.0f}", (i, max(run, run + val)), xytext=(0, 5), textcoords="offset points",
                    ha="center", fontsize=9.5, color=RED if val < 0 else TEAL)
        run += val
ax.set_xticks(range(4)); ax.set_xticklabels([s[0] for s in steps])
ax.set_ylabel("SDG"); ax.set_ylim(11.4e6, 11.75e6)
from matplotlib.ticker import FuncFormatter
ax.yaxis.set_major_formatter(FuncFormatter(lambda v, p: f"{v/1e6:.2f}m"))
ax.set_title(f"Control totals: SDG {ct['leakage_total']/1e3:,.1f}k leaked, SDG {ct['over_billing_total']/1e3:,.1f}k over-billed, net SDG {-ct['difference']/1e3:,.1f}k unbilled",
             loc="left", fontsize=12.5, fontweight="bold")
finish(fig, "fig1_control_total_waterfall.png")

ex = [r for r in M["exception_summary"] if not r["exception_type"].startswith("Matched")]
ex.sort(key=lambda r: r["abs_value"])
fig, ax = plt.subplots(figsize=(10, 4.8))
cols = [RED if r["direction"] == "Leakage" else TEAL for r in ex]
ax.barh([r["exception_type"] for r in ex], [r["abs_value"] for r in ex], color=cols, height=0.6)
for i, r in enumerate(ex):
    ax.annotate(f"SDG {r['abs_value']:,.0f}  ({r['records']:,} records)",
                (r["abs_value"], i), xytext=(4, 0), textcoords="offset points", va="center", fontsize=9)
ax.set_xlabel("Absolute value of the difference (SDG)")
ax.set_xlim(0, max(r["abs_value"] for r in ex) * 1.34)
ax.set_title("Five exception types: the missing invoice line is 92% of the leakage",
             loc="left", fontsize=12.5, fontweight="bold")
finish(fig, "fig2_exception_summary.png")

sv = M["leakage_by_service"]
fig, ax = plt.subplots(figsize=(9.5, 4.8))
ax.bar([r["service"] for r in sv], [r["leakage_value"] for r in sv], color=RED, width=0.5)
for i, r in enumerate(sv):
    ax.annotate(f"SDG {r['leakage_value']:,.0f}\n{r['leakage_rate_pct']:.2f}% of revenue",
                (i, r["leakage_value"]), xytext=(0, 5), textcoords="offset points", ha="center", fontsize=9)
ax.set_ylabel("Leakage (SDG)"); ax.set_ylim(0, max(r["leakage_value"] for r in sv) * 1.22)
ax.set_title(f"Leakage is a data problem: {100*sv[0]['leakage_value']/sum(r['leakage_value'] for r in sv):.0f}% of it sits on the {sv[0]['service']} service",
             loc="left", fontsize=12.5, fontweight="bold")
finish(fig, "fig3_leakage_by_service.png")

ag = M["aging"]
weeks = sorted({r["week_start"] for r in ag if r["week_start"] != "no rated CDR"})
leak = [sum(r["abs_value"] for r in ag if r["week_start"] == w and r["exception_type"] in
            ("Missing invoice line", "Under-billed amount")) for w in weeks]
over = [sum(r["abs_value"] for r in ag if r["week_start"] == w and r["exception_type"] not in
            ("Missing invoice line", "Under-billed amount")) for w in weeks]
fig, ax = plt.subplots(figsize=(10, 4.6))
ax.bar(weeks, leak, color=RED, label="leakage", width=0.55)
ax.bar(weeks, over, bottom=leak, color=TEAL, label="over-billing", width=0.55)
ax.set_ylabel("Exception value (SDG)"); ax.tick_params(axis="x", labelrotation=20)
ax.legend(frameon=False)
ax.set_title("Exceptions by usage week: spread across the month, not one bad batch",
             loc="left", fontsize=12.5, fontweight="bold")
finish(fig, "fig4_exception_aging.png")
