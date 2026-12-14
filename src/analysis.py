# %% [markdown]
# # Segmentation and Recommendation Model — Customer Churn
# **Objective:** move from descriptive analytics to an *explainable prioritisation model*.
# **Decision question:** which customers should the retention team contact first, and with what action?
#
# **Deliverables produced by this notebook:** behaviour segments · a transparent 0–100 churn-risk score · edge-case validation · segment table · contact-priority list · recommendation memo.
#
# **Data:** `data/raw/customer_churn_sample.csv` — 15 synthetic subscription customers. Currency is assumed to be INR (EdVyro field guide).
# **Honest limit:** with 15 customers there is no hold-out set. The score is a *prioritisation rule*, not a validated prediction model.

# %%
import sys, json, warnings
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
IN_NB = "ipykernel" in sys.modules
if not IN_NB and "_KEEP_FIGS" not in globals(): matplotlib.use("Agg")
import matplotlib.pyplot as plt
warnings.filterwarnings("ignore")

HERE = Path(__file__).resolve().parent.parent if "__file__" in globals() else Path.cwd()
ROOT = HERE if (HERE / "data").exists() else HERE.parent
sys.path.insert(0, str(ROOT / "src"))
import risk_score as rs
OUT, CH, MEMO = ROOT / "outputs", ROOT / "outputs" / "charts", ROOT / "memo"
for d in (OUT, CH, MEMO, ROOT / "data" / "processed"): d.mkdir(parents=True, exist_ok=True)
BLUE, ORANGE, GREEN, GOLD, GREY = "#0072B2", "#D55E00", "#009E73", "#E69F00", "#6B7280"   # colour-blind-safe
plt.rcParams.update({"figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False, "axes.titleweight": "bold", "font.size": 10})
inr = lambda v: f"₹{v:,.2f}"

def finish(fig, name):
    fig.tight_layout(); fig.savefig(CH / name, dpi=140)
    if IN_NB: plt.show()
    elif "_KEEP_FIGS" not in globals(): plt.close(fig)

# %% [markdown]
# ## 1. Load and prepare the data
# Light preparation only (the full audit is in the Task 02 repository): snake_case names, numeric churn flag, and a check that nothing is missing or duplicated.

# %%
raw = pd.read_csv(ROOT / "data" / "raw" / "customer_churn_sample.csv")
df = raw.rename(columns={"CustomerID": "customer_id", "Gender": "gender", "Age": "age", "TenureMonths": "tenure_months", "SubscriptionType": "subscription_type",
                         "MonthlyCharges": "monthly_charges", "TotalCharges": "total_charges", "ContractType": "contract_type",
                         "SupportTickets": "support_tickets", "PaymentMethod": "payment_method", "Churn": "churn"})
df["churn_flag"] = (df["churn"] == "Yes").astype(int)
assert df.isna().sum().sum() == 0 and not df.duplicated().any() and df["customer_id"].is_unique
assert ((df["monthly_charges"] * df["tenure_months"] - df["total_charges"]).abs() < 0.011).all()
N, CHURNED = len(df), int(df.churn_flag.sum()); MRR, MRR_LOST = df.monthly_charges.sum(), df.loc[df.churn_flag == 1, "monthly_charges"].sum()
print(f"{N} customers · {CHURNED} churned ({CHURNED/N:.1%}) · MRR {inr(MRR)} · MRR lost {inr(MRR_LOST)} ({MRR_LOST/MRR:.1%})")
df.head()

# %% [markdown]
# ## 2. Step 1 — Choose useful behavioural and account features
# A feature earns a place in the score only if it is (a) available *before* a customer leaves, (b) actionable for the retention team, (c) related to churn in the data and (d) not just a copy of another feature.

# %%
def churn_by(col, bins=None):
    s = pd.cut(df[col], bins) if bins else df[col]
    g = df.groupby(s, observed=True)["churn_flag"].agg(["count", "mean"]); return g
ev = []
for feat, bins in [("contract_type", None), ("tenure_months", [-1, 6, 12, 24, 100]), ("support_tickets", [-1, 0, 2, 4, 99]), ("payment_method", None), ("subscription_type", None), ("gender", None), ("age", [0, 30, 45, 100])]:
    g = churn_by(feat, bins); ev.append((feat, float(g["mean"].max() - g["mean"].min()) * 100, int(g["count"].min())))
spread = pd.DataFrame(ev, columns=["feature", "churn_rate_spread_pts", "smallest_group_n"]).round(1)
ct = pd.crosstab(df["payment_method"], df["contract_type"])
print("Churn-rate spread between best and worst level of each candidate feature:\n", spread.to_string(index=False))
print("\nPayment method vs contract type (customers):\n", ct.to_string())

# %%
decisions = pd.DataFrame([
    ["contract_type", "Account", "Include — 40 pts", "Largest spread; known before churn; the team can change it by offering a longer plan."],
    ["tenure_months", "Behaviour", "Include — 30 pts", "Churn concentrates in the first year; easy to read and act on."],
    ["support_tickets", "Behaviour", "Include — 30 pts", "Friction signal that is visible while the customer is still active."],
    ["monthly_charges / subscription_type", "Account", "Use for priority, not risk", "Tells us how much revenue is at stake, not whether the customer will leave. Used to order the contact list and size the prize."],
    ["payment_method", "Account", "Exclude", "Looks risky (UPI, debit card) only because those customers are all month-to-month — see the table above. Adding it would double-count contract type."],
    ["total_charges", "Account", "Exclude", "Exactly monthly_charges × tenure_months, so it adds nothing new."],
    ["age, gender", "Demographic", "Exclude", "No reliable pattern in 15 rows and not actionable; using personal traits to rank customers is hard to justify and unfair."]],
    columns=["feature", "type", "decision", "reason"])
decisions.to_csv(OUT / "feature_selection.csv", index=False); decisions

# %% [markdown]
# ## 3. Step 2 — Create and explain customer segments
# Four behaviour segments from simple rules (first match wins). The rules live in `src/risk_score.py` so the notebook, the tests and the web calculator all agree.
#
# | Segment | Rule |
# |---|---|
# | **New & High-Friction** | Month-to-Month, tenure ≤ 6 months **and** ≥ 4 support tickets |
# | **Established Month-to-Month** | Any other Month-to-Month customer |
# | **Committed Mid-Term** | One/Two Year contract, tenure < 24 months |
# | **Committed Long-Term** | One/Two Year contract, tenure ≥ 24 months |

# %%
df["segment"] = [rs.segment(c, t, k) for c, t, k in zip(df.contract_type, df.tenure_months, df.support_tickets)]
sc = [rs.score(c, t, k) for c, t, k in zip(df.contract_type, df.tenure_months, df.support_tickets)]
df = pd.concat([df, pd.DataFrame(sc)], axis=1)
assert df["segment"].notna().all() and len(df) == N          # every customer lands in exactly one segment

seg = (df.groupby("segment").agg(customers=("customer_id", "count"), churned=("churn_flag", "sum"), avg_tenure_months=("tenure_months", "mean"), avg_tickets=("support_tickets", "mean"),
        avg_monthly_charge=("monthly_charges", "mean"), mrr=("monthly_charges", "sum"), avg_risk_score=("risk_score", "mean")).reindex(rs.SEGMENTS))
seg["churn_rate_pct"] = (100 * seg.churned / seg.customers).round(1)
seg["mrr_share_pct"] = (100 * seg.mrr / MRR).round(1)
seg["mrr_lost"] = df[df.churn_flag == 1].groupby("segment").monthly_charges.sum().reindex(rs.SEGMENTS).fillna(0)
seg["value_tier"] = np.where(seg.avg_monthly_charge >= df.monthly_charges.mean(), "High value", np.where(seg.avg_monthly_charge >= 0.8 * df.monthly_charges.median(), "Mid value", "Standard"))
seg = seg.round(1).reset_index(); seg.to_csv(OUT / "segment_table.csv", index=False)
print("Average monthly charge across all customers:", inr(df.monthly_charges.mean()))
seg

# %%
fig, ax = plt.subplots(1, 2, figsize=(11, 3.8))
col = {"New & High-Friction": ORANGE, "Established Month-to-Month": GOLD, "Committed Mid-Term": BLUE, "Committed Long-Term": GREEN}
r = seg.iloc[::-1]
ax[0].barh(r.segment, r.customers, color=[col[s] for s in r.segment])
for i, (n, c) in enumerate(zip(r.customers, r.churn_rate_pct)): ax[0].text(n + .1, i, f"{int(n)} customers · {c:.0f}% churned", va="center", fontsize=8)
ax[0].set_xlim(0, 9); ax[0].set_title("Customers and churn per segment"); ax[0].set_xlabel("Customers")
ax[1].barh(r.segment, r.mrr, color=[col[s] for s in r.segment])
for i, (m, s, l) in enumerate(zip(r.mrr, r.mrr_share_pct, r.mrr_lost)): ax[1].text(m + 8, i, f"₹{m:,.0f} ({s:.0f}% of MRR)" + (f" · ₹{l:,.0f} lost" if l else ""), va="center", fontsize=8)
ax[1].set_xlim(0, 1100); ax[1].set_title("Monthly revenue (MRR) per segment"); ax[1].set_xlabel("₹ per month"); ax[1].set_yticklabels([])
finish(fig, "01_segments.png")

# %% [markdown]
# **Segment stability check.** Segment cut-offs are judgement calls, so we test whether small changes move many customers.

# %%
def seg_with(tenure_cut, ticket_cut, lt_cut):
    out = []
    for c, t, k in zip(df.contract_type, df.tenure_months, df.support_tickets):
        if c in ("One Year", "Two Year"): out.append("Committed Long-Term" if t >= lt_cut else "Committed Mid-Term")
        else: out.append("New & High-Friction" if (t <= tenure_cut and k >= ticket_cut) else "Established Month-to-Month")
    return pd.Series(out)
base = df["segment"].reset_index(drop=True); rows = []
for tc, kc, lc in [(6, 4, 24), (4, 4, 24), (8, 4, 24), (6, 3, 24), (6, 5, 24), (6, 4, 18), (6, 4, 30)]:
    rows.append({"tenure_cut": tc, "ticket_cut": kc, "long_term_cut": lc, "customers_changing_segment": int((seg_with(tc, kc, lc) != base).sum())})
stab = pd.DataFrame(rows); stab.to_csv(OUT / "segment_stability.csv", index=False); print(stab.to_string(index=False))

# %% [markdown]
# ## 4. Step 3 — A reproducible churn-risk score
# **Score = contract points (max 40) + tenure points (max 30) + support-ticket points (max 30).**
#
# | Factor | Levels → points |
# |---|---|
# | Contract | Month-to-Month 40 · One Year 10 · Two Year 0 |
# | Tenure | ≤ 6 months 30 · 7–12: 20 · 13–24: 10 · > 24: 0 |
# | Support tickets | ≥ 5: 30 · 3–4: 20 · 1–2: 10 · 0: 0 |
#
# **Bands:** High ≥ 60 · Medium 35–59 · Low < 35. Every customer's score can be explained as a three-term sum, e.g. `explain("Month-to-Month", 6, 5)`.

# %%
print(rs.explain("Month-to-Month", 6, 5)); print(rs.explain("One Year", 18, 2))
scored = df.assign(priority_index=(df.risk_score * df.monthly_charges / 100).round(2))
scored = scored.sort_values(["risk_score", "monthly_charges", "customer_id"], ascending=[False, False, True]).reset_index(drop=True)
scored["contact_priority"] = scored.index + 1
cols = ["contact_priority", "customer_id", "segment", "risk_score", "risk_band", "top_driver", "pts_contract", "pts_tenure", "pts_tickets", "contract_type", "tenure_months", "support_tickets", "monthly_charges", "priority_index", "churn"]
scored[cols].to_csv(OUT / "contact_priority_list.csv", index=False)
scored.drop(columns=["total_charges"]).to_csv(ROOT / "data" / "processed" / "customers_scored.csv", index=False)
scored[cols]

# %%
fig, ax = plt.subplots(figsize=(10, 4.2)); d = scored.iloc[::-1]
ax.barh(d.customer_id.str[-4:], d.pts_contract, color=BLUE, label="Contract (max 40)")
ax.barh(d.customer_id.str[-4:], d.pts_tenure, left=d.pts_contract, color=GOLD, label="Tenure (max 30)")
ax.barh(d.customer_id.str[-4:], d.pts_tickets, left=d.pts_contract + d.pts_tenure, color=GREEN, label="Tickets (max 30)")
for i, (tot, ch_) in enumerate(zip(d.risk_score, d.churn)): ax.text(tot + 1, i, f"{tot}  {'churned' if ch_ == 'Yes' else 'retained'}", va="center", fontsize=8, color=ORANGE if ch_ == "Yes" else GREY)
ax.axvline(60, color="#444", ls="--", lw=1); ax.axvline(35, color="#444", ls=":", lw=1); ax.text(60.5, 14.6, "High ≥ 60", fontsize=8); ax.text(35.5, 14.6, "Medium ≥ 35", fontsize=8)
ax.set_xlim(0, 125); ax.set_xlabel("Risk score"); ax.set_ylabel("Customer (CUST-xxxx)"); ax.set_title("Risk score and where each point comes from"); ax.legend(loc="lower right", fontsize=8)
finish(fig, "02_risk_score_breakdown.png")

# %% [markdown]
# ## 5. Validate the score and its edge cases
# ### 5a. Edge-case table — hand-calculated expected values vs the code

# %%
sys.path.insert(0, str(ROOT / "tests"))
import test_risk_score as T
rows = []
for desc, args, total, exp_band in T.EDGE_CASES:
    r_ = rs.score(*args); rows.append({"case": desc, "contract": str(args[0]).strip(), "tenure": args[1], "tickets": args[2], "expected": f"{total} {exp_band}", "actual": f"{r_['risk_score']} {r_['risk_band']}",
                                       "result": "PASS" if (r_["risk_score"], r_["risk_band"]) == (total, exp_band) else "FAIL"})
for desc, args in T.BAD_INPUTS:
    try: rs.score(*args); res, act = "FAIL", "accepted"
    except ValueError as e: res, act = "PASS", "ValueError raised"
    rows.append({"case": f"invalid input: {desc}", "contract": str(args[0]), "tenure": str(args[1]), "tickets": str(args[2]), "expected": "ValueError", "actual": act, "result": res})
edge = pd.DataFrame(rows); edge.to_csv(OUT / "edge_case_validation.csv", index=False)
print(edge.result.value_counts().to_string()); assert (edge.result == "PASS").all()
edge

# %% [markdown]
# ### 5b. Property checks (run over a full grid of inputs)
# Score always between 0 and 100 · more tickets never lowers risk · longer tenure never raises risk · Month-to-Month ≥ One Year ≥ Two Year · bands never go backwards as the score rises.

# %%
for name in ["test_bounded_and_monotone", "test_band_is_monotone_in_score", "test_min_and_max", "test_segments_are_exhaustive_and_boundaries_hold"]:
    getattr(T, name)(); print("PASS", name)
print("\nDesign consequences found by the edge cases:")
print("• Month-to-Month customers can never score below 40, so they are always at least Medium risk.")
print("• A brand-new Month-to-Month customer with zero tickets scores 70 (High) — contract and tenure alone are enough.")
print("• Moving from 12 to 13 months of tenure drops 10 points, which can move a One-Year customer from Medium to Low — boundaries are sharp by design.")

# %% [markdown]
# ### 5c. Sensitivity — does the answer survive different weights and cut-offs?

# %%
def auc(score_s, y):
    pos, neg = score_s[y == 1].values, score_s[y == 0].values
    return float(np.mean([(p > n) + .5 * (p == n) for p in pos for n in neg]))
y = df["churn_flag"]; rng = np.random.default_rng(42); draws = []
for _ in range(2000):
    w = rng.uniform(0.5, 1.5, 3); s = df.pts_contract * w[0] + df.pts_tenure * w[1] + df.pts_tickets * w[2]
    draws.append({"auc": auc(s, y), "spearman_vs_base": s.rank().corr(df.risk_score.rank())})
dr = pd.DataFrame(draws)
print(f"2,000 random re-weightings (each factor × 0.5–1.5): churners ranked above all retained customers in {100*(dr.auc==1).mean():.0f}% of draws; median rank correlation with the base score {dr.spearman_vs_base.median():.2f}; lowest {dr.spearman_vs_base.min():.2f}")
cut = []
for hc in range(30, 95, 5):
    flagged = df.risk_score >= hc
    cut.append({"high_cutoff": hc, "flagged_customers": int(flagged.sum()), "churners_caught": int((flagged & (y == 1)).sum()), "false_alarms": int((flagged & (y == 0)).sum()), "mrr_flagged": round(df.loc[flagged, "monthly_charges"].sum(), 2)})
cut = pd.DataFrame(cut); cut.to_csv(OUT / "cutoff_sensitivity.csv", index=False); print("\n", cut.to_string(index=False))
dr.describe().round(3).to_csv(OUT / "weight_sensitivity.csv")

# %% [markdown]
# ### 5d. Which factors matter? (ablation and a one-rule baseline)

# %%
abl = {"Full score": df.risk_score, "Without contract": df.pts_tenure + df.pts_tickets, "Without tenure": df.pts_contract + df.pts_tickets, "Without tickets": df.pts_contract + df.pts_tenure,
       "Contract only (baseline)": df.pts_contract, "Tenure only": df.pts_tenure, "Tickets only": df.pts_tickets}
ablation = pd.DataFrame([{"version": k, "auc": round(auc(v, y), 3), "distinct_scores": int(v.nunique()), "top7_churners": int(y[v.rank(ascending=False, method="first") <= 7].sum())} for k, v in abl.items()])
ablation.to_csv(OUT / "ablation.csv", index=False); print(ablation.to_string(index=False))
fig, ax = plt.subplots(1, 2, figsize=(11, 3.6))
ax[0].plot(cut.high_cutoff, cut.churners_caught, "o-", color=BLUE, label="churners caught"); ax[0].plot(cut.high_cutoff, cut.false_alarms, "s--", color=ORANGE, label="false alarms")
ax[0].set_xlabel("High-risk cut-off"); ax[0].set_ylabel("Customers"); ax[0].set_title("Same list for any cut-off from 31 to 70"); ax[0].legend()
ax[1].barh(ablation.version[::-1], ablation.auc[::-1], color=[GREY if "only" in v or "Without" in v else BLUE for v in ablation.version[::-1]])
for i, v in enumerate(ablation.auc[::-1]): ax[1].text(v + .005, i, f"{v:.2f}", va="center", fontsize=8)
ax[1].set_xlim(0.4, 1.12); ax[1].set_title("Ranking quality (AUC) when a factor is removed"); ax[1].set_xlabel("AUC (1.0 = churners always ranked above retained)")
finish(fig, "03_sensitivity_and_ablation.png")

# %% [markdown]
# **How to read this.** In this sample contract type alone — and support tickets alone — each rank every churner above every retained customer (AUC 1.00); tenure alone is slightly weaker. The factors therefore overlap, and we cannot show which one adds accuracy. Combining them gives finer ordering (7 distinct scores instead of 3) and a safety margin if one signal is noisy.
# The AUC of 1.00 is **in-sample** — the rules were designed on these 15 rows — so it must not be quoted as expected real-world performance.

# %% [markdown]
# ## 6. Value at stake and one retention action per segment
# Value tier compares each segment's average monthly charge with the company average. The action list covers **every** segment; the high-value segment is flagged.

# %%
actions = {
 "New & High-Friction": ("Welcome-and-fix call within 30 days of signup, with a priority support queue for anyone who raises 4+ tickets in the first 6 months.", "90-day retention; tickets per new customer"),
 "Established Month-to-Month": ("Ask why first, then offer a One-Year plan before the next billing date (discount sized so annual revenue stays above the month-to-month level it replaces).", "% moved to annual plans; churn in the 90 days after the offer"),
 "Committed Mid-Term": ("Renewal check-in about 60 days before the contract ends; resolve open tickets before the renewal conversation.", "Renewal rate"),
 "Committed Long-Term": ("Protect, don't discount: a named-contact renewal review with a non-price perk (extended support or early feature access).", "Renewal rate; upgrade rate")}
plan = seg[["segment", "customers", "churned", "churn_rate_pct", "avg_monthly_charge", "mrr", "mrr_share_pct", "mrr_lost", "value_tier", "avg_risk_score"]].copy()
plan["recommended_action"] = plan.segment.map(lambda s: actions[s][0]); plan["success_measure"] = plan.segment.map(lambda s: actions[s][1])
plan.to_csv(OUT / "segment_recommendations.csv", index=False)
with pd.ExcelWriter(OUT / "segment_table.xlsx") as xw:
    plan.to_excel(xw, sheet_name="Segments_and_actions", index=False); scored[cols].to_excel(xw, sheet_name="Contact_priority", index=False)
    edge.to_excel(xw, sheet_name="Edge_cases", index=False); ablation.to_excel(xw, sheet_name="Ablation", index=False); cut.to_excel(xw, sheet_name="Cutoff_sensitivity", index=False); decisions.to_excel(xw, sheet_name="Feature_choices", index=False)
plan[["segment", "customers", "churn_rate_pct", "avg_monthly_charge", "mrr_share_pct", "mrr_lost", "value_tier", "recommended_action"]]

# %% [markdown]
# ## 7. Write the recommendation memo

# %%
hi = scored[scored.risk_band == "High"]; lt = seg[seg.segment == "Committed Long-Term"].iloc[0]; m2m = seg[seg.segment.isin(["New & High-Friction", "Established Month-to-Month"])]
lost_share = 100 * m2m.mrr_lost.sum() / MRR_LOST if MRR_LOST else 0
tbl = "\n".join(f"| {r.segment} | {int(r.customers)} | {r.churn_rate_pct:.0f}% | {inr(r.avg_monthly_charge)} | {r.mrr_share_pct:.0f}% | {r.value_tier} | {r.recommended_action} | {r.success_measure} |" for r in plan.itertuples())
memo = f"""# Recommendation Memo — Who to contact first to reduce churn

**To:** Customer-retention team · **Date:** 13 December 2026 · **Basis:** 15 synthetic customers (currency assumed INR)

## Recommendation
Contact the **{len(hi)} customers scoring 60 or more** (risk band High) first, working down `outputs/contact_priority_list.csv`, and run **two actions**: a welcome-and-fix call for new, high-ticket accounts, and a One-Year plan offer for established Month-to-Month customers. Leave committed long-term customers on a protect-not-discount track.

## Why
* Churn is {CHURNED/N:.1%} ({CHURNED} of {N}); the lost customers took {inr(MRR_LOST)} of monthly revenue ({MRR_LOST/MRR:.1%} of MRR).
* **{lost_share:.0f}% of the lost revenue sits in the two Month-to-Month segments**; all {int(m2m.customers.sum())} Month-to-Month customers churned and none of the {N-int(m2m.customers.sum())} annual or two-year customers did.
* The high-value segment is **Committed Long-Term**: {int(lt.customers)} customers, {inr(lt.avg_monthly_charge)} average per month, {lt.mrr_share_pct:.0f}% of MRR, {lt.churn_rate_pct:.0f}% churn. The priority there is keeping them, not discounting.

## Segments and one action each
| Segment | Customers | Churned | Avg monthly | Share of MRR | Value tier | Recommended action | Success measure |
|---|---|---|---|---|---|---|---|
{tbl}

## The risk score in one paragraph
Score = contract (Month-to-Month 40, One Year 10, Two Year 0) + tenure (≤ 6 months 30, 7–12: 20, 13–24: 10, longer 0) + support tickets (5+: 30, 3–4: 20, 1–2: 10, none 0). High ≥ 60, Medium 35–59, Low < 35. Every score is a three-term sum, so a manager can say exactly why a customer is on the list.

## How far to trust it
* **Checked:** {int((edge.result == 'PASS').sum())} of {len(edge)} edge and invalid-input cases pass; the score stays between 0 and 100 and behaves monotonically across a full input grid; any High cut-off from 31 to 70 produces the same list; 2,000 random re-weightings keep churners above retained customers in {100*(dr.auc==1).mean():.0f}% of cases.
* **Not proven:** there is no hold-out data, so the perfect in-sample separation is optimistic. Contract type alone, and support tickets alone, each separate the groups here, so the factors overlap and we cannot show which one adds accuracy. Churned customers' tickets may be a symptom of unhappiness rather than a cause.
* **Sharp edges:** a Month-to-Month customer can never score below 40; one extra month of tenure at 13 can drop a One-Year customer from Medium to Low.

## Next steps
1. Run the score weekly on *current* customers (all 15 here have already been classified, so this list shows the method, not new targets).
2. Pilot the two offers against a comparison group and measure 90-day churn.
3. Collect at least 500 customers with churn dates, fit the score on 70% and test on 30%, then re-tune the points and cut-offs.
"""
(MEMO / "Recommendation_Memo.md").write_text(memo)
json.dump({"n": N, "churned": CHURNED, "mrr": round(MRR, 2), "mrr_lost": round(MRR_LOST, 2), "high_n": int(len(hi)), "edge_cases": int(len(edge)), "edge_pass": int((edge.result == "PASS").sum()),
           "draws_auc1_pct": round(100 * (dr.auc == 1).mean(), 1), "lost_share_m2m_pct": round(lost_share, 1)}, open(OUT / "summary_numbers.json", "w"), indent=1)
print(memo[:1400])
