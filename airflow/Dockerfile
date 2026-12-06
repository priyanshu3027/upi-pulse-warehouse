FROM apache/airflow:3.4.0-python3.12

# The base image already ships the Amazon, Snowflake and common-sql providers,
# pinned to versions tested with this Airflow release, so nothing is added to
# Airflow's own environment.

# dbt lives in its own virtualenv. Its dependency pins (including its own
# Snowflake connector) then never have to agree with Airflow's.
COPY dbt/requirements.txt /tmp/dbt-requirements.txt
RUN python -m venv /opt/airflow/dbt-venv \
    && PIP_USER=false /opt/airflow/dbt-venv/bin/pip install --no-cache-dir -r /tmp/dbt-requirements.txt

ENV DBT_PROFILES_DIR=/opt/airflow/dbt \
    # Keep dbt's build artefacts out of the bind-mounted project directory.
    DBT_TARGET_PATH=/tmp/dbt/target \
    DBT_LOG_PATH=/opt/airflow/logs/dbt \
    DBT_SEND_ANONYMOUS_USAGE_STATS=False
