# Customer Segmentation and Churn-Risk Score

**EdVyro Data Analytics — Segmentation and Recommendation Model.**
Segments customers by behaviour and builds a transparent, rule-based churn-risk score that tells a retention team who to contact first, and what to offer.

**Live page (after you enable GitHub Pages):** `https://<your-username>.github.io/<repo-name>/`

## What is in the repository
| Requirement | Where |
|---|---|
| Analysis notebook (executed, with charts) | [`notebooks/04_segmentation_and_risk_score.ipynb`](notebooks/04_segmentation_and_risk_score.ipynb) |
| Segment table | [`outputs/segment_table.csv`](outputs/segment_table.csv) and [`outputs/segment_table.xlsx`](outputs/segment_table.xlsx) |
| Recommendation memo | [`memo/Recommendation_Memo.md`](memo/Recommendation_Memo.md) · [PDF](memo/Recommendation_Memo.pdf) |
| One retention action per segment (portfolio upgrade) | memo table and [`outputs/segment_recommendations.csv`](outputs/segment_recommendations.csv) |
| Risk score code + edge-case tests | [`src/risk_score.py`](src/risk_score.py) · [`tests/test_risk_score.py`](tests/test_risk_score.py) |
| Who to contact first | [`outputs/contact_priority_list.csv`](outputs/contact_priority_list.csv) |
| Web page with a try-it score calculator | [`docs/index.html`](docs/index.html) |

## The approach in four steps
1. **Choose features.** Contract type, tenure and support tickets go into the score (actionable, visible before churn, related to churn). Monthly charge is used to size the revenue at stake. Payment method, total charges, age and gender are left out, with reasons in the notebook.
2. **Segments.** Four rule-based segments: *New & High-Friction*, *Established Month-to-Month*, *Committed Mid-Term*, *Committed Long-Term*.
3. **Score.** `risk score = contract (max 40) + tenure (max 30) + support tickets (max 30)`; High ≥ 60, Medium 35–59, Low < 35. Every score is a three-term sum, so it can be explained to a manager.
4. **Validate.** 20 hand-calculated edge cases and 11 invalid-input cases, grid checks that the score stays within 0–100 and moves the right way, cut-off and weight sensitivity, and an ablation of each factor.

## Results (15 synthetic customers)
* 7 of 15 customers churned (46.7%), taking ₹409.93 of ₹1,269.85 monthly revenue.
* All lost revenue sits in the two Month-to-Month segments; **Committed Long-Term** is the high-value segment (5 customers, ₹136 average, 54% of revenue, no churn) — protect it, don't discount it.
* The 7 customers scoring 60 or more are the first to contact.

## Limits (please read)
* Only 15 customers and **no hold-out data**, so the perfect in-sample separation is optimistic and must not be quoted as real-world accuracy.
* Contract type alone, and support tickets alone, each separate churners from retained customers here, so the factors overlap and the data cannot show which one adds accuracy.
* The score ranks customers by similarity to those who left; it is not a probability and does not show cause.
* Currency is assumed to be INR (EdVyro field guide).

## Run it yourself
```bash
pip install -r requirements.txt
python tests/test_risk_score.py     # edge cases and property checks
python src/analysis.py              # regenerates tables, charts, memo
./run_all.sh                        # everything, including the notebook and the web page
```
Data: `data/raw/customer_churn_sample.csv` (EdVyro). Scored output: `data/processed/customers_scored.csv`.

## Deploy to GitHub (3 minutes)
1. Create a new **public** repository (for example `EdVyro-Churn-Segmentation-Risk-Score`) and upload everything in this folder, including the hidden `.github` and `docs` folders. Drag and drop in the browser works if you unzip first.
2. *Settings → Pages → Build and deployment → Deploy from a branch → `main` → `/docs` → Save.* The live page appears after about a minute.
3. Submit the repository URL as your one link; everything the task asks for is inside it.
4. Open the link in a private/incognito window to confirm it loads without a login.
