# Bronze Ingestion — Theory

The ingestion process downloads **all 12 months of 2023 New York City Yellow Taxi trip Parquet files from the New York City Taxi & Limousine Commission (TLC) website** and lands them into the **`bronze/` layer of Hetzner Object Storage**.

The files are landed **as-is without transformation or rewriting**. This preserves the original source data and follows the purpose of the bronze layer.

## Partitioning

The landed files are organized using **year and month in the object-storage prefix**:

```text
bronze/
└── year=2023/
    ├── month=01/
    │   └── yellow_tripdata_2023-01.parquet
    ├── month=02/
    │   └── yellow_tripdata_2023-02.parquet
    ├── month=03/
    │   └── yellow_tripdata_2023-03.parquet
    ...
    └── month=12/
        └── yellow_tripdata_2023-12.parquet
he original Parquet files are not rewritten, transformed, or repartitioned. They are stored in their original form.

Idempotency and Backfills

The ingestion process is idempotent and re-runnable for any individual month.

This means that if a monthly ingestion fails or needs to be backfilled, that specific month can be executed again without creating duplicate landed files or inconsistent metadata.

The design therefore supports reliable retries and historical backfills.

Manifest

A small metadata table in PostgreSQL is maintained as a manifest for the files that are successfully landed.

For each landed file, the manifest records:

Source URL — the original TLC location from which the file was obtained.
File size — the size of the landed Parquet file in bytes.
Row count — the number of records contained in the file.
Ingest timestamp — the timestamp at which the file was successfully ingested.

This manifest provides traceability and allows the pipeline to answer questions such as which source file was landed, where it came from, how large it was, how many records it contained, and when it was ingested.

Failure Handling

The ingestion process distinguishes between transient network failures and data-integrity failures.

Network-related failures are handled using retries with backoff so that temporary connectivity problems do not immediately terminate the ingestion.

Data-integrity failures are treated as fatal. In particular:

A checksum mismatch causes the ingestion to fail loudly.
A row-count mismatch causes the ingestion to fail loudly.

This prevents incomplete or corrupted files from being silently accepted into the bronze layer.

Overall Flow
NYC TLC Website
      ↓
2023 Yellow Taxi Parquet Files
      ↓
Download with retry + backoff
      ↓
Checksum / row-count validation
      ↓
Hetzner Object Storage
      ↓
bronze/year=2023/month=MM/
      ↓
PostgreSQL Manifest
      ├── source URL
      ├── file size
      ├── row count
      └── ingest timestamp
Objective

The bronze ingestion layer provides:

Raw-data preservation by landing files without rewriting them.
Partitioned organization by year and month.
Idempotent ingestion for safe retries and monthly backfills.
Metadata tracking through the PostgreSQL manifest.
Data-quality protection through checksum and row-count validation.
Reliable failure handling through network retries with backoff.

This creates a reliable and auditable foundation for the downstream data-engineering pipeline.
