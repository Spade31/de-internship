import io
import glob
import logging
import os
import sys
import time
from pathlib import Path
from dotenv import load_dotenv
import pandas as pd
import pyarrow.parquet as pq
from sqlalchemy import create_engine, text

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)

# Load configuration from infra/.env
env_path = Path(__file__).resolve().parent.parent / "infra" / ".env"
load_dotenv(dotenv_path=env_path)

DB_USER = os.getenv("POSTGRES_USER", "de_user")
DB_PASSWORD = os.getenv("POSTGRES_PASSWORD", "de_password_change_me")
DB_NAME = os.getenv("POSTGRES_DB", "de_warehouse")
DB_HOST = os.getenv("POSTGRES_HOST", "127.0.0.1")
DB_PORT = os.getenv("POSTGRES_PORT", "5433")

DATABASE_URL = f"postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
engine = create_engine(DATABASE_URL)


def init_db_schema():
    """Initializes tables and indexes."""
    ddl = """
    CREATE TABLE IF NOT EXISTS taxi_zones (
        location_id INT PRIMARY KEY,
        borough VARCHAR(50),
        zone VARCHAR(100),
        service_zone VARCHAR(50)
    );

    CREATE TABLE IF NOT EXISTS yellow_taxi_trips (
        trip_id BIGSERIAL PRIMARY KEY,
        vendor_id INT,
        tpep_pickup_datetime TIMESTAMP WITHOUT TIME ZONE,
        tpep_dropoff_datetime TIMESTAMP WITHOUT TIME ZONE,
        passenger_count DOUBLE PRECISION,
        trip_distance DOUBLE PRECISION,
        ratecode_id DOUBLE PRECISION,
        store_and_fwd_flag TEXT,
        pulocation_id INT,
        dolocation_id INT,
        payment_type BIGINT,
        fare_amount DOUBLE PRECISION,
        extra DOUBLE PRECISION,
        mta_tax DOUBLE PRECISION,
        tip_amount DOUBLE PRECISION,
        tolls_amount DOUBLE PRECISION,
        improvement_surcharge DOUBLE PRECISION,
        total_amount DOUBLE PRECISION,
        congestion_surcharge DOUBLE PRECISION,
        airport_fee DOUBLE PRECISION,
        source_file VARCHAR(100)
    );

    CREATE INDEX IF NOT EXISTS idx_trips_pickup ON yellow_taxi_trips (tpep_pickup_datetime);
    CREATE INDEX IF NOT EXISTS idx_trips_puloc ON yellow_taxi_trips (pulocation_id);
    CREATE INDEX IF NOT EXISTS idx_trips_source_file ON yellow_taxi_trips (source_file);
    """
    with engine.begin() as conn:
        conn.execute(text(ddl))
    logging.info("Database schemas and indexes initialized.")


def load_taxi_zones(csv_path: str):
    """Loads taxi zone lookup table idempotently."""
    if not os.path.exists(csv_path):
        logging.warning(f"Taxi zones CSV not found at '{csv_path}'. Skipping.")
        return

    df = pd.read_csv(csv_path)
    df.rename(
        columns={
            "LocationID": "location_id",
            "Borough": "borough",
            "Zone": "zone",
            "service_zone": "service_zone",
        },
        inplace=True,
    )
    df.to_sql("taxi_zones", con=engine, if_exists="replace", index=False)
    logging.info(f"[taxi_zones] Loaded {len(df):,} zones.")


