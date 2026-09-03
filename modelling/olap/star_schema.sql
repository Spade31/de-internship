BEGIN;

-- Drop existing OLAP tables if re-running
DROP TABLE IF EXISTS fct_trips CASCADE;
DROP TABLE IF EXISTS dim_zone CASCADE;
DROP TABLE IF EXISTS dim_date CASCADE;
DROP TABLE IF EXISTS dim_vendor CASCADE;
DROP TABLE IF EXISTS dim_payment_type CASCADE;
DROP TABLE IF EXISTS dim_rate_code CASCADE;
mkdir -p ~/de-internship/modelling/star

# 1. Create DDL file
cat << 'EOF' > ~/de-internship/modelling/star/ddl.sql
DROP TABLE IF EXISTS fct_trips CASCADE;
DROP TABLE IF EXISTS dim_date CASCADE;
DROP TABLE IF EXISTS dim_zone CASCADE;
DROP TABLE IF EXISTS dim_vendor CASCADE;
DROP TABLE IF EXISTS dim_payment_type CASCADE;
DROP TABLE IF EXISTS dim_rate_code CASCADE;

CREATE TABLE dim_date (
    date_key INT PRIMARY KEY,
    full_date DATE NOT NULL,
    year INT NOT NULL,
    quarter INT NOT NULL,
    month INT NOT NULL,
    month_name VARCHAR(20) NOT NULL,
    day_of_month INT NOT NULL,
    day_of_week INT NOT NULL,
    day_name VARCHAR(20) NOT NULL,
    is_weekend BOOLEAN NOT NULL
);

CREATE TABLE dim_zone (
    location_id INT PRIMARY KEY,
    borough VARCHAR(50) NOT NULL,
    zone VARCHAR(100) NOT NULL,
    service_zone VARCHAR(50) NOT NULL
);

CREATE TABLE dim_vendor (
    vendor_key SMALLINT PRIMARY KEY,
    vendor_name VARCHAR(50) NOT NULL
);

CREATE TABLE dim_payment_type (
    payment_type_key SMALLINT PRIMARY KEY,
    payment_description VARCHAR(50) NOT NULL
);

CREATE TABLE dim_rate_code (
    rate_code_key SMALLINT PRIMARY KEY,
    rate_code_description VARCHAR(50) NOT NULL
);

CREATE TABLE fct_trips (
    trip_key BIGSERIAL PRIMARY KEY,
    pickup_date_key INT NOT NULL REFERENCES dim_date(date_key),
    dropoff_date_key INT NOT NULL REFERENCES dim_date(date_key),
    pickup_location_id INT NOT NULL REFERENCES dim_zone(location_id),
    dropoff_location_id INT NOT NULL REFERENCES dim_zone(location_id),
    vendor_key SMALLINT NOT NULL REFERENCES dim_vendor(vendor_key),
    payment_type_key SMALLINT NOT NULL REFERENCES dim_payment_type(payment_type_key),
    rate_code_key SMALLINT NOT NULL REFERENCES dim_rate_code(rate_code_key),
    pickup_datetime TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    dropoff_datetime TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    passenger_count SMALLINT NOT NULL DEFAULT 1,
    trip_distance NUMERIC(8, 2) NOT NULL DEFAULT 0.00,
    fare_amount NUMERIC(8, 2) NOT NULL DEFAULT 0.00,
    extra NUMERIC(8, 2) NOT NULL DEFAULT 0.00,
    mta_tax NUMERIC(8, 2) NOT NULL DEFAULT 0.00,
    tip_amount NUMERIC(8, 2) NOT NULL DEFAULT 0.00,
    tolls_amount NUMERIC(8, 2) NOT NULL DEFAULT 0.00,
    improvement_surcharge NUMERIC(8, 2) NOT NULL DEFAULT 0.00,
    total_amount NUMERIC(8, 2) NOT NULL DEFAULT 0.00,
    trip_duration_seconds INT NOT NULL DEFAULT 0
);

CREATE INDEX idx_fct_pickup_date ON fct_trips(pickup_date_key);
CREATE INDEX idx_fct_dropoff_date ON fct_trips(dropoff_date_key);
CREATE INDEX idx_fct_pickup_loc ON fct_trips(pickup_location_id);
CREATE INDEX idx_fct_dropoff_loc ON fct_trips(dropoff_location_id);
CREATE INDEX idx_fct_vendor ON fct_trips(vendor_key);
CREATE INDEX idx_fct_payment_type ON fct_trips(payment_type_key);
EOF

