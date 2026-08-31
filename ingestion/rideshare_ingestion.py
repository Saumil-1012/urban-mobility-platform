"""
Rideshare Trip Data Generator
------------------------------
Generates realistic synthetic rideshare trip data for Munich and Berlin.
Demand patterns are modelled on real urban mobility research:
  - Rush hour spikes (7-9am, 5-7pm)
  - Weekend nightlife (Fri/Sat 10pm-2am)
  - Airport demand on Mon/Fri mornings
  - Weather-driven surge pricing
  - Delay-correlated demand spikes near transport hubs
"""

import os
import uuid
import logging
import psycopg2
import psycopg2.extras
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Optional

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)


# ── Config ────────────────────────────────────────────────────────────────────

CITIES = {
    "Munich": {
        "zones": [
            "Maxvorstadt", "Schwabing", "Marienplatz", "Munich Airport",
            "Hauptbahnhof", "Pasing", "Neuhausen", "Sendling",
            "Bogenhausen", "Riem",
        ],
        "hub_zones": ["Hauptbahnhof", "Munich Airport"],
        "center": (48.1374, 11.5755),
    },
    "Berlin": {
        "zones": [
            "Mitte", "Prenzlauer Berg", "Kreuzberg", "Charlottenburg",
            "BER Airport", "Hauptbahnhof", "Friedrichshain",
            "Neukölln", "Spandau", "Steglitz",
        ],
        "hub_zones": ["Hauptbahnhof", "BER Airport"],
        "center": (52.5200, 13.4050),
    },
}

VEHICLE_TYPES = ["UberX", "UberComfort", "UberXL", "UberBlack", "UberPool"]
VEHICLE_WEIGHTS = [0.45, 0.20, 0.15, 0.10, 0.10]

PAYMENT_METHODS = ["credit_card", "debit_card", "paypal", "apple_pay", "cash"]
PAYMENT_WEIGHTS = [0.40, 0.25, 0.15, 0.15, 0.05]

WEATHER_CONDITIONS = ["clear", "cloudy", "rain", "heavy_rain", "snow", "fog"]
WEATHER_WEIGHTS = [0.35, 0.30, 0.20, 0.08, 0.05, 0.02]

TRIP_STATUSES = ["completed", "cancelled_driver", "cancelled_customer", "incomplete"]
STATUS_WEIGHTS = [0.623, 0.181, 0.071, 0.125]

FARE_BASE = {"UberX": 3.5, "UberComfort": 5.0, "UberXL": 6.0, "UberBlack": 8.0, "UberPool": 2.5}
FARE_PER_KM = {"UberX": 1.2, "UberComfort": 1.6, "UberXL": 1.8, "UberBlack": 2.5, "UberPool": 0.9}


def get_db_conn():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", 5432)),
        dbname=os.getenv("DB_NAME", "mobility_db"),
        user=os.getenv("DB_USER", "mobility"),
        password=os.getenv("DB_PASSWORD", "mobility123"),
    )


def hour_demand_multiplier(hour: int, dow: int, city: str) -> float:
    """Return demand multiplier for given hour and day of week."""
    # Base hourly profile
    hourly = [
        0.15, 0.08, 0.06, 0.05, 0.07, 0.15,  # 0-5
        0.35, 0.80, 1.00, 0.75, 0.55, 0.60,  # 6-11
        0.70, 0.65, 0.55, 0.65, 0.90, 1.00,  # 12-17
        0.95, 0.80, 0.70, 0.75, 0.65, 0.40,  # 18-23
    ]
    mult = hourly[hour]
    # Weekend night boost
    if dow in [4, 5] and hour in [22, 23, 0, 1, 2]:
        mult *= 1.8
    # Weekday rush boost
    if dow < 5 and hour in [7, 8, 17, 18]:
        mult *= 1.3
    # Sunday morning quiet
    if dow == 6 and hour in range(8, 12):
        mult *= 0.6
    return mult


def surge_from_weather(weather: str, delay_nearby: int) -> float:
    """Calculate surge multiplier based on weather and nearby train delays."""
    base = 1.0
    weather_surge = {"clear": 0.0, "cloudy": 0.0, "rain": 0.3, "heavy_rain": 0.6, "snow": 0.8, "fog": 0.2}
    base += weather_surge.get(weather, 0)
    if delay_nearby > 20:
        base += 0.4
    elif delay_nearby > 10:
        base += 0.2
    elif delay_nearby > 5:
        base += 0.1
    return round(min(base, 3.0), 2)


def generate_coord_near(center: tuple, radius_km: float, rng) -> tuple:
    """Generate a random lat/lon near a center point within radius_km."""
    lat_offset = rng.uniform(-radius_km / 111, radius_km / 111)
    lon_offset = rng.uniform(-radius_km / 85, radius_km / 85)
    return (round(center[0] + lat_offset, 6), round(center[1] + lon_offset, 6))


