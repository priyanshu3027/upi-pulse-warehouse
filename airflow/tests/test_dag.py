"""DAG integrity checks. Skipped when Airflow is not installed (the other tests do not need it)."""

from __future__ import annotations

from pathlib import Path

import pytest

# Not just "airflow": without Airflow installed, that name resolves to this
# repository's own airflow/ folder and the import would appear to succeed.
pytest.importorskip("airflow.sdk")

from airflow.dag_processing.dagbag import DagBag  # noqa: E402

from upi_pulse.config import DATASETS  # noqa: E402

DAGS_DIR = Path(__file__).parents[1] / "dags"


@pytest.fixture(scope="module")
def dagbag() -> DagBag:
    return DagBag(dag_folder=str(DAGS_DIR))


@pytest.fixture(scope="module")
def dag(dagbag):
    # Read from the parsed files directly; get_dag() would look in the metadata database.
    assert "upi_pulse_elt" in dagbag.dags, dagbag.import_errors
    return dagbag.dags["upi_pulse_elt"]


def test_dags_import_without_errors(dagbag):
    assert dagbag.import_errors == {}


def test_every_dataset_has_its_three_load_tasks(dag):
    expected = {
        f"{dataset.name}.{task}" for dataset in DATASETS for task in ("land_to_s3", "create_raw_table", "copy_into_raw")
    }
    assert expected | {"dbt_deps", "dbt_source_freshness", "dbt_build"} == set(dag.task_ids)


@pytest.mark.parametrize("dataset", [d.name for d in DATASETS])
def test_files_are_landed_before_they_are_copied(dag, dataset):
    copy = dag.get_task(f"{dataset}.copy_into_raw")
    assert copy.upstream_task_ids == {f"{dataset}.create_raw_table"}
    assert dag.get_task(f"{dataset}.create_raw_table").upstream_task_ids == {f"{dataset}.land_to_s3"}


def test_dbt_build_waits_for_every_load_and_the_freshness_check(dag):
    upstream = dag.get_task("dbt_build").get_flat_relative_ids(upstream=True)
    assert "dbt_source_freshness" in upstream
    assert {f"{dataset.name}.copy_into_raw" for dataset in DATASETS} <= upstream


def test_failed_checks_are_not_retried(dag):
    assert dag.get_task("dbt_source_freshness").retries == 0
    assert dag.get_task("dbt_build").retries == 0
    assert dag.get_task("map_transaction.land_to_s3").retries == 2


def test_only_one_run_at_a_time_and_no_backfill_of_old_schedules(dag):
    assert dag.max_active_runs == 1
    assert dag.catchup is False