# 2. Create Load SQL file
cat << 'EOF' > ~/de-internship/modelling/star/load.sql
INSERT INTO dim_vendor (vendor_key, vendor_name) VALUES
    (1, 'Creative Mobile Technologies, LLC'),
    (2, 'VeriFone Inc.')
ON CONFLICT (vendor_key) DO NOTHING;

INSERT INTO dim_payment_type (payment_type_key, payment_description) VALUES
    (1, 'Credit card'),
    (2, 'Cash'),
    (3, 'No charge'),
    (4, 'Dispute'),
    (5, 'Unknown'),
    (6, 'Voided trip')
ON CONFLICT (payment_type_key) DO NOTHING;

INSERT INTO dim_rate_code (rate_code_key, rate_code_description) VALUES
    (1, 'Standard rate'),
    (2, 'JFK'),
    (3, 'Newark'),
    (4, 'Nassau or Westchester'),
    (5, 'Negotiated fare'),
    (6, 'Group ride'),
    (99, 'Special / Unknown')
ON CONFLICT (rate_code_key) DO NOTHING;

INSERT INTO dim_zone (location_id, borough, zone, service_zone)
SELECT 
    location_id::INT,
    COALESCE(borough, 'Unknown'),
    COALESCE(zone, 'Unknown'),
    COALESCE(service_zone, 'Unknown')
FROM taxi_zones
ON CONFLICT (location_id) DO UPDATE SET
    borough = EXCLUDED.borough,
    zone = EXCLUDED.zone,
    service_zone = EXCLUDED.service_zone;

INSERT INTO dim_zone (location_id, borough, zone, service_zone)
VALUES (264, 'Unknown', 'NV/Unknown', 'Unknown')
ON CONFLICT (location_id) DO NOTHING;

INSERT INTO dim_date (
    date_key, full_date, year, quarter, month, month_name, 
    day_of_month, day_of_week, day_name, is_weekend
)
SELECT
    (EXTRACT(YEAR FROM d)::INT * 10000 + EXTRACT(MONTH FROM d)::INT * 100 + EXTRACT(DAY FROM d)::INT) AS date_key,
    d::DATE AS full_date,
    EXTRACT(YEAR FROM d)::INT AS year,
    EXTRACT(QUARTER FROM d)::INT AS quarter,
    EXTRACT(MONTH FROM d)::INT AS month,
    TRIM(TO_CHAR(d, 'Month')) AS month_name,
    EXTRACT(DAY FROM d)::INT AS day_of_month,
    EXTRACT(ISODOW FROM d)::INT AS day_of_week,
    TRIM(TO_CHAR(d, 'Day')) AS day_name,
    CASE WHEN EXTRACT(ISODOW FROM d) IN (6, 7) THEN TRUE ELSE FALSE END AS is_weekend
FROM generate_series(
    '2015-01-01'::DATE,
    '2025-12-31'::DATE,
    '1 day'::INTERVAL
) AS d
ON CONFLICT (date_key) DO NOTHING;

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
    (EXTRACT(YEAR FROM t.tpep_pickup_datetime)::INT * 10000 + 
     EXTRACT(MONTH FROM t.tpep_pickup_datetime)::INT * 100 + 
     EXTRACT(DAY FROM t.tpep_pickup_datetime)::INT),
    (EXTRACT(YEAR FROM t.tpep_dropoff_datetime)::INT * 10000 + 
     EXTRACT(MONTH FROM t.tpep_dropoff_datetime)::INT * 100 + 
     EXTRACT(DAY FROM t.tpep_dropoff_datetime)::INT),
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
WHERE t.tpep_pickup_datetime IS NOT NULL 
  AND t.tpep_dropoff_datetime IS NOT NULL
  AND (EXTRACT(YEAR FROM t.tpep_pickup_datetime)::INT * 10000 + 
       EXTRACT(MONTH FROM t.tpep_pickup_datetime)::INT * 100 + 
       EXTRACT(DAY FROM t.tpep_pickup_datetime)::INT) BETWEEN 20150101 AND 20251231
  AND (EXTRACT(YEAR FROM t.tpep_dropoff_datetime)::INT * 10000 + 
       EXTRACT(MONTH FROM t.tpep_dropoff_datetime)::INT * 100 + 
       EXTRACT(DAY FROM t.tpep_dropoff_datetime)::INT) BETWEEN 20150101 AND 20251231;
EOF

