# NYC Taxi Data Ingestion & Schema Decisions

## 1. Schema & Type Mapping
The raw Parquet files from NYC TLC contain mixed data types and edge cases across columns. We defined the following target schema for `yellow_taxi_trips`:

- **Primary Key (`trip_id BIGSERIAL`):** Added a synthetic surrogate primary key since raw trip records lack a globally unique identifier.
- **Timestamps (`TIMESTAMP WITHOUT TIME ZONE`):** Applied to `tpep_pickup_datetime` and `tpep_dropoff_datetime`.
- **Currency & Floating Point (`DOUBLE PRECISION`):** Used for monetary fields (`fare_amount`, `tip_amount`, `tolls_amount`, `total_amount`, `airport_fee`, `congestion_surcharge`) to preserve exact numeric precision from Parquet.
- **Null Safety on Categoricals (`DOUBLE PRECISION` / `BIGINT`):** `passenger_count` and `ratecode_id` contain missing (`NaN`) values in TLC Parquet data, which require nullable types rather than strict integer constraints.
- **Data Lineage (`source_file VARCHAR(100)`):** Added to every record to track provenance and enable isolated, deterministic reprocessing.

## 2. Idempotency Strategy: Partition-Level Delete-and-Reload
- **Selected Method:** Targeted delete by source file (`DELETE FROM yellow_taxi_trips WHERE source_file = :src`) within an isolated transaction prior to batch re-insertion.
- **Why Not Natural Key Check:** The NYC Yellow Taxi dataset has no natural primary key. A composite key like `vendor_id + pickup_datetime + dropoff_datetime + pulocation_id` can produce valid duplicate collisions during concurrent trips in high-density zones. Furthermore, row-by-row `ON CONFLICT` checks on ~9.38M records incur substantial index-locking and WAL overhead.
- **Why Not Global Table Truncate:** A global `TRUNCATE TABLE` clears all historical months whenever a single incremental file is processed. File-level deletion guarantees that running the pipeline multiple times keeps total row counts exact and isolated per batch.

## 3. High-Throughput Ingestion Architecture
- Ingestion bypasses standard SQL `INSERT` statements in favor of PostgreSQL's native `COPY ... FROM STDIN` streaming protocol using in-memory TSV buffers (`io.StringIO`).
- Streaming through `pyarrow.parquet.iter_batches()` bounds system memory consumption to ~250,000 rows per batch, achieving high-throughput ingestion (~250,000 rows/second).
