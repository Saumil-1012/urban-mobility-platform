-- ============================================================
-- Urban Mobility Intelligence Platform - Database Schema
-- ============================================================

-- Create schemas
CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS marts;

-- ============================================================
-- RAW LAYER: Landing zone for ingested data
-- ============================================================

CREATE TABLE IF NOT EXISTS raw.db_delays (
    id              SERIAL PRIMARY KEY,
    ingested_at     TIMESTAMP DEFAULT NOW(),
    train_id        VARCHAR(50),
    line_name       VARCHAR(100),
    route_from      VARCHAR(150),
    route_to        VARCHAR(150),
    scheduled_dep   TIMESTAMP,
    actual_dep      TIMESTAMP,
    delay_minutes   INTEGER,
    delay_reason    VARCHAR(200),
    station         VARCHAR(150),
    train_type      VARCHAR(50),
    source_date     DATE
);

CREATE TABLE IF NOT EXISTS raw.rideshare_trips (
    id              SERIAL PRIMARY KEY,
    ingested_at     TIMESTAMP DEFAULT NOW(),
    trip_id         VARCHAR(50) UNIQUE,
    booking_ts      TIMESTAMP,
    pickup_lat      DECIMAL(9,6),
    pickup_lon      DECIMAL(9,6),
    dropoff_lat     DECIMAL(9,6),
    dropoff_lon     DECIMAL(9,6),
    pickup_zone     VARCHAR(100),
    dropoff_zone    VARCHAR(100),
    city            VARCHAR(50),
    vehicle_type    VARCHAR(50),
    trip_status     VARCHAR(30),
    distance_km     DECIMAL(8,3),
    duration_min    INTEGER,
    fare_eur        DECIMAL(8,2),
    surge_multiplier DECIMAL(4,2),
    driver_rating   DECIMAL(3,2),
    customer_rating DECIMAL(3,2),
    payment_method  VARCHAR(30),
    weather_cond    VARCHAR(50),
    temp_celsius    DECIMAL(5,2),
    source_date     DATE
);

CREATE TABLE IF NOT EXISTS raw.data_quality_log (
    id              SERIAL PRIMARY KEY,
    logged_at       TIMESTAMP DEFAULT NOW(),
    table_name      VARCHAR(100),
    check_name      VARCHAR(100),
    status          VARCHAR(20),
    rows_checked    INTEGER,
    rows_failed     INTEGER,
    details         TEXT
);

-- ============================================================
-- STAGING LAYER: Cleaned and typed data
-- ============================================================