# 3. Create Business Queries SQL file
cat << 'EOF' > ~/de-internship/modelling/star/business_queries.sql
-- Query 1: Weekend vs. Weekday Revenue & Duration Comparison
SELECT 
    d.day_name,
    d.is_weekend,
    COUNT(f.trip_key) AS total_trips,
    ROUND(SUM(f.total_amount), 2) AS total_revenue_usd,
    ROUND(AVG(f.fare_amount), 2) AS avg_fare_usd,
    ROUND(AVG(f.trip_duration_seconds) / 60.0, 2) AS avg_duration_minutes,
    ROUND(AVG(f.trip_distance), 2) AS avg_distance_miles
FROM fct_trips f
JOIN dim_date d ON f.pickup_date_key = d.date_key
GROUP BY d.day_name, d.is_weekend, d.day_of_week
ORDER BY d.day_of_week;

-- Query 2: Borough-to-Borough Transit Matrix & Tipping Percentages
SELECT 
    pu_zone.borough AS pickup_borough,
    do_zone.borough AS dropoff_borough,
    p.payment_description,
    COUNT(f.trip_key) AS total_trips,
    ROUND(SUM(f.total_amount), 2) AS total_revenue_usd,
    ROUND(AVG(f.tip_amount), 2) AS avg_tip_usd,
    ROUND((SUM(f.tip_amount) / NULLIF(SUM(f.fare_amount), 0)) * 100, 2) AS tip_percentage_of_fare
FROM fct_trips f
JOIN dim_zone pu_zone ON f.pickup_location_id = pu_zone.location_id
JOIN dim_zone do_zone ON f.dropoff_location_id = do_zone.location_id
JOIN dim_payment_type p ON f.payment_type_key = p.payment_type_key
WHERE pu_zone.borough <> 'Unknown' 
  AND do_zone.borough <> 'Unknown'
GROUP BY pu_zone.borough, do_zone.borough, p.payment_description
HAVING COUNT(f.trip_key) > 5000
ORDER BY total_revenue_usd DESC
LIMIT 15;

-- Query 3: Airport Fare & Surcharge Utilization per Taxi Vendor
SELECT 
    v.vendor_name,
    r.rate_code_description,
    COUNT(f.trip_key) AS total_trips,
    ROUND(SUM(f.fare_amount), 2) AS total_fare_usd,
    ROUND(AVG(f.fare_amount), 2) AS avg_fare_usd,
    ROUND(AVG(f.trip_distance), 2) AS avg_distance_miles,
    ROUND(SUM(f.tolls_amount), 2) AS total_tolls_collected
FROM fct_trips f
JOIN dim_vendor v ON f.vendor_key = v.vendor_key
JOIN dim_rate_code r ON f.rate_code_key = r.rate_code_key
GROUP BY v.vendor_name, r.rate_code_description
ORDER BY v.vendor_name, total_trips DESC;
EOF

# 4. Create README.md Deliverable file
cat << 'EOF' > ~/de-internship/modelling/star/README.md
# NYC Yellow Taxi Star Schema Deliverable

## 1. Schema Architecture & Visual Diagram
-- 1. Date Dimension
CREATE TABLE dim_date (
    date_key INT PRIMARY KEY,
    full_date DATE NOT NULL UNIQUE,
    day_of_week SMALLINT NOT NULL,
    day_name VARCHAR(10) NOT NULL,
    day_of_month SMALLINT NOT NULL,
    day_of_year SMALLINT NOT NULL,
    is_weekend BOOLEAN NOT NULL,
    week_of_year SMALLINT NOT NULL,
    month_num SMALLINT NOT NULL,
    month_name VARCHAR(10) NOT NULL,
    month_name_short VARCHAR(3) NOT NULL,
    quarter SMALLINT NOT NULL,
    year SMALLINT NOT NULL
);

-- 2. Zone Dimension (Relaxed NOT NULL to accommodate NV/Unknown zones)
CREATE TABLE dim_zone (
    location_id INT PRIMARY KEY,
    borough VARCHAR(50) DEFAULT 'Unknown',
    zone_name VARCHAR(100) DEFAULT 'Unknown',
    service_zone VARCHAR(50) DEFAULT 'Unknown'
);

-- 3. Vendor Dimension
CREATE TABLE dim_vendor (
    vendor_key SMALLINT PRIMARY KEY,
    vendor_name VARCHAR(50) NOT NULL
);

-- 4. Payment Type Dimension
CREATE TABLE dim_payment_type (
    payment_type_key SMALLINT PRIMARY KEY,
    payment_description VARCHAR(50) NOT NULL
);

