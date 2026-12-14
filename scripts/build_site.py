"""Builds docs/index.html (GitHub Pages site) and memo/Recommendation_Memo.pdf from the analysis outputs."""
import json, shutil, html
from pathlib import Path
import pandas as pd, markdown
ROOT = Path(__file__).resolve().parent.parent
O = ROOT / "outputs"; A = ROOT / "docs/assets"; A.mkdir(parents=True, exist_ok=True)
for f in (O / "charts").glob("*.png"): shutil.copy(f, A / f.name)
S = json.load(open(O / "summary_numbers.json")); plan = pd.read_csv(O / "segment_recommendations.csv"); pri = pd.read_csv(O / "contact_priority_list.csv")
edge = pd.read_csv(O / "edge_case_validation.csv"); cut = pd.read_csv(O / "cutoff_sensitivity.csv"); abl = pd.read_csv(O / "ablation.csv"); feat = pd.read_csv(O / "feature_selection.csv")
e = html.escape
def table(df, cls=""): 
    head = "".join(f"<th>{e(str(c).replace('_',' '))}</th>" for c in df.columns)
    body = "".join("<tr>" + "".join(f"<td>{e(str(v))}</td>" for v in r) + "</tr>" for r in df.itertuples(index=False))
    return f'<div class="scroll"><table class="{cls}"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'
