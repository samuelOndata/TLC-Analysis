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
# 2. dbt in its own virtualenv (avoids dependency conflicts with Airflow).
#    The dbt project itself is bind-mounted by docker-compose at /opt/airflow/dbt.
# ------------------------------------------------------------
COPY engineering/dbt/requirements.txt /tmp/dbt-requirements.txt
RUN python -m venv /home/airflow/dbt-venv \
 && /home/airflow/dbt-venv/bin/pip install --no-cache-dir -r /tmp/dbt-requirements.txt \
 && mkdir -p /home/airflow/.local/bin \
 && ln -sf /home/airflow/dbt-venv/bin/dbt /home/airflow/.local/bin/dbt
 
# ------------------------------------------------------------
# 3. Make both packages importable / executable
# ------------------------------------------------------------
ENV PYTHONPATH="/opt/airflow:${PYTHONPATH}"