import os
import time
import duckdb
import pandas as pd

# Paths
DATA_DIR = os.path.expanduser("~/de-internship/src/data")
PARQUET_FILE = os.path.join(DATA_DIR, "yellow_tripdata_2024-01.parquet")
CSV_FILE = os.path.join(DATA_DIR, "yellow_tripdata_2024-01.csv")

def format_bytes(size):
    return f"{size / (1024 * 1024):.2f} MB"

def setup_csv():
    """Converts a portion/full parquet file to standard row-oriented CSV if not present."""
    if not os.path.exists(CSV_FILE):
        print("[*] Generating uncompressed CSV from Parquet for benchmark...")
        conn = duckdb.connect()
        conn.execute(f"COPY (SELECT * FROM '{PARQUET_FILE}') TO '{CSV_FILE}' (HEADER, DELIMITER ',');")
        conn.close()
        print("[+] CSV generation complete.")

def measure_query(conn, query, runs=5):
    """Measures minimum and average execution time across multiple runs."""
    times = []
    result = None
    for _ in range(runs):
        start = time.perf_counter()
        result = conn.execute(query).fetchall()
        times.append(time.perf_counter() - start)
    return min(times) * 1000, (sum(times) / len(times)) * 1000, result

def run_benchmark():
    if not os.path.exists(PARQUET_FILE):
        print(f"[!] Error: Parquet file not found at {PARQUET_FILE}")
        return

    setup_csv()

    # 1. Disk Size Comparison
    parquet_size = os.path.getsize(PARQUET_FILE)
    csv_size = os.path.getsize(CSV_FILE)
    compression_ratio = csv_size / parquet_size

    print("\n" + "=" * 65)
    print(" 1. DISK FOOTPRINT & COMPRESSION RATIO")
    print("=" * 65)
    print(f" Raw Row-Text CSV Size : {format_bytes(csv_size)}")
    print(f" Columnar Parquet Size : {format_bytes(parquet_size)}")
    print(f" Compression Factor    : {compression_ratio:.2f}x smaller")

    # Connect in-memory DuckDB engine
    conn = duckdb.connect()

    # Disable multi-threading or keep standard configuration
    total_rows = conn.execute(f"SELECT COUNT(*) FROM '{PARQUET_FILE}'").fetchone()[0]
    print(f" Total Records Scanned : {total_rows:,} rows")
    print("=" * 65)

    # 2. Benchmark Queries
    # Test A: Single Column Aggregation (SELECT AVG(fare_amount))
    query_agg_csv = f"SELECT AVG(fare_amount) FROM '{CSV_FILE}'"
    query_agg_pq  = f"SELECT AVG(fare_amount) FROM '{PARQUET_FILE}'"

    # Test B: Full Row Read (SELECT * to consume full record)
    query_full_csv = f"SELECT COUNT(*) FROM (SELECT * FROM '{CSV_FILE}')"
    query_full_pq  = f"SELECT COUNT(*) FROM (SELECT * FROM '{PARQUET_FILE}')"

    print("\n" + "=" * 65)
    print(" 2. EXECUTION SPEED BENCHMARK (Best of 5 Runs)")
    print("=" * 65)

    # Single Column Aggregation
    min_agg_csv, avg_agg_csv, res_csv = measure_query(conn, query_agg_csv)
    min_agg_pq, avg_agg_pq, res_pq   = measure_query(conn, query_agg_pq)
    
    print(f"[-] Query: SELECT AVG(fare_amount) [Single-Column Aggregation]")
    print(f"    - CSV     : {min_agg_csv:.2f} ms  (Result: {res_csv[0][0]:.2f})")
    print(f"    - Parquet : {min_agg_pq:.2f} ms  (Result: {res_pq[0][0]:.2f})")
    print(f"    -> Speedup: {min_agg_csv / min_agg_pq:.2f}x faster on Columnar Parquet\n")

    # Full Row Read
    min_full_csv, avg_full_csv, _ = measure_query(conn, query_full_csv)
    min_full_pq, avg_full_pq, _   = measure_query(conn, query_full_pq)

    print(f"[-] Query: SELECT * (Full Row Scan / All Columns)")
    print(f"    - CSV     : {min_full_csv:.2f} ms")
    print(f"    - Parquet : {min_full_pq:.2f} ms")
    print(f"    -> Speedup: {min_full_csv / min_full_pq:.2f}x faster\n")

    # Column Pruning Impact within Parquet
    print(f"[-] Impact of Column Pruning (Parquet Single-Column vs. Full-Row):")
    print(f"    - Single Column (AVG) : {min_agg_pq:.2f} ms")
    print(f"    - Full Row Read       : {min_full_pq:.2f} ms")
    print(f"    -> Full scan took {min_full_pq / min_agg_pq:.2f}x longer than scanning 1 column")
    print("=" * 65)

    conn.close()

if __name__ == "__main__":
    run_benchmark()
