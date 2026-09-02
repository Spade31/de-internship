# Slowly Changing Dimension Type 2 (SCD2) Architecture & Implementation

## Directory Location & Structure

```
modelling/scd/
├── README.md               # Architecture documentation, theory, and implementation patterns
├── ddl.sql                 # DDL for dim_zone_scd2 with surrogate key and interval boundaries
├── upsert.sql              # Atomic CTE-based batch upsert handling new, changed, and unchanged records
└── demo_query.sql          # As-of historical point-in-time analytical query
```

---

## 1. Theoretical Foundations

### A. The Core Problem: Preserving State vs. Overwriting State
In analytical data warehousing, source systems represent operational entities that change over time. When an attribute changes (such as an administrative boundary rezoning or a customer relocation), the engine faces a fundamental choice:
* **Overwriting the change (SCD Type 1)** simplifies storage, but destructively alters historical reporting. Past transactions are retroactively misattributed to the newest state.
* **Tracking the change (SCD Type 2)** decouples the business identifier from the database physical record. It creates a discrete timeline of states, enabling analytical queries to reconstruct truth *as it existed at any historical point in time*.

### B. Essential Structural Components of an SCD Type 2 Dimension
To implement historical tracking, a dimension requires specific structural elements:
* **Surrogate Key (`PK`)**: An artificial primary key (e.g., auto-incrementing integer) that uniquely identifies a specific *version* of an entity, rather than the entity itself.
* **Natural / Business Key (`NK`)**: The persistent domain identifier issued by the source system (e.g., `location_id`). This key repeats across multiple rows in the dimension table.
* **Validity Boundaries (`valid_from`, `valid_to`)**: Two timestamps defining the exact chronological interval $[ \text{valid\_from}, \text{valid\_to} )$ during which this specific entity version was active. Active rows carry a high-water mark timestamp (e.g., `'9999-12-31 23:59:59'`).
* **Current Flag (`is_current`)**: A boolean indicator (`TRUE`/`FALSE`) indexing current active rows to avoid interval filtering when querying the latest state.

### C. Fact-to-Dimension Joining Paradigms
1. **As-Of / Point-in-Time Join**:
   * Evaluates the historical transaction timestamp (`fact.event_timestamp`) against the dimensional validity interval:
     $$\text{event\_timestamp} \ge \text{dim.valid\_from} \quad \text{AND} \quad \text{event\_timestamp} < \text{dim.valid\_to}$$
   * Guarantees that historical audits and regulatory financial reports produce immutable metrics even as entities evolve.
2. **Current State Join**:
   * Restricts dimensional records strictly to `is_current = TRUE`.
   * Evaluates recent trends under the newest organizational or geographic status.

---

## 2. Table DDL (`modelling/scd/ddl.sql`)

```sql
DROP TABLE IF EXISTS dim_zone_scd2 CASCADE;

CREATE TABLE dim_zone_scd2 (
    zone_key SERIAL PRIMARY KEY,                        -- Surrogate Key (version identifier)
    location_id INT NOT NULL,                           -- Natural / Business Key
    borough VARCHAR(50) NOT NULL,
    zone VARCHAR(100) NOT NULL,
    service_zone VARCHAR(50) NOT NULL,
    valid_from TIMESTAMP WITHOUT TIME ZONE NOT NULL,    -- Inclusive start boundary
    valid_to TIMESTAMP WITHOUT TIME ZONE NOT NULL,      -- Exclusive end boundary
    is_current BOOLEAN NOT NULL                         -- Active version indicator
);

-- B-tree indexes for fast point-in-time range scans and active state lookups
CREATE INDEX idx_dim_zone_scd2_natural_key ON dim_zone_scd2 (location_id);
CREATE INDEX idx_dim_zone_scd2_lookup_current ON dim_zone_scd2 (location_id, is_current);
CREATE INDEX idx_dim_zone_scd2_effective_range ON dim_zone_scd2 (location_id, valid_from, valid_to);
```

---

## 3. Atomic Batch Upsert Logic (`modelling/scd/upsert.sql`)

