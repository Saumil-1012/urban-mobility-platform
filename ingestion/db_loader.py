"""
db_loader.py
Creates PostgreSQL schema and loads CSV data into raw layer.
Run after generate_synthetic_data.py
"""

import pandas as pd
import psycopg2
from psycopg2 import sql
from sqlalchemy import create_engine, text
import os
import sys

DB_CONFIG = {
    "host": os.getenv("POSTGRES_HOST", "localhost"),
    "port": int(os.getenv("POSTGRES_PORT", 5432)),
    "dbname": os.getenv("POSTGRES_DB", "urban_mobility"),
    "user": os.getenv("POSTGRES_USER", "mobility_user"),
    "password": os.getenv("POSTGRES_PASSWORD", "mobility_pass"),
}

CONN_STRING = (
    f"postgresql://{DB_CONFIG['user']}:{DB_CONFIG['password']}"
    f"@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['dbname']}"
)

DDL_STATEMENTS = """
-- Create raw schema
CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS marts;

-- Raw rideshare trips
DROP TABLE IF EXISTS raw.rideshare_trips CASCADE;
CREATE TABLE raw.rideshare_trips (
    trip_id             VARCHAR(20) PRIMARY KEY,
    trip_datetime       TIMESTAMP,
    trip_date           DATE,
    trip_hour           SMALLINT,
    day_of_week         SMALLINT,
    day_name            VARCHAR(10),
    city                VARCHAR(50),
    vehicle_type        VARCHAR(20),
    distance_km         NUMERIC(8,2),
    fare_eur            NUMERIC(10,2),
    status              VARCHAR(30),
    payment_method      VARCHAR(30),
    driver_cancel_reason    VARCHAR(100),
    customer_cancel_reason  VARCHAR(100),
    incomplete_reason       VARCHAR(100),
    customer_rating     NUMERIC(3,1),
    driver_rating       NUMERIC(3,1),
    nearby_db_delay_min INTEGER,
    surge_multiplier    NUMERIC(5,2),
    loaded_at           TIMESTAMP DEFAULT NOW()
);

-- Raw DB delays
DROP TABLE IF EXISTS raw.db_delays CASCADE;
CREATE TABLE raw.db_delays (
    delay_id            VARCHAR(20) PRIMARY KEY,
    event_datetime      TIMESTAMP,
    event_date          DATE,
    event_hour          SMALLINT,
    day_of_week         SMALLINT,
    route               VARCHAR(50),
    route_distance_km   INTEGER,
    delay_minutes       INTEGER,
    delay_category      VARCHAR(20),
    delay_cause         VARCHAR(30),
    train_type          VARCHAR(20),
    passengers_affected INTEGER,
    loaded_at           TIMESTAMP DEFAULT NOW()
);

-- Raw hourly aggregates (pre-computed for ML)
DROP TABLE IF EXISTS raw.hourly_aggregates CASCADE;
CREATE TABLE raw.hourly_aggregates (
    trip_date           DATE,
    trip_hour           SMALLINT,
    city                VARCHAR(50),
    trip_count          INTEGER,
    avg_fare            NUMERIC(10,2),
    total_revenue       NUMERIC(12,2),
    avg_distance        NUMERIC(8,2),
    avg_delay_min       NUMERIC(8,2),
    max_delay_min       NUMERIC(8,2),
    total_delays        INTEGER,
    severe_delays       INTEGER,
    day_of_week         SMALLINT,
    is_weekend          SMALLINT,
    loaded_at           TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (trip_date, trip_hour, city)
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_trips_date ON raw.rideshare_trips(trip_date);
CREATE INDEX IF NOT EXISTS idx_trips_city ON raw.rideshare_trips(city);
CREATE INDEX IF NOT EXISTS idx_trips_status ON raw.rideshare_trips(status);
CREATE INDEX IF NOT EXISTS idx_delays_date ON raw.db_delays(event_date);
CREATE INDEX IF NOT EXISTS idx_delays_route ON raw.db_delays(route);
"""


def create_schema(engine):
    print("Creating database schema...")
    with engine.connect() as conn:
        for stmt in DDL_STATEMENTS.split(";"):
            stmt = stmt.strip()
            if stmt:
                conn.execute(text(stmt))
        conn.commit()
    print("  ✓ Schema created")


def load_csv(engine, csv_path: str, table: str, chunksize: int = 10_000):
    print(f"Loading {csv_path} → {table}...")
    df = pd.read_csv(csv_path)
    rows = 0
    for chunk in [df[i:i+chunksize] for i in range(0, len(df), chunksize)]:
        chunk.to_sql(
            name=table.split(".")[-1],
            schema=table.split(".")[0],
            con=engine,
            if_exists="append",
            index=False,
            method="multi"
        )
        rows += len(chunk)
        print(f"  → {rows:,} rows loaded", end="\r")
    print(f"  ✓ {rows:,} rows loaded into {table}")


def verify_counts(engine):
    tables = ["raw.rideshare_trips", "raw.db_delays", "raw.hourly_aggregates"]
    print("\nRow counts:")
    with engine.connect() as conn:
        for t in tables:
            result = conn.execute(text(f"SELECT COUNT(*) FROM {t}"))
            count = result.scalar()
            print(f"  {t:<35} → {count:>10,} rows")


def main():
    print("=" * 50)
    print("Urban Mobility Platform — DB Loader")
    print("=" * 50)

    engine = create_engine(CONN_STRING, echo=False)

    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        print("  ✓ Database connection OK")
    except Exception as e:
        print(f"  ✗ DB connection failed: {e}")
        sys.exit(1)

    create_schema(engine)
    load_csv(engine, "data/rideshare_trips.csv", "raw.rideshare_trips")
    load_csv(engine, "data/db_delays.csv", "raw.db_delays")
    load_csv(engine, "data/hourly_aggregates.csv", "raw.hourly_aggregates")
    verify_counts(engine)
    print("\n✅ Data load complete!")


if __name__ == "__main__":
    main()
