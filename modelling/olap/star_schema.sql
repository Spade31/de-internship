BEGIN;

-- Drop existing OLAP tables if re-running
DROP TABLE IF EXISTS fct_trips CASCADE;
DROP TABLE IF EXISTS dim_zone CASCADE;
DROP TABLE IF EXISTS dim_date CASCADE;
DROP TABLE IF EXISTS dim_vendor CASCADE;
DROP TABLE IF EXISTS dim_payment_type CASCADE;
DROP TABLE IF EXISTS dim_rate_code CASCADE;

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