def generate_trips(date_start: datetime.date, date_end: datetime.date) -> List[Dict]:
    rng = np.random.default_rng(seed=42)
    records = []

    current = date_start
    while current <= date_end:
        dow = current.weekday()
        weather = rng.choice(WEATHER_CONDITIONS, p=WEATHER_WEIGHTS)
        temp = round(float(rng.uniform(2, 28)) - (10 if weather in ["snow"] else 0), 1)

        for city, cfg in CITIES.items():
            zones = cfg["zones"]
            hub_zones = cfg["hub_zones"]
            center = cfg["center"]

            # Base trips per day per city
            base_daily = 800 if current.weekday() < 5 else 950
            if weather in ["heavy_rain", "snow"]:
                base_daily = int(base_daily * 1.2)

            for hour in range(24):
                mult = hour_demand_multiplier(hour, dow, city)
                n_trips = max(1, int(base_daily / 24 * mult * rng.uniform(0.85, 1.15)))

                # Simulate avg delay in area for this hour (0-40 min range)
                delay_nearby = int(rng.integers(0, 40))
                # Mon/Fri morning: higher delays
                if dow in [0, 4] and hour in [7, 8, 9]:
                    delay_nearby = int(rng.integers(10, 40))

                surge = surge_from_weather(str(weather), delay_nearby)

                for _ in range(n_trips):
                    minute = int(rng.integers(0, 60))
                    second = int(rng.integers(0, 60))
                    booking_ts = datetime(current.year, current.month, current.day, hour, minute, second)

                    vehicle = str(rng.choice(VEHICLE_TYPES, p=VEHICLE_WEIGHTS))
                    status_idx = int(rng.choice(len(TRIP_STATUSES), p=STATUS_WEIGHTS))
                    status = TRIP_STATUSES[status_idx]

                    # Airport trips more likely Mon/Fri mornings
                    pickup_zone = str(rng.choice(zones))
                    if dow in [0, 4] and hour in [5, 6, 7, 8] and rng.random() > 0.6:
                        pickup_zone = rng.choice(hub_zones)
                    dropoff_zone = str(rng.choice(zones))

                    # Hub zone trips are longer
                    if pickup_zone in hub_zones or dropoff_zone in hub_zones:
                        distance = round(float(rng.uniform(15, 45)), 3)
                    else:
                        distance = round(float(rng.uniform(1.5, 18)), 3)

                    duration = max(5, int(distance * rng.uniform(3.5, 6.5)))

                    base_fare = FARE_BASE.get(vehicle, 3.5)
                    per_km = FARE_PER_KM.get(vehicle, 1.2)
                    fare = round((base_fare + per_km * distance) * surge, 2)

                    pickup_coord = generate_coord_near(center, distance / 2, rng)
                    dropoff_coord = generate_coord_near(center, distance / 2, rng)

                    driver_rating = round(float(rng.uniform(3.5, 5.0)), 2) if status == "completed" else None
                    customer_rating = round(float(rng.uniform(3.5, 5.0)), 2) if status == "completed" else None

                    records.append({
                        "trip_id": str(uuid.uuid4()),
                        "booking_ts": booking_ts,
                        "pickup_lat": pickup_coord[0],
                        "pickup_lon": pickup_coord[1],
                        "dropoff_lat": dropoff_coord[0],
                        "dropoff_lon": dropoff_coord[1],
                        "pickup_zone": pickup_zone,
                        "dropoff_zone": dropoff_zone,
                        "city": city,
                        "vehicle_type": vehicle,
                        "trip_status": status,
                        "distance_km": distance if status == "completed" else None,
                        "duration_min": duration if status == "completed" else None,
                        "fare_eur": fare if status == "completed" else None,
                        "surge_multiplier": surge,
                        "driver_rating": driver_rating,
                        "customer_rating": customer_rating,
                        "payment_method": str(rng.choice(PAYMENT_METHODS, p=PAYMENT_WEIGHTS)),
                        "weather_cond": str(weather),
                        "temp_celsius": temp,
                        "source_date": current,
                    })

        current += timedelta(days=1)

    log.info(f"Generated {len(records)} rideshare trip records.")
    return records


def insert_trips(records: List[Dict]):
    if not records:
        return
    conn = get_db_conn()
    try:
        with conn.cursor() as cur:
            sql = """
                INSERT INTO raw.rideshare_trips
                    (trip_id, booking_ts, pickup_lat, pickup_lon, dropoff_lat, dropoff_lon,
                     pickup_zone, dropoff_zone, city, vehicle_type, trip_status,
                     distance_km, duration_min, fare_eur, surge_multiplier,
                     driver_rating, customer_rating, payment_method,
                     weather_cond, temp_celsius, source_date)
                VALUES
                    (%(trip_id)s, %(booking_ts)s, %(pickup_lat)s, %(pickup_lon)s,
                     %(dropoff_lat)s, %(dropoff_lon)s, %(pickup_zone)s, %(dropoff_zone)s,
                     %(city)s, %(vehicle_type)s, %(trip_status)s, %(distance_km)s,
                     %(duration_min)s, %(fare_eur)s, %(surge_multiplier)s,
                     %(driver_rating)s, %(customer_rating)s, %(payment_method)s,
                     %(weather_cond)s, %(temp_celsius)s, %(source_date)s)
                ON CONFLICT (trip_id) DO NOTHING
            """
            psycopg2.extras.execute_batch(cur, sql, records, page_size=1000)
            conn.commit()
            log.info(f"Inserted {len(records)} trips into raw.rideshare_trips")
    finally:
        conn.close()


def run_ingestion(days_back: int = 60):
    end = datetime.utcnow().date()
    start = end - timedelta(days=days_back)
    log.info(f"Generating rideshare trips from {start} to {end}")
    records = generate_trips(start, end)
    insert_trips(records)
    return len(records)


if __name__ == "__main__":
    count = run_ingestion(days_back=60)
    print(f"Done. Total trip records: {count}")
