"""
### UPI Pulse ELT

PhonePe Pulse open data → S3 → Snowflake → dbt.

For each dataset:

1. **land_to_s3** lists the source repository, compares it with a manifest in
   the bucket, and copies only new or revised files to S3.
2. **create_raw_table** makes sure the raw table exists.
3. **copy_into_raw** loads the files Snowflake has not loaded before (`COPY INTO`).

Then, once for the whole run:

4. **dbt_source_freshness** fails the run if the source has stopped delivering.
5. **dbt_build** runs seeds, models and tests in dependency order. A failing
   test stops everything downstream of it, so a mart is never rebuilt from
   data that did not pass its checks.

Every step can be repeated safely. A run with nothing new to load costs a few
metadata calls and rebuilds nothing but the small reporting table.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from airflow.providers.common.sql.operators.sql import SQLExecuteQueryOperator
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import TaskGroup, dag, task

from upi_pulse.config import DATASETS

AWS_CONN_ID = "aws_default"
SNOWFLAKE_CONN_ID = "snowflake_default"

SQL_DIR = Path(__file__).parent / "upi_pulse" / "sql"
DBT_PROJECT_DIR = "/opt/airflow/dbt"
DBT = "/opt/airflow/dbt-venv/bin/dbt"

default_args = {
    "owner": "data-engineering",
    "retries": 2,
    "retry_delay": timedelta(minutes=2),
}


@dag(
    dag_id="upi_pulse_elt",
    description="PhonePe Pulse open data: land in S3, COPY INTO Snowflake, transform and test with dbt",
    # Mondays 02:30 UTC. The source publishes one quarter at a time, so most
    # runs find nothing new and finish in under a minute.
    schedule="30 2 * * 1",
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    default_args=default_args,
    template_searchpath=[str(SQL_DIR)],
    tags=["upi-pulse", "elt"],
    doc_md=__doc__,
)
def upi_pulse_elt():
    @task
    def land_to_s3(dataset: str) -> dict:
        from airflow.providers.amazon.aws.hooks.s3 import S3Hook

        from upi_pulse.config import Settings
        from upi_pulse.landing import land_dataset

        s3_client = S3Hook(aws_conn_id=AWS_CONN_ID).get_conn()
        result = land_dataset(dataset, Settings.from_env(), s3_client)
        return result.as_dict()

    raw_loads = []
    for dataset in DATASETS:
        with TaskGroup(group_id=dataset.name, tooltip=dataset.description) as raw_load:
            landed = land_to_s3.override(task_id="land_to_s3")(dataset.name)
            create_raw_table = SQLExecuteQueryOperator(
                task_id="create_raw_table",
                conn_id=SNOWFLAKE_CONN_ID,
                sql="create_raw_table.sql",
                params={"dataset": dataset.name},
            )
            copy_into_raw = SQLExecuteQueryOperator(
                task_id="copy_into_raw",
                conn_id=SNOWFLAKE_CONN_ID,
                sql="copy_into_raw.sql",
                params={"dataset": dataset.name},
            )
            landed >> create_raw_table >> copy_into_raw
        raw_loads.append(raw_load)

    dbt_deps = BashOperator(
        task_id="dbt_deps",
        bash_command=f"{DBT} deps",
        cwd=DBT_PROJECT_DIR,
        append_env=True,
    )
    # A stale source or a failing test is not a transient error, so these two
    # are not retried: they fail the run and wait for someone to look.
    dbt_source_freshness = BashOperator(
        task_id="dbt_source_freshness",
        bash_command=f"{DBT} source freshness --target prod",
        cwd=DBT_PROJECT_DIR,
        append_env=True,
        retries=0,
    )
    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=f"{DBT} build --target prod",
        cwd=DBT_PROJECT_DIR,
        append_env=True,
        retries=0,
    )

    raw_loads >> dbt_deps >> dbt_source_freshness >> dbt_build


upi_pulse_elt()