CREATE TABLE IF NOT EXISTS staging.stg_db_delays (
    delay_id        VARCHAR(50) PRIMARY KEY,
    train_id        VARCHAR(50) NOT NULL,
    line_name       VARCHAR(100),
    route_from      VARCHAR(150),
    route_to        VARCHAR(150),
    scheduled_dep   TIMESTAMP,
    actual_dep      TIMESTAMP,
    delay_minutes   INTEGER DEFAULT 0,
    is_cancelled    BOOLEAN DEFAULT FALSE,
    delay_reason    VARCHAR(200),
    delay_category  VARCHAR(50),
    station         VARCHAR(150),
    train_type      VARCHAR(50),
    source_date     DATE,
    loaded_at       TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS staging.stg_rideshare_trips (
    trip_id         VARCHAR(50) PRIMARY KEY,
    booking_ts      TIMESTAMP NOT NULL,
    booking_hour    INTEGER,
    booking_dow     INTEGER,
    booking_date    DATE,
    pickup_zone     VARCHAR(100),
    dropoff_zone    VARCHAR(100),
    city            VARCHAR(50),
    vehicle_type    VARCHAR(50),
    trip_status     VARCHAR(30),
    is_completed    BOOLEAN,
    is_cancelled    BOOLEAN,
    distance_km     DECIMAL(8,3),
    duration_min    INTEGER,
    fare_eur        DECIMAL(8,2),
    fare_per_km     DECIMAL(8,3),
    surge_multiplier DECIMAL(4,2),
    driver_rating   DECIMAL(3,2),
    customer_rating DECIMAL(3,2),
    payment_method  VARCHAR(30),
    weather_cond    VARCHAR(50),
    temp_celsius    DECIMAL(5,2),
    source_date     DATE,
    loaded_at       TIMESTAMP DEFAULT NOW()
);

-- ============================================================
-- MARTS LAYER: Business-ready aggregated tables
-- ============================================================

-- Fact: trips (denormalized for analysis)
CREATE TABLE IF NOT EXISTS marts.fct_trips (
    trip_id         VARCHAR(50) PRIMARY KEY,
    booking_ts      TIMESTAMP,
    booking_date    DATE,
    booking_hour    INTEGER,
    booking_dow     INTEGER,
    city            VARCHAR(50),
    pickup_zone     VARCHAR(100),
    dropoff_zone    VARCHAR(100),
    vehicle_type    VARCHAR(50),
    trip_status     VARCHAR(30),
    is_completed    BOOLEAN,
    distance_km     DECIMAL(8,3),
    duration_min    INTEGER,
    fare_eur        DECIMAL(8,2),
    surge_multiplier DECIMAL(4,2),
    driver_rating   DECIMAL(3,2),
    avg_delay_nearby INTEGER,
    weather_cond    VARCHAR(50),
    loaded_at       TIMESTAMP DEFAULT NOW()
);

-- Fact: delays summary
CREATE TABLE IF NOT EXISTS marts.fct_delays (
    delay_id        VARCHAR(50) PRIMARY KEY,
    train_id        VARCHAR(50),
    line_name       VARCHAR(100),
    station         VARCHAR(150),
    delay_date      DATE,
    delay_hour      INTEGER,
    delay_minutes   INTEGER,
    delay_category  VARCHAR(50),
    delay_reason    VARCHAR(200),
    is_cancelled    BOOLEAN,
    train_type      VARCHAR(50),
    loaded_at       TIMESTAMP DEFAULT NOW()
);

-- Aggregate: hourly demand
CREATE TABLE IF NOT EXISTS marts.agg_hourly_demand (
    id              SERIAL PRIMARY KEY,
    city            VARCHAR(50),
    agg_date        DATE,
    agg_hour        INTEGER,
    total_trips     INTEGER,
    completed_trips INTEGER,
    cancelled_trips INTEGER,
    completion_rate DECIMAL(5,4),
    avg_fare_eur    DECIMAL(8,2),
    total_revenue   DECIMAL(12,2),
    avg_surge       DECIMAL(4,2),
    avg_delay_min   DECIMAL(8,2),
    trips_during_delay INTEGER,
    loaded_at       TIMESTAMP DEFAULT NOW(),
    UNIQUE (city, agg_date, agg_hour)
);

-- Aggregate: zone performance
CREATE TABLE IF NOT EXISTS marts.agg_zone_performance (
    id              SERIAL PRIMARY KEY,
    city            VARCHAR(50),
    zone            VARCHAR(100),
    perf_date       DATE,
    total_pickups   INTEGER,
    total_dropoffs  INTEGER,
    total_trips     INTEGER,
    total_revenue   DECIMAL(12,2),
    avg_fare        DECIMAL(8,2),
    avg_driver_rating DECIMAL(3,2),
    cancel_rate     DECIMAL(5,4),
    loaded_at       TIMESTAMP DEFAULT NOW(),
    UNIQUE (city, zone, perf_date)
);

-- Aggregate: vehicle performance
CREATE TABLE IF NOT EXISTS marts.agg_vehicle_performance (
    id              SERIAL PRIMARY KEY,
    vehicle_type    VARCHAR(50),
    perf_date       DATE,
    total_trips     INTEGER,
    completed_trips INTEGER,
    total_revenue   DECIMAL(12,2),
    avg_fare        DECIMAL(8,2),
    avg_distance_km DECIMAL(8,3),
    avg_duration_min DECIMAL(8,2),
    avg_driver_rating DECIMAL(3,2),
    avg_customer_rating DECIMAL(3,2),
    cancel_rate     DECIMAL(5,4),
    loaded_at       TIMESTAMP DEFAULT NOW(),
    UNIQUE (vehicle_type, perf_date)
);

-- Dimension: zones
CREATE TABLE IF NOT EXISTS marts.dim_zones (
    zone_id         SERIAL PRIMARY KEY,
    city            VARCHAR(50),
    zone_name       VARCHAR(100),
    lat_center      DECIMAL(9,6),
    lon_center      DECIMAL(9,6),
    zone_type       VARCHAR(50),
    UNIQUE (city, zone_name)
);

-- Insert zone dimension data for Munich & Berlin
INSERT INTO marts.dim_zones (city, zone_name, lat_center, lon_center, zone_type)
VALUES
  ('Munich', 'Maxvorstadt', 48.1508, 11.5801, 'inner'),
  ('Munich', 'Schwabing', 48.1641, 11.5840, 'inner'),
  ('Munich', 'Marienplatz', 48.1374, 11.5755, 'center'),
  ('Munich', 'Munich Airport', 48.3538, 11.7861, 'transport_hub'),
  ('Munich', 'Hauptbahnhof', 48.1402, 11.5600, 'transport_hub'),
  ('Munich', 'Pasing', 48.1497, 11.4617, 'outer'),
  ('Munich', 'Neuhausen', 48.1528, 11.5342, 'inner'),
  ('Munich', 'Sendling', 48.1217, 11.5480, 'inner'),
  ('Munich', 'Bogenhausen', 48.1551, 11.6173, 'outer'),
  ('Munich', 'Riem', 48.1333, 11.6833, 'outer'),
  ('Berlin', 'Mitte', 52.5200, 13.4050, 'center'),
  ('Berlin', 'Prenzlauer Berg', 52.5400, 13.4200, 'inner'),
  ('Berlin', 'Kreuzberg', 52.4994, 13.4030, 'inner'),
  ('Berlin', 'Charlottenburg', 52.5167, 13.3040, 'inner'),
  ('Berlin', 'BER Airport', 52.3667, 13.5033, 'transport_hub'),
  ('Berlin', 'Hauptbahnhof', 52.5252, 13.3694, 'transport_hub'),
  ('Berlin', 'Friedrichshain', 52.5139, 13.4548, 'inner'),
  ('Berlin', 'Neukölln', 52.4811, 13.4351, 'outer'),
  ('Berlin', 'Spandau', 52.5353, 13.2028, 'outer'),
  ('Berlin', 'Steglitz', 52.4558, 13.3234, 'outer')
ON CONFLICT (city, zone_name) DO NOTHING;

-- ============================================================
-- Indexes for performance
-- ============================================================
CREATE INDEX IF NOT EXISTS idx_rideshare_booking_ts ON raw.rideshare_trips(booking_ts);
CREATE INDEX IF NOT EXISTS idx_rideshare_city ON raw.rideshare_trips(city);
CREATE INDEX IF NOT EXISTS idx_delays_source_date ON raw.db_delays(source_date);
CREATE INDEX IF NOT EXISTS idx_stg_trips_date ON staging.stg_rideshare_trips(booking_date);
CREATE INDEX IF NOT EXISTS idx_stg_trips_city ON staging.stg_rideshare_trips(city);
CREATE INDEX IF NOT EXISTS idx_fct_trips_date ON marts.fct_trips(booking_date);
CREATE INDEX IF NOT EXISTS idx_agg_hourly_date ON marts.agg_hourly_demand(agg_date, city);
CREATE INDEX IF NOT EXISTS idx_agg_zone_date ON marts.agg_zone_performance(perf_date, city);

GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA raw TO mobility;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA staging TO mobility;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA marts TO mobility;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA raw TO mobility;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA staging TO mobility;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA marts TO mobility;
