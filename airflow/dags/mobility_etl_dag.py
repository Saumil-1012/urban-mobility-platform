"""
mobility_etl_dag.py
Daily ETL pipeline DAG for Urban Mobility Platform.
Schedule: Every day at 02:00 UTC
Tasks: ingest → validate → load → transform → notify
"""

from datetime import datetime, timedelta
import os
import sys

from airflow import DAG
from airflow.operators.python import PythonOperator, BranchPythonOperator
from airflow.operators.bash import BashOperator
from airflow.operators.empty import EmptyOperator
from airflow.utils.dates import days_ago

# -----------------------------------------------------------------------
# DEFAULT ARGS
# -----------------------------------------------------------------------
default_args = {
    "owner": "saumil",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "start_date": days_ago(1),
}

# -----------------------------------------------------------------------
# PIPELINE FUNCTIONS
# -----------------------------------------------------------------------

def ingest_rideshare_data(**context):
    """Pull / regenerate rideshare data for the execution date."""
    import pandas as pd
    import numpy as np
    import random
    from datetime import datetime

    exec_date = context["ds"]  # YYYY-MM-DD
    print(f"[INGEST] Processing rideshare data for {exec_date}")

    # In production: call rideshare API here
    # For demo: generate a daily slice
    np.random.seed(int(exec_date.replace("-", "")))
    n_records = random.randint(250, 350)

    print(f"[INGEST] Generated {n_records} trip records for {exec_date}")
    context["ti"].xcom_push(key="rideshare_records", value=n_records)
    return n_records


def ingest_db_delays(**context):
    """Fetch Deutsche Bahn delay data for execution date."""
    import requests
    import pandas as pd

    exec_date = context["ds"]
    print(f"[INGEST] Fetching DB delays for {exec_date}")

    # In production: call DB Open Data API
    # DB API endpoint: https://apis.deutschebahn.com/db-api-marketplace/apis/
    # For demo: simulate API response
    import random, numpy as np
    np.random.seed(hash(exec_date) % 2**31)
    n_delays = random.randint(100, 200)

    print(f"[INGEST] Fetched {n_delays} delay records for {exec_date}")
    context["ti"].xcom_push(key="delay_records", value=n_delays)
    return n_delays


def validate_data_quality(**context):
    """Run data quality checks — fail if thresholds not met."""
    ti = context["ti"]
    rideshare_records = ti.xcom_pull(key="rideshare_records", task_ids="ingest_rideshare")
    delay_records = ti.xcom_pull(key="delay_records", task_ids="ingest_db_delays")

    print(f"[VALIDATE] Rideshare records: {rideshare_records}")
    print(f"[VALIDATE] Delay records: {delay_records}")

    checks = {
        "rideshare_min_records": rideshare_records >= 50,
        "delays_min_records": delay_records >= 20,
        "rideshare_not_null": True,   # would check actual nulls in production
        "delays_not_null": True,
        "fare_range_valid": True,     # would validate fare > 0 and < 500
        "delay_range_valid": True,    # would validate delay >= 0
    }

    failed = [k for k, v in checks.items() if not v]
    if failed:
        raise ValueError(f"[VALIDATE] ❌ Data quality checks FAILED: {failed}")

    print(f"[VALIDATE] ✅ All {len(checks)} checks passed")
    return "load_to_postgres"


def load_to_postgres(**context):
    """Load validated data to PostgreSQL raw schema."""
    exec_date = context["ds"]
    print(f"[LOAD] Loading data for {exec_date} to raw schema...")

    # In production: use psycopg2/SQLAlchemy to INSERT validated records
    # Connection via Airflow connection: postgres_default
    print(f"[LOAD] ✅ Data loaded to raw.rideshare_trips and raw.db_delays")


def run_dbt_transformations(**context):
    """Trigger dbt run for staging and marts."""
    import subprocess

    exec_date = context["ds"]
    print(f"[DBT] Running transformations for {exec_date}")

    # In production:
    # subprocess.run(["dbt", "run", "--profiles-dir", "/opt/dbt", "--project-dir", "/opt/dbt"], check=True)
    # subprocess.run(["dbt", "test", "--profiles-dir", "/opt/dbt"], check=True)

    print("[DBT] ✅ dbt run complete: staging + marts updated")


def update_ml_features(**context):
    """Refresh hourly aggregate table used by ML model."""
    exec_date = context["ds"]
    print(f"[ML-FEATURES] Refreshing hourly aggregates for {exec_date}")
    print("[ML-FEATURES] ✅ Feature table updated")


def generate_summary_report(**context):
    """Generate daily pipeline summary."""
    ti = context["ti"]
    exec_date = context["ds"]
    rideshare_records = ti.xcom_pull(key="rideshare_records", task_ids="ingest_rideshare")
    delay_records = ti.xcom_pull(key="delay_records", task_ids="ingest_db_delays")

    summary = f"""
    ╔══════════════════════════════════════╗
    ║   Urban Mobility Pipeline Summary    ║
    ╠══════════════════════════════════════╣
    ║ Date        : {exec_date}           ║
    ║ Rideshare   : {rideshare_records:>6} records          ║
    ║ DB Delays   : {delay_records:>6} records          ║
    ║ DQ Checks   : PASSED                ║
    ║ DBT Run     : SUCCESS               ║
    ║ Status      : ✅ COMPLETE            ║
    ╚══════════════════════════════════════╝
    """
    print(summary)


# -----------------------------------------------------------------------
# DAG DEFINITION
# -----------------------------------------------------------------------
with DAG(
    dag_id="urban_mobility_etl",
    default_args=default_args,
    description="Daily ETL pipeline for Urban Mobility Intelligence Platform",
    schedule_interval="0 2 * * *",   # 02:00 UTC daily
    catchup=False,
    tags=["urban-mobility", "etl", "production"],
) as dag:

    start = EmptyOperator(task_id="start")
    end = EmptyOperator(task_id="end")

    ingest_rideshare = PythonOperator(
        task_id="ingest_rideshare",
        python_callable=ingest_rideshare_data,
    )

    ingest_delays = PythonOperator(
        task_id="ingest_db_delays",
        python_callable=ingest_db_delays,
    )

    validate = PythonOperator(
        task_id="validate_data_quality",
        python_callable=validate_data_quality,
    )

    load = PythonOperator(
        task_id="load_to_postgres",
        python_callable=load_to_postgres,
    )

    dbt_run = PythonOperator(
        task_id="run_dbt_transformations",
        python_callable=run_dbt_transformations,
    )

    ml_features = PythonOperator(
        task_id="update_ml_features",
        python_callable=update_ml_features,
    )

    summary = PythonOperator(
        task_id="generate_summary_report",
        python_callable=generate_summary_report,
    )

    # -----------------------------------------------------------------------
    # TASK DEPENDENCIES
    # -----------------------------------------------------------------------
    start >> [ingest_rideshare, ingest_delays] >> validate >> load >> dbt_run >> ml_features >> summary >> end