When an incoming source batch arrives in staging (`stg_zones`), a pipeline must process three distinct record sets atomically:
1. **Unchanged Records**: Natural key exists and tracked attributes match $\rightarrow$ Ignore.
2. **Changed Records**: Natural key exists but one or more attributes differ $\rightarrow$ Close current version (`valid_to = batch_ts`, `is_current = FALSE`) and insert new active version (`valid_from = batch_ts`, `valid_to = 9999-12-31`, `is_current = TRUE`).
3. **New Records**: Natural key does not exist $\rightarrow$ Insert as brand-new active version.

```sql
BEGIN;

WITH batch_time AS (
    SELECT NOW()::TIMESTAMP WITHOUT TIME ZONE AS ts
),

-- 1. Identify records where natural key matches an active dimension row, but attributes changed
rows_to_expire AS (
    SELECT 
        d.zone_key,
        s.location_id,
        s.borough,
        s.zone,
        s.service_zone
    FROM stg_zones s
    JOIN dim_zone_scd2 d 
      ON s.location_id = d.location_id
     AND d.is_current = TRUE
    WHERE (
        d.borough      IS DISTINCT FROM s.borough OR
        d.zone         IS DISTINCT FROM s.zone OR
        d.service_zone IS DISTINCT FROM s.service_zone
    )
),

-- 2. Identify brand-new natural keys not present in the dimension table
rows_to_insert_new AS (
    SELECT 
        s.location_id,
        s.borough,
        s.zone,
        s.service_zone
    FROM stg_zones s
    LEFT JOIN dim_zone_scd2 d 
      ON s.location_id = d.location_id
    WHERE d.location_id IS NULL
),

-- 3. Expire the previous active versions of changed records
expired_rows AS (
    UPDATE dim_zone_scd2 d
    SET 
        valid_to   = (SELECT ts FROM batch_time),
        is_current = FALSE
    FROM rows_to_expire e
    WHERE d.zone_key = e.zone_key
    RETURNING d.zone_key
)

-- 4. Insert active rows: new versions of changed records + newly arrived entities
INSERT INTO dim_zone_scd2 (
    location_id,
    borough,
    zone,
    service_zone,
    valid_from,
    valid_to,
    is_current
)
-- 4a. New versions of updated entities
SELECT 
    e.location_id,
    e.borough,
    e.zone,
    e.service_zone,
    (SELECT ts FROM batch_time),
    '9999-12-31 23:59:59'::TIMESTAMP WITHOUT TIME ZONE,
    TRUE
FROM rows_to_expire e

UNION ALL

-- 4b. Completely new entities
SELECT 
    n.location_id,
    n.borough,
    n.zone,
    n.service_zone,
    (SELECT ts FROM batch_time),
    '9999-12-31 23:59:59'::TIMESTAMP WITHOUT TIME ZONE,
    TRUE
FROM rows_to_insert_new n;

COMMIT;
```

---

## 4. History Preservation Demonstration (`modelling/scd/demo_query.sql`)

### A. Point-in-Time Historical Fact Attribution
Demonstrates how joining against the dimension using the transaction's event timestamp preserves the historical reality without being affected by downstream updates.

```sql
SELECT 
    f.trip_key,
    f.pickup_datetime,
    f.pickup_location_id,
    z.zone_key,
    z.borough AS historical_borough_at_event_time,
    z.zone,
    f.total_amount
FROM fct_trips f
JOIN dim_zone_scd2 z
  ON f.pickup_location_id = z.location_id
 AND f.pickup_datetime >= z.valid_from
 AND f.pickup_datetime <  z.valid_to
WHERE f.pickup_location_id = 4
ORDER BY f.pickup_datetime DESC;
```

### B. Theoretical Audit Proof

| Scenario | Join Condition | Attributed Borough | Analytical Validity |
| :--- | :--- | :--- | :--- |
| **Historical Audit (Trip in 2024)** | `f.pickup_datetime BETWEEN valid_from AND valid_to` | `Manhattan` (`zone_key = 1`) | **Accurate**: Preserves original state prior to rezoning. |
| **Current Transaction (Trip in Sept 2026)** | `f.pickup_datetime BETWEEN valid_from AND valid_to` | `Brooklyn` (`zone_key = 2`) | **Accurate**: Reflects new rezoned administrative status. |
| **Flawed Naive Join (SCD Type 1 style)** | `ON f.pickup_location_id = z.location_id AND z.is_current = TRUE` | `Brooklyn` (`zone_key = 2`) | **Inaccurate**: Retroactively reassigns 2024 tax/revenue to Brooklyn. |