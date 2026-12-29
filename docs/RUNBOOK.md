# Running Harbor locally

[Project overview](../README.md) · [Campaign rules](BUSINESS.md) · [Data dictionary](DATA.md)

Use a dedicated synthetic database. The Windows and Docker options keep separate databases and decisions. Both serve the dashboard at [127.0.0.1:8501](http://127.0.0.1:8501) by default. Run the commands from the repository root.

## Docker Compose

Start Docker with Linux containers and Compose v2. The first run downloads dependencies, loads PostgreSQL 16, trains both models and starts Streamlit when the pipeline succeeds.

```sh
docker compose up --build -d --wait --wait-timeout 180
docker compose logs pipeline
docker compose exec -T dashboard python -m pytest -q
```

The database stays on the Compose network. The default password is public and intended only for this local demo. Optionally copy [.env.example](../.env.example) to `.env` before the first run. Set `DASHBOARD_PORT=18501` to avoid conflicts with a running Windows dashboard. Changing the password in the environment does not change an initialized database.

- **Check startup** with `docker compose ps -a`. A pipeline exit code of 0 means initialization completed. If startup takes longer than the wait timeout, check `docker compose logs pipeline dashboard` before retrying.
- **Stop** with `docker compose down`. The named volume persists, and initialization skips a completed campaign so decisions survive restarts.
- **Start a fresh campaign** after stopping the stack with `docker compose -p harbor2 up --build -d --wait --wait-timeout 180`. Use the same `-p harbor2` for subsequent commands, including shutdown.
- **Run the ten queries** with `docker compose exec -T db psql -v ON_ERROR_STOP=1 -U retention -d retention < sql/analysis.sql` in a POSIX shell. In PowerShell use `Get-Content -Raw sql/analysis.sql | docker compose exec -T db psql -v ON_ERROR_STOP=1 -U retention -d retention`.

## Windows without Docker

Install Python 3.12 with pip. The setup script installs dependencies including a bundled PostgreSQL server. You can specify a Python executable with `-Python`.

```powershell
.\scripts\setup-local.ps1
.\scripts\run-local.ps1 start
```

In another terminal run `.\scripts\run-local.ps1 test` or stop both services with `.\scripts\run-local.ps1 stop`. PostgreSQL listens on loopback port 15439. Python packages, the database, the Windows-encrypted password, backups and optional model weights stay under `.runtime`, excluded from Git and Docker builds.

### Backup and recovery

Run `.\scripts\run-local.ps1 backup` to save a timestamped PostgreSQL dump in `.runtime\backups`. To recover into a **fresh, empty** installation, run setup and then `.\scripts\run-local.ps1 restore -BackupPath .\path\to\campaign.dump` before the first start. Restore uses a transaction and aborts if the campaign schemas already exist. Use only trusted dumps. The database password is bound to the Windows account and machine. When transferring a project between PCs, use the source and a dump, then rebuild the runtime. Avoid syncing a live PostgreSQL data folder across machines.

## Campaign planner

Compare the full consented queue, approved cases or pending cases. The slider changes only the local scenario. Expected losses prevented equal the sum of predicted risks multiplied by assumed success. The break-even rate equals total action costs divided by risk-weighted customer value. Estimates use annual USD values and do not measure actual impact. The history shows UTC timestamps for decisions in the consented queue. The CSV includes approved actions and customer IDs, omits names and scores, and reflects consent when the page loaded. Refresh before exporting.

**How will we know if outreach helped?** compares the originally assigned groups. It withholds results while the follow-up period is incomplete. See [measurement details](DATA.md#campaign-follow-up).

## Manager materials

Under **Overview**, open **Two-minute manager demo**, enable **Show the walkthrough** and press **Play tour** to start the narration. **Mute** keeps the captions and slides running. The six chapters, captions and audio are embedded in the downloadable [demo/index.html](../demo/index.html) for offline playback. The [recording](../retention/tour.mp3) describes the seeded campaign. If you change the simulation, review the narration and captions before regenerating the tour. [DEMO.md](DEMO.md) is the companion presenter script.

Open **Ten questions about historical churn** on the same page to view or download a result. Regenerate both standalone files with `.\scripts\run-local.ps1 publish`. The report uses the same [SQL](../sql/analysis.sql) as the dashboard. The tour assumes the example campaign and includes no customer names or IDs.

To regenerate the materials in a Docker installation, use the following commands. They overwrite the two generated files in your working tree.

```sh
docker compose exec -T dashboard python -m retention.publish
docker compose cp dashboard:/app/docs/FINDINGS.md ./docs/FINDINGS.md
docker compose cp dashboard:/app/demo/index.html ./demo/index.html
```

## Publish the tour on GitHub Pages

The optional [Publish narrated tour workflow](../.github/workflows/tour.yml) copies only `demo/index.html` to the site's `index.html`. The file contains synthetic figures, captions and an embedded MP3. The Streamlit dashboard, database and model stay local.

1. After pushing the project to your own GitHub repository, open **Settings → Pages**. Choose **GitHub Actions** as the source.
2. Open **Actions → Publish narrated tour → Run workflow**. Choose `main` and run it when you want the tour to be public. This replaces the Pages site for that repository.
3. Open the deployment URL from the completed workflow. Check **Play tour** and the chapter controls, then add the verified URL to the repository's **About** section.

Pushes and pull requests run tests only. To update the hosted tour, regenerate it, commit the changes and run the workflow again. See [GitHub's Pages workflow guide](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages) for deployment settings.

## Local manager summaries

In **Review customer**, select a borrower and click **Generate summary**. The result identifies its source. Qwen runs locally on CPU, using a separate llama.cpp container. No paid service or API key is required. The selected explanation stays in the current Streamlit session. Generating text never approves outreach or alters a score.

For the native Windows app, start Docker Desktop and run the following from the project folder.

```powershell
.\scripts\setup-llm.ps1
.\scripts\run-local.ps1 test-llm
```

The setup script downloads the [Qwen2.5 0.5B Instruct GGUF](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF) Q4_K_M file (491 MB) into `.runtime\models` and checks its SHA-256 before serving it. The [llama.cpp server](https://github.com/ggml-org/llama.cpp/tree/master/tools/server) image is pinned by digest. Windows connects at `127.0.0.1:18081`. With the weights installed, the Windows launcher attempts to start the model alongside the dashboard. The model is shared with Compose. Stop it separately with `docker compose stop llm` when neither dashboard needs it.

For a container-only deployment, first run `.\scripts\setup-llm.ps1 -DownloadOnly` on Windows, then use `docker compose --profile ai up --build -d --wait --wait-timeout 180`. The dashboard connects directly to `llm:8080`. Run `docker compose exec -T dashboard python -m retention.check_llm` for a live test and `docker compose --profile ai down` to stop the stack. The live test fails on template output. It exercises the first eligible borrower and, if available, a borrower with mixed risk directions.

### What gets checked

1. Re-read consent, review eligibility, the saved three SHAP contributions and the original SQL features at the cutoff. Suppress generation if the facts disagree.
2. Build a JSON schema of allowed sentences from the verified values, grouped by whether each factor raises, lowers or leaves risk unchanged. The model chooses wording within that vocabulary. No borrower name, identifier, raw record, recommendation or approval is included.
3. Check every returned group and sentence against the allowed set. If the model times out, returns malformed data or changes a fact, show a labeled template with a warning. Check `docker compose logs --tail 30 llm` and run `.\scripts\setup-llm.ps1` to diagnose a missing service.

An existing local Ollama server is also supported via `$env:OLLAMA_MODEL` before launch. Select a locally installed model with structured output support. The Ollama adapter has mocked transport tests. The default Qwen service has a live integration test.