seg_t = plan[["segment", "customers", "churn_rate_pct", "avg_monthly_charge", "mrr_share_pct", "mrr_lost", "value_tier", "recommended_action", "success_measure"]].rename(columns={"churn_rate_pct": "churn %", "avg_monthly_charge": "avg monthly ₹", "mrr_share_pct": "MRR share %", "mrr_lost": "MRR lost ₹"})
pri_t = pri[["contact_priority", "customer_id", "segment", "risk_score", "risk_band", "pts_contract", "pts_tenure", "pts_tickets", "monthly_charges", "churn"]]
HTML = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Customer Segmentation and Churn-Risk Score</title>
<style>:root{--bg:#f4f6f9;--card:#fff;--ink:#1b2430;--mute:#5b6675;--line:#dde3ea;--acc:#1F3A5F;--b:#0072B2;--o:#D55E00}
@media (prefers-color-scheme:dark){:root{--bg:#10151c;--card:#19212b;--ink:#e8edf3;--mute:#9aa7b6;--line:#2c3744;--acc:#9cc3ec;--b:#56B4E9;--o:#E69F00}}
*{box-sizing:border-box}body{margin:0;font:15px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:var(--bg);color:var(--ink)}
header{background:#1F3A5F;color:#fff;padding:26px 24px}header h1{margin:0 0 6px;font-size:24px}header p{margin:0;opacity:.9}
main{max-width:1100px;margin:0 auto;padding:18px}section{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px 20px;margin-bottom:16px}
h2{margin:0 0 8px;font-size:18px;color:var(--acc)}.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:16px}
.kpi{background:var(--card);border:1px solid var(--line);border-left:5px solid var(--acc);border-radius:10px;padding:10px 14px}.kpi span{font-size:11px;color:var(--mute);font-weight:700}.kpi b{display:block;font-size:24px}
table{width:100%;border-collapse:collapse;font-size:13px}th,td{padding:6px 8px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}th{color:var(--mute);font-size:12px;text-transform:capitalize}.scroll{overflow-x:auto}
img{max-width:100%;border-radius:6px}.note{color:var(--mute);font-size:13px}.warn{border-left:5px solid var(--o);padding-left:12px}
.calc{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;align-items:end}label{display:flex;flex-direction:column;font-size:12px;color:var(--mute);font-weight:600;gap:4px}
select,input{font:inherit;padding:7px 9px;border:1px solid var(--line);border-radius:7px;background:var(--card);color:var(--ink)}
#res{margin-top:12px;padding:12px 14px;border-radius:8px;background:var(--bg);border:1px solid var(--line)}#res b.big{font-size:26px}
.tag{padding:2px 10px;border-radius:12px;font-weight:700;color:#fff}.High{background:var(--o)}.Medium{background:#E69F00;color:#000}.Low{background:var(--b)}
a{color:var(--b)}:focus-visible{outline:3px solid var(--o);outline-offset:2px}</style></head><body>
<header><h1>Customer Segmentation and Churn-Risk Score</h1><p>An explainable, rule-based way to decide which customers to contact first · 15 synthetic customers · currency assumed INR</p></header><main>
<div class="kpis"><div class="kpi"><span>CHURN</span><b>{churn_pct}%</b>{churned} of {n} customers</div><div class="kpi"><span>REVENUE LOST (MRR)</span><b>₹{mrr_lost}</b>of ₹{mrr}/month</div>
<div class="kpi"><span>HIGH-RISK CUSTOMERS</span><b>{high_n}</b>score 60 or more</div><div class="kpi"><span>EDGE CASES PASSED</span><b>{edge_pass}/{edge_cases}</b>incl. invalid inputs</div></div>
<section><h2>Recommendation</h2><p>Contact the <b>{high_n} High-risk customers</b> first, starting from the top of the priority list. Run two actions: a welcome-and-fix call for new, high-ticket accounts and a One-Year plan offer for established Month-to-Month customers. Keep committed long-term customers on a protect-not-discount track. {lost_share}% of lost revenue sits in the two Month-to-Month segments. Full memo: <a href="Recommendation_Memo.pdf">Recommendation memo (PDF)</a> · <a href="Recommendation_Memo.md">Markdown</a>.</p></section>
<section><h2>Segments and one retention action each</h2>{seg_t}<p class="note">Value tier compares a segment's average monthly charge with the company average. The high-value segment (Committed Long-Term) has no churn; the revenue that is leaking sits in the two Month-to-Month segments.</p><img src="assets/01_segments.png" alt="Customers and revenue per segment"></section>
<section><h2>Try the risk score</h2><p class="note">The same rules as <code>src/risk_score.py</code>, so you can check any customer by hand.</p><div class="calc">
<label>Contract<select id="c"><option>Month-to-Month</option><option>One Year</option><option>Two Year</option></select></label>
<label>Tenure (months)<input id="t" type="number" min="0" step="1" value="6"></label><label>Support tickets<input id="k" type="number" min="0" step="1" value="5"></label></div><div id="res" role="status" aria-live="polite"></div></section>
<section><h2>How the score works</h2><table><thead><tr><th>Factor</th><th>Points</th><th>Max</th></tr></thead><tbody><tr><td>Contract</td><td>Month-to-Month 40 · One Year 10 · Two Year 0</td><td>40</td></tr><tr><td>Tenure</td><td>≤ 6 months 30 · 7–12: 20 · 13–24: 10 · longer 0</td><td>30</td></tr><tr><td>Support tickets</td><td>5+: 30 · 3–4: 20 · 1–2: 10 · none 0</td><td>30</td></tr></tbody></table>
<p class="note">Bands: High ≥ 60 · Medium 35–59 · Low &lt; 35. Higher = more similar to customers who left; it is not a probability.</p><img src="assets/02_risk_score_breakdown.png" alt="Risk score broken into contract, tenure and ticket points for every customer"></section>
<section><h2>Which features and why</h2>{feat_t}</section>
<section><h2>Validation</h2><p>{edge_pass} of {edge_cases} edge and invalid-input cases pass, plus grid checks that the score stays between 0 and 100 and never moves the wrong way. Any High cut-off from 31 to 70 gives the same list, and {draws}% of 2,000 random re-weightings keep every churner above every retained customer.</p><img src="assets/03_sensitivity_and_ablation.png" alt="Cut-off sensitivity and factor ablation">
<p class="note warn"><b>Limits:</b> only 15 customers and no hold-out data, so the perfect in-sample separation is optimistic. Contract alone, and tickets alone, each separate the groups here, so the factors overlap and the data cannot show which adds accuracy. The score ranks customers; it does not prove cause.</p>{abl_t}<details><summary>All edge cases</summary>{edge_t}</details></section>
<section><h2>Contact-priority list</h2>{pri_t}<p class="note">Sorted by risk score, then monthly charge. All 15 customers are historical, so this shows the method; run it on current customers to get real targets.</p></section>
<p class="note">Code, tests and notebook are in the repository: <code>src/risk_score.py</code>, <code>tests/</code>, <code>notebooks/04_segmentation_and_risk_score.ipynb</code>.</p></main>
<script>
const CP={"month-to-month":40,"one year":10,"two year":0};
function pts(c,t,k){const tp=t<=6?30:t<=12?20:t<=24?10:0,kp=k>=5?30:k>=3?20:k>=1?10:0,cp=CP[c.toLowerCase()],tot=cp+tp+kp;return{cp,tp,kp,tot,band:tot>=60?"High":tot>=35?"Medium":"Low"}}
function upd(){const c=document.getElementById("c").value,t=parseFloat(document.getElementById("t").value),k=parseFloat(document.getElementById("k").value),r=document.getElementById("res");
 if(!(t>=0)||!(k>=0)||k!==Math.floor(k)){r.textContent="Enter tenure ≥ 0 and a whole number of tickets ≥ 0.";return}
 const s=pts(c,t,k);r.innerHTML=`<b class="big">${s.tot}</b> <span class="tag ${s.band}">${s.band}</span><br>= contract ${s.cp} + tenure ${s.tp} + tickets ${s.kp}`}
["c","t","k"].forEach(i=>document.getElementById(i).addEventListener("input",upd));upd();window.pts=pts;
</script></body></html>"""
fmt = dict(churn_pct=f"{100*S['churned']/S['n']:.1f}", churned=S["churned"], n=S["n"], mrr_lost=f"{S['mrr_lost']:,.2f}", mrr=f"{S['mrr']:,.2f}", high_n=S["high_n"], edge_pass=S["edge_pass"], edge_cases=S["edge_cases"],
           lost_share=f"{S['lost_share_m2m_pct']:.0f}", draws=f"{S['draws_auc1_pct']:.0f}", seg_t=table(seg_t), feat_t=table(feat), abl_t=table(abl), edge_t=table(edge), pri_t=table(pri_t))
out = HTML
for k, v in fmt.items(): out = out.replace("{" + k + "}", str(v))
(ROOT / "docs/index.html").write_text(out); (ROOT / "docs/.nojekyll").write_text("")
# memo PDF
md = (ROOT / "memo/Recommendation_Memo.md").read_text()
body = markdown.markdown(md, extensions=["tables"])
css = "body{font:12px/1.5 Calibri,Arial,sans-serif;margin:30px;color:#1b2430}h1{font-size:20px;color:#1F3A5F}h2{font-size:15px;color:#1F3A5F;margin-top:16px}table{border-collapse:collapse;width:100%;font-size:10px}th,td{border:1px solid #ccd;padding:4px 6px;vertical-align:top;text-align:left}th{background:#1F3A5F;color:#fff}"
(ROOT / "memo/_memo.html").write_text(f"<html><head><meta charset='utf-8'><style>{css}</style></head><body>{body}</body></html>")
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(); pg.goto("file://" + str(ROOT / "memo/_memo.html")); pg.pdf(path=str(ROOT / "memo/Recommendation_Memo.pdf"), format="A4", landscape=True, print_background=True, margin={"top": "12mm", "bottom": "12mm", "left": "10mm", "right": "10mm"}); b.close()
shutil.copy(ROOT / "memo/Recommendation_Memo.pdf", ROOT / "docs/Recommendation_Memo.pdf"); shutil.copy(ROOT / "memo/Recommendation_Memo.md", ROOT / "docs/Recommendation_Memo.md")
(ROOT / "memo/_memo.html").unlink(); print("site + memo pdf built")
