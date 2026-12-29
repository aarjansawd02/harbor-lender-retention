# Ten questions about borrower churn

These SQL results use four historical cutoffs from January 2023 to July 2024. Each observation is an active borrower at one cutoff. A borrower may appear several times. The data are synthetic. Differences describe associations only. Changes are in percentage points (pp).

[Run the queries](../sql/analysis.sql)

## 1. How has churn changed since the last observation?

Churn was 8.45% in July 2024, a change of +0.56 percentage points from the previous cutoff.

| Cutoff | Borrowers | Churn | Change |
| --- | --- | --- | --- |
| 2023-01-01 | 5000 | 8.26% | — |
| 2023-07-01 | 4509 | 7.92% | -0.34 pp |
| 2024-01-01 | 4085 | 7.88% | -0.04 pp |
| 2024-07-01 | 3694 | 8.45% | +0.56 pp |

## 2. Which loan types have the most churn?

Personal loans had the highest churn rate at 10.20% and accounted for 673 of 1,404 losses.

| Product | Observations | Losses | Churn |
| --- | --- | --- | --- |
| Personal | 6595 | 673 | 10.20% |
| Auto | 5945 | 459 | 7.72% |
| Home | 4748 | 272 | 5.73% |

## 3. Which branches have the highest churn at each cutoff?

The highest observed branch rates were North in Jan 2023 (9.03%), South in Jul 2023 (9.22%), East in Jan 2024 (8.57%), Central in Jul 2024 (9.83%). Records with an unknown branch are excluded.

| Cutoff | Branch | Borrowers | Churn | Rank |
| --- | --- | --- | --- | --- |
| 2023-01-01 | North | 963 | 9.03% | 1 |
| 2023-01-01 | West | 992 | 8.87% | 2 |
| 2023-01-01 | Central | 1005 | 8.26% | 3 |
| 2023-01-01 | South | 984 | 8.13% | 4 |
| 2023-01-01 | East | 1006 | 6.86% | 5 |
| 2023-07-01 | South | 879 | 9.22% | 1 |
| 2023-07-01 | Central | 906 | 8.72% | 2 |
| 2023-07-01 | East | 924 | 8.33% | 3 |
| 2023-07-01 | North | 866 | 6.81% | 4 |
| 2023-07-01 | West | 892 | 6.73% | 5 |
| 2024-01-01 | East | 840 | 8.57% | 1 |
| 2024-01-01 | North | 791 | 8.09% | 2 |
| 2024-01-01 | South | 783 | 7.79% | 3 |
| 2024-01-01 | Central | 817 | 7.59% | 4 |
| 2024-01-01 | West | 814 | 7.25% | 5 |
| 2024-07-01 | Central | 743 | 9.83% | 1 |
| 2024-07-01 | East | 750 | 8.93% | 2 |
| 2024-07-01 | West | 743 | 8.21% | 3 |
| 2024-07-01 | South | 710 | 7.89% | 4 |
| 2024-07-01 | North | 712 | 7.30% | 5 |

## 4. Does churn vary with customer tenure?

Churn ranged from 7.38% to 8.19% across tenure groups. The groups differ substantially in size.

| Tenure band | Observations | Churn |
| --- | --- | --- |
| Under 1 year | 447 | 7.38% |
| 1-3 years | 9817 | 8.19% |
| 3+ years | 7024 | 8.07% |

## 5. Does complaint frequency matter?

Churn was 4.95% with no complaints and 56.69% with three or more. Only 157 observations were in that last group.

| Complaints | Observations | Churn |
| --- | --- | --- |
| 0 | 12879 | 4.95% |
| 1 | 3504 | 12.79% |
| 2 | 748 | 30.75% |
| 3+ | 157 | 56.69% |

## 6. How does churn vary with late payments?

Churn rose from 5.51% with on-time payments to 25.78% with three late payments.

| Late | Observations | Churn |
| --- | --- | --- |
| 0 | 11275 | 5.51% |
| 1 | 4799 | 11.13% |
| 2 | 1086 | 19.89% |
| 3 | 128 | 25.78% |

## 7. Do borrowers without recent contact leave more frequently?

Borrowers without recent contact had 7.99% churn versus 8.23% with contact. This comparison cannot establish the effect of a call.

| Recent contact | Observations | Churn |
| --- | --- | --- |
| False | 7786 | 7.99% |
| True | 9502 | 8.23% |

## 8. How does churn compare within each product for rates at or above 12% versus below 12%?

Auto loans had 10.76% churn at or above 12% APR versus 6.72% below 12%. Home loans had only one APR band, so there is no within-product comparison. Personal loans had 11.99% churn at or above 12% APR versus 7.56% below 12%.

| Product | APR ≥ 12% | Observations | Churn |
| --- | --- | --- | --- |
| Auto | False | 4467 | 6.72% |
| Auto | True | 1478 | 10.76% |
| Home | False | 4748 | 5.73% |
| Personal | False | 2658 | 7.56% |
| Personal | True | 3937 | 11.99% |

## 9. What share of lost customers had consented to contact?

At the latest historical cutoff, 76.60% of borrowers who later left had consented to contact.

| Cutoff | Consent share |
| --- | --- |
| 2023-01-01 | 79.66% |
| 2023-07-01 | 78.71% |
| 2024-01-01 | 72.67% |
| 2024-07-01 | 76.60% |

## 10. How much assumed annual customer value was associated with churn?

Departures across all four cohorts represented $2,822,700 in assumed annual customer value. This is neither a measured loss nor a recoverable amount.

| Cutoff | Assumed annual value |
| --- | --- |
| 2023-01-01 | $840,460 |
| 2023-07-01 | $682,835 |
| 2024-01-01 | $656,156 |
| 2024-07-01 | $643,249 |
