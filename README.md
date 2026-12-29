# Harbor · Borrower retention

**Who should a lending team call when it has 100 slots and 2,582 borrowers have agreed to be contacted?**

Harbor ranks borrowers by the risk of losing their business, shows what drove each score and gives a manager the final say on outreach. It runs locally on 5,000 fictional customers, from the first SQL quality check to the last approval.

[Two-minute narrated tour](#watch-the-tour) · [Run the dashboard](#run-the-dashboard) · [Model comparison](#what-the-model-found) · [Ten SQL findings](docs/FINDINGS.md)

![Harbor's synthetic backtest and first review case. Churn was 36% in the top 100 and 8.3% overall. A personal loan with three complaints is flagged for a support call.](docs/harbor.svg)

**Python 3.12** · PostgreSQL 16 · pandas · scikit-learn · XGBoost · SHAP · Streamlit · Docker Compose

## Watch the tour

Use **Code → Download ZIP**, extract the folder and open [demo/index.html](demo/index.html) in a browser. Select **Play tour**. Narration, captions and all six chapters work offline. GitHub’s file viewer displays the source. A [presenter script](docs/DEMO.md) is also available.

## What the model found

In the July 2024 backtest, **36 of the top 100** borrowers left. A random selection of 100 from the same consenting population would average about eight departures (239 of 2,869). That’s **4.3× the baseline churn rate**. The capacity limit still leaves 203 departures outside the top 100.

A departure means closing the original loan early in the next 90 days without taking a replacement loan within 90 days of closure. The evaluation uses consenting borrowers before applying the campaign’s cost filter or reserving controls.

| Model | Validation AP | Precision@100 | Recall@100 | PR-AUC | Test AP |
|:--|--:|--:|--:|--:|--:|
| **Logistic regression** | **26.8%** | 36.0% | 15.1% | **25.9%** | **26.1%** |
| XGBoost | 25.8% | **37.0%** | **15.5%** | 24.2% | 24.4% |

**Why keep logistic regression?** It won on the selection metric, average precision (AP), in January 2024. XGBoost found one more departure in July’s top 100. Switching based on that result would use the test month for model selection. The last four columns report July results. [Evaluation code](retention/model.py) computes trapezoidal PR-AUC and average precision separately.

## How a score becomes a decision

1. **Build a point-in-time snapshot.** [PostgreSQL](sql/clean.sql) separates raw and clean data. [Features](sql/features.sql) use only information available at the cutoff. [Training labels](sql/labels.sql) require 180 days of follow-up to capture late returns.
2. **Choose the queue.** On January 1, 2025, 3,313 original loans were open. Of those, 2,582 borrowers had consented. Harbor filters for positive expected value, ranks by risk and randomly assigns 25 of the top 125 to usual service. The remaining 100 go to review.
3. **Explain the first case.** Three complaints, three late payments and a 15.32% APR drive the score. The [action rules](docs/BUSINESS.md) give complaints priority, so the manager sees a proposed $12 support call and can ask whether the issues were resolved.
4. **Keep a person in control.** An [optional local Qwen model](retention/wording.py) phrases three verified SHAP contributions. It receives no name or ID. Invalid output falls back to a template. [Saving a decision](retention/db.py) rechecks consent and prevents duplicates. Harbor sends no messages and makes no lending decisions.

### Would the calls pay for themselves?

The [planner](retention/impact.py) estimates annual value retained for each borrower as risk × annual customer value × assumed success rate, then deducts action cost. All dollar amounts are illustrative.

| Assumed share of predicted losses prevented | Cost of all 100 actions | Estimated net value |
|:--|--:|--:|
| 10% | $1,254 | $6,235 |
| 20% | $1,254 | $13,724 |

**Actual impact is unknown.** The data end at launch. After 180 days, the [follow-up analysis](retention/measurement.py) compares churn across the original assignments, including skipped cases. With just 25 controls, the estimate could be imprecise.

## Run the dashboard

From the repository root, start Docker Compose v2 with Linux containers. The first run creates PostgreSQL tables, generates the data and trains both models. No API key or LLM download is required.

```sh
docker compose up --build -d --wait --wait-timeout 180
```

Open [Harbor on port 8501](http://127.0.0.1:8501). In **Customer queue**, open rank 1 and select **Generate summary**. In **Campaign planner**, select **Full queue** and lower the success rate from 20% to 10%.

```sh
# Retrain on the historical snapshots and print the published figures
docker compose exec -T dashboard python -m pytest -q -s tests/test_portfolio.py

# Run the complete suite, then stop while preserving saved decisions
docker compose exec -T dashboard python -m pytest -q
docker compose down
```

[Continuous integration](.github/workflows/ci.yml) runs the tests on a fresh database and compares the regenerated report and narrated tour with the checked-in files. The [runbook](docs/RUNBOOK.md) covers Windows setup, optional local inference, backups and [hosting the tour](docs/RUNBOOK.md#publish-the-tour-on-github-pages).

## Repository guide

| Folder | Contents |
|---|---|
| [retention/](retention/) | Data generation, scoring, explanations and campaign measurement |
| [sql/](sql/) | Schemas, checks, analysis, features and labels |
| [tests/](tests/) | Database, model, UI and reproducibility checks |
| [scripts/](scripts/) | Windows setup, local launch and optional Qwen setup |
| [demo/](demo/) | Self-contained narrated walkthrough |
| [docs/](docs/) | Business rules, findings, data dictionary and runbook |

## Limits

The [generator](retention/data.py) deliberately makes complaints predictive. Borrowers can appear at multiple dates, so the backtest measures future behavior within the same portfolio. Calibration and fairness remain unvalidated. The dashboard has no authentication or reviewer identities. Keep it local and use synthetic data only.

[Data dictionary](docs/DATA.md) · [Campaign rules](docs/BUSINESS.md) · [Acceptance checks](docs/AUDIT.md)
