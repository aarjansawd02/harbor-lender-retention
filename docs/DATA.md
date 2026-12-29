# Data dictionary

All dates are calendar dates. Amounts are illustrative USD. Each raw table accepts duplicates. Clean tables use integer primary keys named `id` and enforce links to a customer or loan.

| Table | Grain and fields |
|---|---|
| customers | One borrower. full_name is fictional, branch is a service area, joined is relationship start, consent allows contact, customer_value is assumed annual value. |
| loans | One contract. customer_id links to customers. product is Auto, Home or Personal. opened, maturity and nullable closed describe the term. apr is annual percentage points. is_index marks the original tracked loan. |
| payments | One recorded payment. loan_id links to loans. paid is the recording date. days_late is zero for an on-time payment. |
| complaints | One issue per customer_id and event ID, with filed date and topic. |
| interactions | One service event per customer_id and event ID, with occurred date and channel. |
| clean.history | One active customer per historical cutoff. Includes product, branch, consent, six features and binary churn. |
| clean.scores | One current score per active index borrower. risk is a probability, reasons stores three facts and signed log-odds contributions. action, cost and expected_value describe the proposal. Only the Review cohort receives a rank. |
| clean.decisions | One saved choice per customer_id. decision is Approved or Skipped, decided_at records time with timezone. |
| clean.report | A JSON summary of ingestion counts, validation scores, test metrics and selected model. |

## Reconciliation for seed 42

| Source | Raw | Duplicate copies | Invalid | Clean |
|---|---:|---:|---:|---:|
| Customers | 5,010 | 10 | 0 | 5,000 |
| Loans | 5,295 | 10 | 2 | 5,283 |
| Payments | 61,814 | 10 | 1 | 61,803 |
| Complaints | 6,544 | 10 | 0 | 6,534 |
| Interactions | 16,954 | 10 | 0 | 16,944 |

Fifty customers lack a branch. They remain under Unknown. Exact duplicates collapse. One orphan loan, one maturity before opening and one payment before origination are excluded. The additional 283 loans represent returns. Raw data stays available. Conflicting rows with the same key would fail the load.

## Time boundaries

The four historical cutoffs are January 1 and July 1 of 2023 and 2024. Each historical label has at least 180 days of follow-up before the next cutoff. The January 1, 2025 snapshot has no label.

The six model inputs are APR, remaining full 30-day months, elapsed full 30-day months since joining, count of recorded late payments, complaint count and contact count. Event counts use the 90 days immediately before the cutoff and exclude the cutoff itself. Aggregation precedes joins to avoid inflating counts. Future close dates only establish whether a loan was still open at the start of that day. Identifiers, consent, customer value, location and future outcomes never enter the model.

## Campaign follow-up

`clean.report.summary.outcomes_before` is the first day outside the verified outcome feed. It defaults to January 1, 2025 for older demo databases. A future ingestion process should advance it only after loading and checking all closures and replacement loans. Wall-clock time does not establish completeness.

The latest eligible closure is March 31, 2025. A borrower closing that day can still return through June 29. The [comparison](../retention/measurement.py) needs coverage up to, but excluding, June 30. It uses the [original churn label](../sql/labels.sql) for all 100 assigned to review and all 25 controls, preserving each assignment even after skips and consent changes. The estimated reduction is the control churn rate minus the review rate. The approximate 95% Newcombe interval combines Wilson score limits for two independent proportions. The small comparison group makes this estimate uncertain.

The shipped snapshot has no post-launch outcomes. Tests simulate follow-up in transactions that roll back. The dashboard shows no observed result until the required data exist.
