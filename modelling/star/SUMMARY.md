# Star Schema Deliverable Summary

Directory Location:
  ~/de-internship/modelling/star/
  ├── README.md               # Complete documentation, theoretical foundations, and tradeoffs
  ├── ddl.sql                 # DDL definitions for dim_date, dim_zone, dim_vendor, dim_payment_type, dim_rate_code, fct_trips[cite: 1]
  ├── load.sql                # Dimension population and bulk fact insertion SQL[cite: 1]
  ├── business_queries.sql    # 3 analytical business queries[cite: 1]
  └── SUMMARY.md              # High-level overview of schema deliverables

---

1. Theoretical Foundations (README.md):
   * Facts vs. Dimensions: Facts are numerical measurements (fares, durations, tips), while dimensions provide context and filtering attributes (zones, dates, vendors)[cite: 1].
   * Fact Table Grain: Exactly one row per completed yellow taxi trip transaction in NYC[cite: 1].
   * Measure Types: Fully additive (fares, tolls, duration), semi-additive (fleet snapshots), and non-additive (averages, tip percentage ratios)[cite: 1].
   * Star vs. Snowflake: Kept dim_zone denormalized (Star Schema) to avoid multi-table JOIN latency, since normalizing a 265-row table yields no practical storage savings[cite: 1].

2. Schema DDL (ddl.sql):
   * 5 Dimension Tables: dim_date, dim_zone, dim_vendor, dim_payment_type, dim_rate_code[cite: 1].
   * Fact Table (fct_trips): Central fact table referencing all 5 dimensions with B-tree indexes on foreign keys[cite: 1].

3. Data Ingestion & Transformation (load.sql):
   * Lookup Seeding: Populates vendor, payment type, and rate code reference tables[cite: 1].
   * Calendar Generation: Generates 2015–2025 calendar dates using generate_series[cite: 1].
   * Fact Loading: Populates fct_trips using integer date arithmetic, fallback unknown keys (264), and epoch duration calculation[cite: 1].

4. Analytical Business Queries (business_queries.sql):
   * Query 1: Weekend vs. Weekday revenue, trip volume, and duration comparisons via dim_date[cite: 1].
   * Query 2: Borough-to-borough travel matrix and tip percentage calculations via dim_zone and dim_payment_type[cite: 1].
   * Query 3: Airport rate code utilization and toll collection by vendor via dim_vendor and dim_rate_code[cite: 1].