def standardize_columns(df: pd.DataFrame, file_name: str) -> pd.DataFrame:
    """Cleans columns, deduplicates airport_fee, and tags source_file."""
    rename_map = {
        "VendorID": "vendor_id",
        "tpep_pickup_datetime": "tpep_pickup_datetime",
        "tpep_dropoff_datetime": "tpep_dropoff_datetime",
        "passenger_count": "passenger_count",
        "trip_distance": "trip_distance",
        "RatecodeID": "ratecode_id",
        "store_and_fwd_flag": "store_and_fwd_flag",
        "PULocationID": "pulocation_id",
        "DOLocationID": "dolocation_id",
        "payment_type": "payment_type",
        "fare_amount": "fare_amount",
        "extra": "extra",
        "mta_tax": "mta_tax",
        "tip_amount": "tip_amount",
        "tolls_amount": "tolls_amount",
        "improvement_surcharge": "improvement_surcharge",
        "total_amount": "total_amount",
        "congestion_surcharge": "congestion_surcharge",
        "Airport_fee": "airport_fee",
        "airport_fee": "airport_fee",
    }
    df = df.rename(columns=rename_map)
    # Deduplicate columns (removes duplicate airport_fee if both casing styles existed)
    df = df.loc[:, ~df.columns.duplicated()]

    schema_cols = [
        "vendor_id",
        "tpep_pickup_datetime",
        "tpep_dropoff_datetime",
        "passenger_count",
        "trip_distance",
        "ratecode_id",
        "store_and_fwd_flag",
        "pulocation_id",
        "dolocation_id",
        "payment_type",
        "fare_amount",
        "extra",
        "mta_tax",
        "tip_amount",
        "tolls_amount",
        "improvement_surcharge",
        "total_amount",
        "congestion_surcharge",
        "airport_fee",
    ]
    matched_cols = [c for c in schema_cols if c in df.columns]
    df = df[matched_cols].copy()
    df["source_file"] = file_name
    return df


def postgres_copy_from_dataframe(df: pd.DataFrame, table_name: str):
    """High-speed native Postgres COPY stream."""
    buffer = io.StringIO()
    df.to_csv(buffer, index=False, header=False, sep="\t", na_rep="\\N")
    buffer.seek(0)

    raw_conn = engine.raw_connection()
    try:
        with raw_conn.cursor() as cursor:
            cols = ", ".join(df.columns)
            copy_sql = f"COPY {table_name} ({cols}) FROM STDIN WITH (FORMAT csv, DELIMITER E'\\t', NULL '\\N')"
            cursor.copy_expert(copy_sql, buffer)
        raw_conn.commit()
    finally:
        raw_conn.close()


def load_parquet_file(file_path: str, batch_size: int = 250_000):
    file_name = Path(file_path).name
    start_time = time.time()

    if not os.path.exists(file_path):
        logging.warning(f"File not found: '{file_path}'. Skipping.")
        return

    try:
        parquet_file = pq.ParquetFile(file_path)
        total_rows = parquet_file.metadata.num_rows
        logging.info(f"Ingesting '{file_name}' | Total: {total_rows:,} rows")

        # Idempotency: Delete previous records for this specific file
        with engine.begin() as conn:
            conn.execute(
                text("DELETE FROM yellow_taxi_trips WHERE source_file = :src"),
                {"src": file_name},
            )

        rows_written = 0
        for batch_idx, batch in enumerate(parquet_file.iter_batches(batch_size=batch_size), start=1):
            df_chunk = batch.to_pandas()
            df_chunk = standardize_columns(df_chunk, file_name)

            postgres_copy_from_dataframe(df_chunk, "yellow_taxi_trips")
            rows_written += len(df_chunk)
            logging.info(f"[{file_name}] Batch {batch_idx}: {rows_written:,}/{total_rows:,} loaded.")

        elapsed = time.time() - start_time
        logging.info(f"Done '{file_name}' in {elapsed:.2f}s ({rows_written / elapsed:,.0f} rows/sec)")

    except Exception as e:
        logging.error(f"Error loading {file_name}: {e}", exc_info=True)


def main():
    init_db_schema()

    project_root = Path(__file__).resolve().parent.parent
    data_dir = project_root / "data"

    # 1. Load Zones
    zones_csv = str(data_dir / "taxi_zone_lookup.csv")
    load_taxi_zones(zones_csv)

    # 2. Ingest 2023 Parquet Data
    parquet_files = sorted(glob.glob(str(data_dir / "yellow_tripdata_2023-*.parquet")))
    for file_path in parquet_files:
        load_parquet_file(file_path)

    with engine.connect() as conn:
        count = conn.execute(text("SELECT COUNT(*) FROM yellow_taxi_trips;")).scalar()
        logging.info("=" * 50)
        logging.info(f"Pipeline Complete! Total trips in database: {count:,}")
        logging.info("=" * 50)


if __name__ == "__main__":
    main()
