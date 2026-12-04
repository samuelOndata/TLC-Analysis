# AI assistant regression tests

These focused tests protect the recent chat fixes: greetings should not call the
LLM or database, explicit borough questions should retain their grouping, the
revenue fast path must use approved monthly aggregates, and query failures must
remain safe for users while logging useful server-side detail.

Install the test dependencies from the project root:



```sh
python -m venv .venv
```

Activate the environment for your shell:

```powershell
.\.venv\Scripts\Activate.ps1
```

```bash
source .venv/bin/activate
```

Then install dependencies and run the offline regression suite (the live test is skipped unless enabled):

```sh
python -m pip install -r tests/requirements.txt
python -m pytest -q
```

Run the live API smoke check after starting the stack and Ollama:

```powershell
$env:AI_E2E = "1"
python -m pytest tests\e2e -q
```

On Linux/macOS (Bash):

```bash
AI_E2E=1 python -m pytest tests/e2e -q
```

The live check exercises the request path through the API, configured model,
PostgreSQL, and approved revenue aggregate. It does not create or publish a
Superset dashboard. The case matrix and a sample run summary are in
[`evaluation_pack.md`](evaluation_pack.md) and [`sample_test_output.txt`](sample_test_output.txt).

Run the full-project smoke after starting the complete Compose stack:

```powershell
$env:PROJECT_E2E = "1"
python -m pytest tests\e2e\test_full_project_smoke.py -q
```

On Linux/macOS (Bash):

```bash
PROJECT_E2E=1 python -m pytest tests/e2e/test_full_project_smoke.py -q
```

This checks a TLC landing object in MinIO, Airflow health and DAG discovery, the Next.js and FastAPI
health paths, non-empty Bronze/Silver/Gold/Analytics layers, all six imported
Superset dashboards, supported visualization types, and one KPI plus one
supporting chart query from each dashboard. It also compares an October 2024
revenue result from Superset SQL Lab with the live assistant response. It does not re-run the six-month
historical backfill or modify warehouse data. Superset records the SQL Lab query
in its metadata database, and the API keeps a temporary in-memory draft. This
is an end-to-end smoke over the populated project state, not a clean-room
ingestion-duration test.

The evaluation pack currently has 22 cases. Cases that use mocked model or
Superset responses are marked as unit/integration checks; the live model and
database path has its own explicitly enabled smoke test.