-- 5. Rate Code Dimension
CREATE TABLE dim_rate_code (
    rate_code_key SMALLINT PRIMARY KEY,
    rate_description VARCHAR(50) NOT NULL
);

-- 6. Central Fact Table (fct_trips)
CREATE TABLE fct_trips (
    trip_key BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    pickup_date_key INT NOT NULL REFERENCES dim_date(date_key),
    dropoff_date_key INT NOT NULL REFERENCES dim_date(date_key),
    pickup_location_id INT NOT NULL REFERENCES dim_zone(location_id),
    dropoff_location_id INT NOT NULL REFERENCES dim_zone(location_id),
    vendor_key SMALLINT NOT NULL REFERENCES dim_vendor(vendor_key),
    payment_type_key SMALLINT NOT NULL REFERENCES dim_payment_type(payment_type_key),
    rate_code_key SMALLINT NOT NULL REFERENCES dim_rate_code(rate_code_key),
    pickup_datetime TIMESTAMPTZ NOT NULL,
    dropoff_datetime TIMESTAMPTZ NOT NULL,
    passenger_count SMALLINT,
    trip_distance NUMERIC(8, 2) NOT NULL,
    fare_amount NUMERIC(8, 2) NOT NULL,
    extra NUMERIC(8, 2) NOT NULL DEFAULT 0.00,
    mta_tax NUMERIC(8, 2) NOT NULL DEFAULT 0.00,
    tip_amount NUMERIC(8, 2) NOT NULL DEFAULT 0.00,
    tolls_amount NUMERIC(8, 2) NOT NULL DEFAULT 0.00,
    improvement_surcharge NUMERIC(8, 2) NOT NULL DEFAULT 0.00,
    total_amount NUMERIC(8, 2) NOT NULL,
    trip_duration_seconds INT NOT NULL
);

-- Indexes for performance
CREATE INDEX idx_fct_pickup_date ON fct_trips(pickup_date_key);
CREATE INDEX idx_fct_pickup_loc ON fct_trips(pickup_location_id);
CREATE INDEX idx_fct_vendor ON fct_trips(vendor_key);

-- Populate Date Dimension (2020-2030)
INSERT INTO dim_date (
    date_key, full_date, day_of_week, day_name, day_of_month,
    day_of_year, is_weekend, week_of_year, month_num, month_name,
    month_name_short, quarter, year
)
SELECT
    TO_CHAR(datum, 'YYYYMMDD')::INT,
    datum,
    EXTRACT(ISODOW FROM datum)::SMALLINT,
    TO_CHAR(datum, 'FMDay'),
    EXTRACT(DAY FROM datum)::SMALLINT,
    EXTRACT(DOY FROM datum)::SMALLINT,
    CASE WHEN EXTRACT(ISODOW FROM datum) IN (6, 7) THEN TRUE ELSE FALSE END,
    EXTRACT(WEEK FROM datum)::SMALLINT,
    EXTRACT(MONTH FROM datum)::SMALLINT,
    TO_CHAR(datum, 'FMMonth'),
    TO_CHAR(datum, 'Mon'),
    EXTRACT(QUARTER FROM datum)::SMALLINT,
    EXTRACT(YEAR FROM datum)::SMALLINT
FROM GENERATE_SERIES('2020-01-01'::DATE, '2030-12-31'::DATE, '1 day'::INTERVAL) AS datum;

-- Populate Static Lookup Dimensions
INSERT INTO dim_vendor (vendor_key, vendor_name) VALUES
    (1, 'Creative Mobile Technologies, LLC'),
    (2, 'VeriFone Inc.');

INSERT INTO dim_payment_type (payment_type_key, payment_description) VALUES
    (1, 'Credit card'),
    (2, 'Cash'),
    (3, 'No charge'),
    (4, 'Dispute'),
    (5, 'Unknown'),
    (6, 'Voided trip');

INSERT INTO dim_rate_code (rate_code_key, rate_description) VALUES
    (1, 'Standard rate'),
    (2, 'JFK'),
    (3, 'Newark'),
    (4, 'Nassau or Westchester'),
    (5, 'Negotiated fare'),
    (6, 'Group ride'),
    (99, 'Special / Null rate');

-- Populate Zone Dimension from staging (Handling NULL values via COALESCE)
INSERT INTO dim_zone (location_id, borough, zone_name, service_zone)
SELECT 
    location_id,
    COALESCE(borough, 'Unknown'),
    COALESCE(zone, 'Unknown'),
    COALESCE(service_zone, 'Unknown')
FROM taxi_zones
ON CONFLICT (location_id) DO NOTHING;

COMMIT;
