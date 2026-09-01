import os
import psycopg2
from pathlib import Path
from dotenv import load_dotenv

# Load database credentials from .env
env_path = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(dotenv_path=env_path)

DB_USER = os.getenv("POSTGRES_USER", "de_user")
DB_PASS = os.getenv("POSTGRES_PASSWORD", "de_password")
DB_NAME = os.getenv("POSTGRES_DB", "de_warehouse")
DB_HOST = os.getenv("POSTGRES_HOST", "127.0.0.1")
DB_PORT = os.getenv("POSTGRES_PORT", "5433")

def main():
    print(f"Connecting to PostgreSQL at {DB_HOST}:{DB_PORT}/{DB_NAME}...")
    conn = psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASS,
        dbname=DB_NAME
    )
    cursor = conn.cursor()

    # 1. Fetch valid date key bounds from dim_date
    cursor.execute("SELECT MIN(date_key), MAX(date_key) FROM dim_date;")
    min_date_key, max_date_key = cursor.fetchone()
    print(f"Valid dim_date range: {min_date_key} to {max_date_key}")

    # 2. Temporarily drop indexes on fct_trips to maximize write throughput
    print("Dropping indexes temporarily for high-speed writes...")
    cursor.execute("DROP INDEX IF EXISTS idx_fct_pickup_date;")
    cursor.execute("DROP INDEX IF EXISTS idx_fct_pickup_loc;")
    cursor.execute("DROP INDEX IF EXISTS idx_fct_vendor;")
    conn.commit()

    # 3. Get the trip_id range from staging
    cursor.execute("SELECT MIN(trip_id), MAX(trip_id), COUNT(*) FROM yellow_taxi_trips;")
    min_id, max_id, total_rows = cursor.fetchone()

    if min_id is None or max_id is None or total_rows == 0:
        print("Error: yellow_taxi_trips table is empty.")
        cursor.close()
        conn.close()
        return

    print(f"Found {total_rows:,} records in staging (trip_id range: {min_id} to {max_id}).")

    chunk_size = 200000
    insert_sql = """
    INSERT INTO fct_trips (
        pickup_date_key,
        dropoff_date_key,
        pickup_location_id,
        dropoff_location_id,
        vendor_key,
        payment_type_key,
        rate_code_key,
        pickup_datetime,
        dropoff_datetime,
        passenger_count,
        trip_distance,
        fare_amount,
        extra,
        mta_tax,
        tip_amount,
        tolls_amount,
        improvement_surcharge,
        total_amount,
        trip_duration_seconds
    )
    SELECT
        pu_calc.k AS pickup_date_key,
        do_calc.k AS dropoff_date_key,
        CASE WHEN t.pulocation_id BETWEEN 1 AND 265 THEN t.pulocation_id ELSE 264 END,
        CASE WHEN t.dolocation_id BETWEEN 1 AND 265 THEN t.dolocation_id ELSE 264 END,
        CASE WHEN t.vendor_id IN (1, 2) THEN t.vendor_id::SMALLINT ELSE 1 END,
        CASE WHEN t.payment_type BETWEEN 1 AND 6 THEN t.payment_type::SMALLINT ELSE 5 END,
        CASE WHEN t.ratecode_id BETWEEN 1 AND 6 THEN t.ratecode_id::SMALLINT ELSE 1 END,
        t.tpep_pickup_datetime,
        t.tpep_dropoff_datetime,
        COALESCE(t.passenger_count::SMALLINT, 1),
        COALESCE(t.trip_distance::NUMERIC(8, 2), 0.00),
        COALESCE(t.fare_amount::NUMERIC(8, 2), 0.00),
        COALESCE(t.extra::NUMERIC(8, 2), 0.00),
        COALESCE(t.mta_tax::NUMERIC(8, 2), 0.00),
        COALESCE(t.tip_amount::NUMERIC(8, 2), 0.00),
        COALESCE(t.tolls_amount::NUMERIC(8, 2), 0.00),
        COALESCE(t.improvement_surcharge::NUMERIC(8, 2), 0.00),
        COALESCE(t.total_amount::NUMERIC(8, 2), 0.00),
        GREATEST(0, EXTRACT(EPOCH FROM (t.tpep_dropoff_datetime - t.tpep_pickup_datetime))::INT)
    FROM yellow_taxi_trips t
    CROSS JOIN LATERAL (
        SELECT (EXTRACT(YEAR FROM t.tpep_pickup_datetime)::INT * 10000 + 
                EXTRACT(MONTH FROM t.tpep_pickup_datetime)::INT * 100 + 
                EXTRACT(DAY FROM t.tpep_pickup_datetime)::INT) AS k
    ) pu_calc
    CROSS JOIN LATERAL (
        SELECT (EXTRACT(YEAR FROM t.tpep_dropoff_datetime)::INT * 10000 + 
                EXTRACT(MONTH FROM t.tpep_dropoff_datetime)::INT * 100 + 
                EXTRACT(DAY FROM t.tpep_dropoff_datetime)::INT) AS k
    ) do_calc
    WHERE t.trip_id BETWEEN %s AND %s
      AND t.tpep_pickup_datetime IS NOT NULL
      AND t.tpep_dropoff_datetime IS NOT NULL
      AND pu_calc.k BETWEEN %s AND %s
      AND do_calc.k BETWEEN %s AND %s;
    """

    # 4. Process batches
    total_processed = 0
    current_start = min_id
    while current_start <= max_id:
        current_end = current_start + chunk_size - 1
        cursor.execute(insert_sql, (current_start, current_end, min_date_key, max_date_key, min_date_key, max_date_key))
        rows_inserted = cursor.rowcount
        conn.commit()
        total_processed += rows_inserted
        progress_pct = (min(current_end, max_id) - min_id + 1) / (max_id - min_id + 1) * 100
        print(f"[*] Batch [{current_start:,} -> {min(current_end, max_id):,}] | {rows_inserted:,} rows inserted | Progress: {progress_pct:.1f}%")
        current_start += chunk_size

    # 5. Rebuild indexes
    print("\nRebuilding indexes on fct_trips...")
    cursor.execute("CREATE INDEX idx_fct_pickup_date ON fct_trips(pickup_date_key);")
    cursor.execute("CREATE INDEX idx_fct_pickup_loc  ON fct_trips(pickup_location_id);")
    cursor.execute("CREATE INDEX idx_fct_vendor      ON fct_trips(vendor_key);")
    conn.commit()

    # 6. Final Row Count
    cursor.execute("SELECT COUNT(*) FROM fct_trips;")
    final_count = cursor.fetchone()[0]
    print(f"\n[DONE] Population complete! Total rows in fct_trips: {final_count:,}")

    cursor.close()
    conn.close()

if __name__ == "__main__":
    main()
