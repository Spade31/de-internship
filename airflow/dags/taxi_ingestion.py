from airflow.sdk import DAG
from datetime import datetime

with DAG(
    dag_id="taxi_ingestion",
    start_date=datetime(2023, 1, 1),
    schedule="@monthly",
    catchup=False,
) as dag:
    pass