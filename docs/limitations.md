# Limitations and remaining verification

This page separates limitations in the data/product from evidence still to be collected for the submission. Automated test results are recorded in [`tests/sample_test_output.txt`](../tests/sample_test_output.txt); add presentation screenshots only to the placeholders in [`evidence_checklist.md`](evidence_checklist.md).

## Data and interpretation

- The demonstration data is NYC TLC Yellow Taxi only. The six-month backfill is configured for October 2024 through March 2025; a manually selected April 2025 month is being used as an additional monthly-pipeline check. This does not represent all NYC mobility services.
- The records contain no rider or driver identity. They cannot establish individual behavior, wait time, cancellations, driver earnings, or profitability.
- Trip volume is a proxy for recorded activity, not direct evidence of demand, unmet need, service coverage, or service quality.
- Cash tips are not reliably recorded. Tip metrics describe recorded card tips and do not represent all tips paid.
- There is no holiday calendar; demand aggregates cannot identify public holidays.
- Estimated emissions remain NULL until a documented factor is selected and applied. Emissions are not directly measured by these trip records.
- TLC data may contain errors or missing/implausible values. File checks establish basic file integrity, not trip-level truth.
- The project uses pickup and drop-off timestamps as supplied and does not convert them to another timezone.

## Pipeline and warehouse boundaries

- If a Bronze load fails after a trip object lands in MinIO, a retry can download the source again rather than resume from the landed object.
- A changed source checksum creates a new batch. The incremental dbt strategy for replacing a previously processed source month needs a full-refresh/backfill procedure and runtime evidence before revised months are trusted.
- Duplicate ranking is performed in the intermediate model's selected rows. Verify that the policy meets the desired cross-batch duplicate behavior before claiming global deduplication.
- The monthly `approved_for_decisions` flag is a business-data gate based on manifest/fact reconciliation and the configured valid-rate threshold. It is separate from dbt test status. Analytics publication is gated on the core dbt tests passing.
- A six-month source run has significant resource demand. dbt concurrency defaults to one to reduce simultaneous warehouse work; available RAM, disk, and Docker/WSL stability still constrain the run.
- An April 2025 monthly run ingested 3,970,553 rows, built all 11 core models, and passed all 59 core tests on retry. Analytics publication failed when PostgreSQL could not sync a WAL segment; Docker VM logs show ext4 write I/O errors on `/dev/sdd`, including a superblock write error. At 16:58 C: had only 1.87 GB free and Docker's data VHDX measured about 125.35 GB. This makes low host disk space the leading cause, though historical free-space evidence is unavailable and no matching Windows disk/NTFS event was found. The first publication attempt did not reach docs generation. Docker Desktop later restarted and Compose stop/delete requests removed the containers, while the four named project volumes remained. After the user restarted the stack, PostgreSQL completed WAL recovery and its immediate checkpoint in 0.083 seconds and accepted connections. At 17:13 UTC the manual Airflow run was active again: all 59 core tests had passed and `publish_analytics` attempt 2 was processing its first aggregate; docs remained pending. C: free space had increased to 10.16 GB, still limited. The current retry is not yet complete, and PostgreSQL readiness does not prove every warehouse table is intact. Preserve volumes, keep monitoring this attempt, and free several tens of GB before another heavy run. See the [evaluation pack](../tests/evaluation_pack.md).

## Assistant and Superset boundaries

- The assistant only uses the approved metric catalogue and read-only Analytics role. Some metric/dimension combinations still query row-level `analytics.certified_trips` and can exceed the configured 8-second statement timeout. Faster aggregate paths currently cover trips demand and selected full-month TLC-reported revenue queries.
- Chat history and unpublished draft references are in memory and reset when `ai-app` restarts. Compose binds the app locally and does not provide user authentication.
- Ollama runs on the host; model availability, model quality and response time depend on the locally installed model and machine resources.
- Creating a Superset draft requires a manually configured limited chart-builder account and dataset ID. Only supported templates become Superset chart drafts; other supported answers remain chat previews. Draft creation does not publish; publication needs explicit confirmation.
- A dashboard ZIP is available, but chart rendering can depend on the target Superset version and installed visualization plugins. Import and inspect all charts in the target environment.

## Evidence still to capture for submission

The repository includes a 22-case Q10 evaluation matrix, offline test instructions and sample output, generated dbt documentation, a Gold star-schema diagram, prompt-variant observations, and a cross-surface reconciliation record. The automated full-project smoke passed against the populated local stack. Final demonstration evidence still to add:

1. Clean Compose startup with all services healthy and the resource requirements observed on the demonstration machine.
2. A fresh successful ingestion, an idempotent rerun, and one recoverable ingestion failure with the relevant Airflow logs.
3. Confirm the successful Analytics publication and docs generation for April 2025. The restarted `dbt_test_month` task has passed all 59 tests; the first interrupted attempt is not a passing end-to-end pipeline result.
4. A post-import browser review of all six dashboards and their filters. The smoke test validates chart types and representative KPI/supporting queries, but does not replace visual review of every chart.
5. A rendered Superset dashboard/KPI screenshot matching the completed SQL Lab reconciliation in [`metric_reconciliation_record.md`](metric_reconciliation_record.md).
6. The exploratory three-prompt comparison is recorded in [`prompt_variants.md`](prompt_variants.md); it is not a statistically reliable benchmark or a complete prompt matrix.
7. Lecturer-requested presentation evidence (screenshots and demo video or live walkthrough); see the blank slots in [`evidence_checklist.md`](evidence_checklist.md).
8. Regenerate and extract-check the portable source archive after final edits.

## Automated evaluation status

At the last recorded automated verification, the offline Python/API suite passed 27 tests and skipped 3 live tests; the live assistant/full-project smoke passed 3 tests; and a standalone dbt run passed 59/59 data tests. These historical results are documented in [`tests/sample_test_output.txt`](../tests/sample_test_output.txt) and do not replace the interrupted April 2025 run's test gate. Re-run and record the interrupted run's remaining stages after checking the restarted stack. Consult the [documentation index](README.md) and root [README](../README.md) for setup and submission steps.
