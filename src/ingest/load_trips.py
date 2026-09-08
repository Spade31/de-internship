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


# ============================================================
# LOGGING
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)


# ============================================================
# LOAD ENVIRONMENT CONFIGURATION
# ============================================================

# load_trips.py is:
# ~/de-internship/src/ingest/load_trips.py
#
# Therefore parents[2] = ~/de-internship
env_path = Path(__file__).resolve().parents[2] / "infra" / ".env"

if not env_path.exists():
    raise FileNotFoundError(
        f".env file not found at: {env_path}"
    )

load_dotenv(dotenv_path=env_path, override=True)


DB_USER = os.getenv("POSTGRES_USER", "de_user")
DB_PASSWORD = os.getenv(
    "POSTGRES_PASSWORD",
    "de_password_change_me"
)
DB_NAME = os.getenv("POSTGRES_DB", "de_warehouse")
DB_HOST = os.getenv("POSTGRES_HOST", "127.0.0.1")
DB_PORT = os.getenv("POSTGRES_PORT", "5433")


DATABASE_URL = (
    f"postgresql://{DB_USER}:{DB_PASSWORD}"
    f"@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

engine = create_engine(DATABASE_URL)


# ============================================================
# SOURCE URLS
# ============================================================

SOURCE_URLS = {
    "yellow_tripdata_2023-01.parquet":
        "https://d37ci6vzurychx.cloudfront.net/"
        "trip-data/yellow_tripdata_2023-01.parquet",

    "yellow_tripdata_2023-02.parquet":
        "https://d37ci6vzurychx.cloudfront.net/"
        "trip-data/yellow_tripdata_2023-02.parquet",

    "yellow_tripdata_2023-03.parquet":
        "https://d37ci6vzurychx.cloudfront.net/"
        "trip-data/yellow_tripdata_2023-03.parquet",
}


# ============================================================
# DATABASE SCHEMA INITIALIZATION
# ============================================================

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

    CREATE INDEX IF NOT EXISTS idx_trips_pickup
        ON yellow_taxi_trips (tpep_pickup_datetime);

    CREATE INDEX IF NOT EXISTS idx_trips_puloc
        ON yellow_taxi_trips (pulocation_id);

    CREATE INDEX IF NOT EXISTS idx_trips_source_file
        ON yellow_taxi_trips (source_file);
    """

    with engine.begin() as conn:
        conn.execute(text(ddl))

    logging.info("Database schemas and indexes initialized.")


# ============================================================
# MANIFEST TABLE INITIALIZATION
# ============================================================

def init_manifest_table():
    """
    Ensures the existing bronze_manifest table is available.

    If it already exists, nothing is changed.
    """

    ddl = """
    CREATE TABLE IF NOT EXISTS bronze_manifest (
        manifest_id BIGSERIAL PRIMARY KEY,
        file_name TEXT NOT NULL,
        source_url TEXT NOT NULL,
        file_size_bytes BIGINT NOT NULL,
        row_count BIGINT NOT NULL,
        ingest_timestamp TIMESTAMPTZ NOT NULL
            DEFAULT CURRENT_TIMESTAMP
    );
    """

    with engine.begin() as conn:
        conn.execute(text(ddl))

    logging.info("bronze_manifest table initialized.")


# ============================================================
# MANIFEST RECORD
# ============================================================

def record_manifest(
    file_name: str,
    source_url: str,
    file_size_bytes: int,
    row_count: int,
):
    """
    Records metadata for a successfully ingested file.

    If a manifest row already exists for the same file,
    it is deleted first so rerunning the pipeline does not
    create duplicate manifest rows.
    """

    with engine.begin() as conn:

        # Remove existing manifest record for this file
        conn.execute(
            text(
                """
                DELETE FROM bronze_manifest
                WHERE file_name = :file_name
                """
            ),
            {
                "file_name": file_name
            },
        )

        # Insert latest manifest record
        conn.execute(
            text(
                """
                INSERT INTO bronze_manifest (
                    file_name,
                    source_url,
                    file_size_bytes,
                    row_count,
                    ingest_timestamp
                )
                VALUES (
                    :file_name,
                    :source_url,
                    :file_size_bytes,
                    :row_count,
                    CURRENT_TIMESTAMP
                )
                """
            ),
            {
                "file_name": file_name,
                "source_url": source_url,
                "file_size_bytes": file_size_bytes,
                "row_count": row_count,
            },
        )

    logging.info(
        f"[manifest] {file_name} | "
        f"size={file_size_bytes:,} bytes | "
        f"rows={row_count:,}"
    )


# ============================================================
# TAXI ZONE LOADING
# ============================================================

def load_taxi_zones(csv_path: str):
    """Loads taxi zone lookup table idempotently."""

    if not os.path.exists(csv_path):
        logging.warning(
            f"Taxi zones CSV not found at "
            f"'{csv_path}'. Skipping."
        )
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

    df.to_sql(
        "taxi_zones",
        con=engine,
        if_exists="replace",
        index=False,
    )

    logging.info(
        f"[taxi_zones] Loaded {len(df):,} zones."
    )


# ============================================================
# COLUMN STANDARDIZATION
# ============================================================

def standardize_columns(
    df: pd.DataFrame,
    file_name: str,
) -> pd.DataFrame:
    """Cleans columns and tags each row with its source file."""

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

    # Remove duplicate columns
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

    matched_cols = [
        c for c in schema_cols
        if c in df.columns
    ]

    df = df[matched_cols].copy()

    # Track originating Parquet file
    df["source_file"] = file_name

    return df


# ============================================================
# POSTGRES COPY
# ============================================================

def postgres_copy_from_dataframe(
    df: pd.DataFrame,
    table_name: str,
):
    """Loads a DataFrame using PostgreSQL COPY."""

    buffer = io.StringIO()

    df.to_csv(
        buffer,
        index=False,
        header=False,
        sep="\t",
        na_rep="\\N",
    )

    buffer.seek(0)

    raw_conn = engine.raw_connection()

    try:
        with raw_conn.cursor() as cursor:

            cols = ", ".join(df.columns)

            copy_sql = (
                f"COPY {table_name} ({cols}) "
                "FROM STDIN "
                "WITH (FORMAT csv, "
                "DELIMITER E'\\t', "
                "NULL '\\N')"
            )

            cursor.copy_expert(
                copy_sql,
                buffer,
            )

        raw_conn.commit()

    finally:
        raw_conn.close()


# ============================================================
# PARQUET INGESTION
# ============================================================

def load_parquet_file(
    file_path: str,
    source_url: str,
    batch_size: int = 250_000,
):
    """
    Loads a Parquet file into yellow_taxi_trips.

    After successful loading and row-count validation,
    writes its metadata to bronze_manifest.
    """

    file_name = Path(file_path).name
    start_time = time.time()

    if not os.path.exists(file_path):
        logging.warning(
            f"File not found: '{file_path}'. Skipping."
        )
        return

    try:

        # --------------------------------------------------------
        # Read Parquet metadata
        # --------------------------------------------------------

        parquet_file = pq.ParquetFile(file_path)

        total_rows = parquet_file.metadata.num_rows
        file_size_bytes = os.path.getsize(file_path)

        logging.info(
            f"Ingesting '{file_name}' | "
            f"Size: {file_size_bytes:,} bytes | "
            f"Total: {total_rows:,} rows"
        )

        # --------------------------------------------------------
        # Remove existing trip data for this source file
        # --------------------------------------------------------

        with engine.begin() as conn:
            conn.execute(
                text(
                    """
                    DELETE FROM yellow_taxi_trips
                    WHERE source_file = :src
                    """
                ),
                {
                    "src": file_name
                },
            )

        # --------------------------------------------------------
        # Load Parquet in batches
        # --------------------------------------------------------

        rows_written = 0

        for batch_idx, batch in enumerate(
            parquet_file.iter_batches(
                batch_size=batch_size
            ),
            start=1,
        ):

            df_chunk = batch.to_pandas()

            df_chunk = standardize_columns(
                df_chunk,
                file_name,
            )

            postgres_copy_from_dataframe(
                df_chunk,
                "yellow_taxi_trips",
            )

            rows_written += len(df_chunk)

            logging.info(
                f"[{file_name}] "
                f"Batch {batch_idx}: "
                f"{rows_written:,}/"
                f"{total_rows:,} loaded."
            )

        # --------------------------------------------------------
        # Validate row count
        # --------------------------------------------------------

        if rows_written != total_rows:
            raise RuntimeError(
                f"Row count mismatch for "
                f"'{file_name}': "
                f"expected {total_rows:,}, "
                f"loaded {rows_written:,}"
            )

        # --------------------------------------------------------
        # Record manifest
        # --------------------------------------------------------

        record_manifest(
            file_name=file_name,
            source_url=source_url,
            file_size_bytes=file_size_bytes,
            row_count=rows_written,
        )

        # --------------------------------------------------------
        # Timing
        # --------------------------------------------------------

        elapsed = time.time() - start_time

        rows_per_second = (
            rows_written / elapsed
            if elapsed > 0
            else 0
        )

        logging.info(
            f"Done '{file_name}' in "
            f"{elapsed:.2f}s "
            f"({rows_per_second:,.0f} rows/sec)"
        )

    except Exception as e:

        logging.error(
            f"Error loading {file_name}: {e}",
            exc_info=True,
        )

        raise


# ============================================================
# MAIN PIPELINE
# ============================================================

def main():

    # --------------------------------------------------------
    # Initialize database
    # --------------------------------------------------------

    init_db_schema()
    init_manifest_table()

    # --------------------------------------------------------
    # Project paths
    # --------------------------------------------------------

    project_root = (
        Path(__file__).resolve().parents[2]
    )

    data_dir = project_root / "data"

    # --------------------------------------------------------
    # 1. Load taxi zones
    # --------------------------------------------------------

    zones_csv = str(
        data_dir / "taxi_zone_lookup.csv"
    )

    load_taxi_zones(zones_csv)

    # --------------------------------------------------------
    # 2. Find 2023 Parquet files
    # --------------------------------------------------------

    parquet_files = sorted(
        glob.glob(
            str(
                data_dir
                / "yellow_tripdata_2023-*.parquet"
            )
        )
    )

    if not parquet_files:
        logging.warning(
            "No 2023 Yellow Taxi Parquet files found."
        )

    # --------------------------------------------------------
    # 3. Ingest each file
    # --------------------------------------------------------

    for file_path in parquet_files:

        file_name = Path(file_path).name

        source_url = SOURCE_URLS.get(file_name)

        if not source_url:
            logging.warning(
                f"No source URL configured for "
                f"'{file_name}'. Skipping."
            )
            continue

        load_parquet_file(
            file_path=file_path,
            source_url=source_url,
        )

    # --------------------------------------------------------
    # 4. Final count
    # --------------------------------------------------------

    with engine.connect() as conn:

        count = conn.execute(
            text(
                """
                SELECT COUNT(*)
                FROM yellow_taxi_trips;
                """
            )
        ).scalar()

        logging.info("=" * 60)

        logging.info(
            f"Pipeline Complete! "
            f"Total trips in database: "
            f"{count:,}"
        )

        logging.info("=" * 60)


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    main()