# Harbor project acceptance review

These ten checks connect the campaign requirements to the implementation and results from the seeded demo.

| Stage | Evidence and acceptance result |
|---|---|
| 1. Business problem | [One-page plan](BUSINESS.md) defines the loss event, 90-day return window, consent requirement, monthly limit of 100, action costs and measurement plan. |
| 2. Data generation | [Seeded generator](../retention/data.py) produces 5,000 fictional borrowers across five source tables. Missing branches, duplicates, an orphan loan and invalid dates are intentional. |
| 3. Cleaning and checks | [Raw](../sql/raw.sql) and [clean](../sql/clean.sql) schemas separate ingestion from constrained records. All ten [SQL checks](../sql/checks.sql) returned zero violations. [Reconciliation](DATA.md) accounts for 50 duplicate copies, three rejected records and 50 retained customers with unknown branches. |
| 4. SQL analysis | [Ten questions](../sql/analysis.sql) use joins, common table expressions and window functions. The [findings](FINDINGS.md) and Overview show results, denominators and interpretation. |
| 5. Time boundaries | [Features](../sql/features.sql) use events in the 90 days before a cutoff. [Labels](../sql/labels.sql) look for early closure in the following 90 days, allowing 90 more days for a replacement. Tests cover the cutoff day and return boundary. |
| 6. Model comparison | [Training](../retention/model.py) selects by January 2024 validation AP, tests on July 2024 and refits for January 2025. [Metrics](../README.md#what-the-model-found) include precision and recall at 100, trapezoidal PR-AUC and average precision separately for both models. |
| 7. Explanations and actions | Tests reconstruct both models’ probabilities from SHAP contributions and verify three ordered facts and the action for each of 3,313 active loans. [Local generation](../retention/wording.py) checks SQL facts and signed contributions. Two Qwen cases passed live checks, including a mix of positive and negative influences. |
| 8. Estimated impact | [Planner](../retention/impact.py) shows costs, break-even and alternative success assumptions. [Follow-up](../retention/measurement.py) compares the original 100 review assignments with 25 random controls. A rollback-only test verifies the calculation and reporting gate. |
| 9. Dashboard | [Streamlit](../dashboard.py) provides an overview, searchable queue, individual review and planner. A decision rechecks consent, queue eligibility and cost. Only approved cases appear in an export. The application has no message sender. |
| 10. Handover | [Setup and limitations](../README.md), [data dictionary](DATA.md), [offline two-minute tour](../demo/index.html), [presenter script](DEMO.md), [Compose configuration](../compose.yaml) and [tests](../tests/) are included. |

## Verification

- The [portfolio checks](../tests/test_portfolio.py) retrain both models on historical snapshots, reproduce the ranking comparison and check both campaign scenarios. The optional live Qwen test runs separately. Ollama transport uses simulated tests.
- The browser check covered playback, pause, chapter changes, the 2-minute endpoint and the SQL results view.
- The [CI workflow](../.github/workflows/ci.yml) checks the generated SQL report and standalone tour against their repository copies. See the [runbook](RUNBOOK.md) for the separate live model check.
- The current dataset ends at launch. The $13,724 full-queue estimate assumes 20% success. No observed retention improvement can be reported. Production use would require real follow-up, access controls and independent validation.
