# Recommendation Memo — Who to contact first to reduce churn

**To:** Customer-retention team · **Date:** 13 December 2026 · **Basis:** 15 synthetic customers (currency assumed INR)

## Recommendation
Contact the **7 customers scoring 60 or more** (risk band High) first, working down `outputs/contact_priority_list.csv`, and run **two actions**: a welcome-and-fix call for new, high-ticket accounts, and a One-Year plan offer for established Month-to-Month customers. Leave committed long-term customers on a protect-not-discount track.

## Why
* Churn is 46.7% (7 of 15); the lost customers took ₹409.93 of monthly revenue (32.3% of MRR).
* **100% of the lost revenue sits in the two Month-to-Month segments**; all 7 Month-to-Month customers churned and none of the 8 annual or two-year customers did.
* The high-value segment is **Committed Long-Term**: 5 customers, ₹136.00 average per month, 54% of MRR, 0% churn. The priority there is keeping them, not discounting.

## Segments and one action each
| Segment | Customers | Churned | Avg monthly | Share of MRR | Value tier | Recommended action | Success measure |
|---|---|---|---|---|---|---|---|
| New & High-Friction | 4 | 100% | ₹50.00 | 16% | Standard | Welcome-and-fix call within 30 days of signup, with a priority support queue for anyone who raises 4+ tickets in the first 6 months. | 90-day retention; tickets per new customer |
| Established Month-to-Month | 3 | 100% | ₹70.00 | 16% | Mid value | Ask why first, then offer a One-Year plan before the next billing date (discount sized so annual revenue stays above the month-to-month level it replaces). | % moved to annual plans; churn in the 90 days after the offer |
| Committed Mid-Term | 3 | 0% | ₹60.00 | 14% | Standard | Renewal check-in about 60 days before the contract ends; resolve open tickets before the renewal conversation. | Renewal rate |
| Committed Long-Term | 5 | 0% | ₹136.00 | 54% | High value | Protect, don't discount: a named-contact renewal review with a non-price perk (extended support or early feature access). | Renewal rate; upgrade rate |

## The risk score in one paragraph
Score = contract (Month-to-Month 40, One Year 10, Two Year 0) + tenure (≤ 6 months 30, 7–12: 20, 13–24: 10, longer 0) + support tickets (5+: 30, 3–4: 20, 1–2: 10, none 0). High ≥ 60, Medium 35–59, Low < 35. Every score is a three-term sum, so a manager can say exactly why a customer is on the list.

## How far to trust it
* **Checked:** 31 of 31 edge and invalid-input cases pass; the score stays between 0 and 100 and behaves monotonically across a full input grid; any High cut-off from 31 to 70 produces the same list; 2,000 random re-weightings keep churners above retained customers in 100% of cases.
* **Not proven:** there is no hold-out data, so the perfect in-sample separation is optimistic. Contract type alone, and support tickets alone, each separate the groups here, so the factors overlap and we cannot show which one adds accuracy. Churned customers' tickets may be a symptom of unhappiness rather than a cause.
* **Sharp edges:** a Month-to-Month customer can never score below 40; one extra month of tenure at 13 can drop a One-Year customer from Medium to Low.

## Next steps
1. Run the score weekly on *current* customers (all 15 here have already been classified, so this list shows the method, not new targets).
2. Pilot the two offers against a comparison group and measure 90-day churn.
3. Collect at least 500 customers with churn dates, fit the score on 70% and test on 30%, then re-tune the points and cut-offs.
