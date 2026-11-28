# ============================================================
# Custom Airflow image for NYC Taxi Insight Hub
# Extends the official image with ingestion + dbt
# ============================================================
FROM apache/airflow:2.9.0-python3.12

# ------------------------------------------------------------
# 1. Ingestion dependencies + package
# ------------------------------------------------------------
COPY ingestion/requirements.txt /tmp/ingestion-requirements.txt
RUN pip install --no-cache-dir -r /tmp/ingestion-requirements.txt
COPY --chown=airflow:root ingestion /opt/airflow/ingestion

# ------------------------------------------------------------
# 2. dbt dependencies + project  (Phase 3)
# ------------------------------------------------------------
# COPY engineering/dbt/requirements.txt /tmp/dbt-requirements.txt
# RUN pip install --no-cache-dir -r /tmp/dbt-requirements.txt
# COPY --chown=airflow:root engineering/dbt /opt/airflow/dbt

# ------------------------------------------------------------
# 3. Make both packages importable / executable
# ------------------------------------------------------------
ENV PYTHONPATH="/opt/airflow:${PYTHONPATH}"