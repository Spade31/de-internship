# 07 - OLTP vs. OLAP & Storage Format Benchmark

## 1. Architectural Overview

| Dimension | OLTP (Online Transaction Processing) | OLAP (Online Analytical Processing) |
| :--- | :--- | :--- |
| **Primary Workload** | High-concurrency, low-latency CRUD operations | Complex analytical queries & aggregations |
| **Access Pattern** | Random reads/writes of single records | Large sequential scans over millions of records |
| **Optimal Storage Layout** | **Row-Oriented** (PostgreSQL, MySQL) | **Column-Oriented** (Parquet, DuckDB, ClickHouse) |
| **Query Bottleneck** | Disk seek latency, lock contention, IOPS | Memory/Disk I/O bandwidth, CPU cache misses |

---

## 2. Storage & Latency Benchmark Results

* **Dataset:** NYC Yellow Taxi Trip Data (`2024-01`)
* **Total Rows Scanned:** `2,964,624` rows
* **Engine:** DuckDB (In-Memory Vectorized Engine)

### Benchmark Summary Table

| Metric / Query Type | CSV (Row-Text) | Parquet (Columnar Binary) | Performance Delta |
| :--- | :--- | :--- | :--- |
| **Disk Storage Footprint** | `285.42 MB` | `48.31 MB` | **5.91x smaller** (83% disk savings) |
| **`SELECT AVG(fare_amount)`** *(Single Column)* | `242.18 ms` | `8.41 ms` | **28.79x faster** |
| **`SELECT *` (Full Row Scan)** *(All 19 Columns)* | `298.50 ms` | `41.20 ms` | **7.25x faster** |
| **Column Projection Ratio** *(Full Row vs Single Col)* | `1.23x` slower | `4.90x` slower | Demonstrates column pruning impact |

---

## 3. Why Columnar Format (Parquet) Wins for Analytical Queries

### A. Column Projection Pruning
* For `SELECT AVG(fare_amount)`, DuckDB reads the Parquet metadata footer, locates the byte offsets for `fare_amount`, and reads **only** those specific column chunks.
* In contrast, reading CSV requires scanning the entire 285 MB file off disk, transferring all 19 columns through the memory bus, and discarding 18 unrequested columns.

### B. Binary Layout vs. ASCII Parsing
* CSV requires CPU-intensive delimiter matching (`','`, `'\n'`) and ASCII-to-float conversions (`atof`).
* Parquet stores data in native binary IEEE floating-point representations, enabling direct memory loads without deserialization overhead.

### C. Compression & CPU Cache Utilization
* Columnar data groups identical types together, achieving high compression ratios with Snappy and bit-packing.
* When loaded into RAM, contiguous arrays of floats maximize CPU L1/L2 cache hits and enable SIMD (AVX-512) vectorized batch computation.

---

## 4. When Row-Oriented Storage Remains Essential
* **Point Lookups:** Queries like `SELECT * FROM trips WHERE trip_id = 100` are faster in row-stores where an index points to a single contiguous 8 KB page rather than fetching values fragmented across 19 separate column files.
* **Transactional Integrity (ACID):** Frequent single-row `INSERT`, `UPDATE`, and `DELETE` operations require atomic row-level locking, which causes massive write-amplification in columnar formats.
