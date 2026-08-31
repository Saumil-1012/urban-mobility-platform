"""
generate_synthetic_data.py
Generates realistic synthetic rideshare demand data correlated with
Deutsche Bahn train delays for German cities.
"""

import pandas as pd
import numpy as np
import random
from datetime import datetime, timedelta
import os

# Seed for reproducibility
np.random.seed(42)
random.seed(42)

# -------------------------------------------------------------------
# CONFIG
# -------------------------------------------------------------------
CITIES = ["München", "Berlin", "Hamburg", "Frankfurt", "Heilbronn"]
VEHICLE_TYPES = ["Economy", "Comfort", "Premium", "XL"]
PAYMENT_METHODS = ["Credit Card", "PayPal", "Apple Pay", "Cash"]
CANCELLATION_REASONS_DRIVER = [
    "Personal Emergency", "Vehicle Issue", "Route Too Long",
    "Traffic Congestion", "System Error"
]
CANCELLATION_REASONS_CUSTOMER = [
    "Wait Too Long", "Found Alternative", "Changed Plans", "App Error"
]
INCOMPLETE_REASONS = [
    "Passenger No-Show", "Route Blocked", "Payment Failed", "App Crash"
]
STATUS_WEIGHTS = [0.63, 0.18, 0.12, 0.07]  # success, driver_cancel, incomplete, customer_cancel
STATUSES = ["Completed", "Driver Cancelled", "Incomplete", "Customer Cancelled"]

# DB Routes (simplified real German intercity routes)
DB_ROUTES = [
    {"route": "München-Frankfurt", "distance_km": 390},
    {"route": "Berlin-Hamburg", "distance_km": 289},
    {"route": "Frankfurt-Köln", "distance_km": 190},
    {"route": "München-Berlin", "distance_km": 585},
    {"route": "Hamburg-Hannover", "distance_km": 151},
    {"route": "Stuttgart-München", "distance_km": 220},
    {"route": "Heilbronn-Stuttgart", "distance_km": 55},
    {"route": "Nürnberg-München", "distance_km": 170},
]


def time_of_day_multiplier(hour: int) -> float:
    """Demand multiplier based on hour of day (rush hour peaks)."""
    if 7 <= hour <= 9:
        return 2.5
    elif 17 <= hour <= 19:
        return 2.8
    elif 12 <= hour <= 13:
        return 1.4
    elif 22 <= hour <= 23:
        return 1.6
    elif 0 <= hour <= 5:
        return 0.3
    else:
        return 1.0


def day_of_week_multiplier(dow: int) -> float:
    """Demand multiplier based on day of week."""
    multipliers = {0: 1.0, 1: 1.05, 2: 1.1, 3: 1.1, 4: 1.3, 5: 1.5, 6: 0.8}
    return multipliers[dow]


def generate_rideshare_trips(n: int = 100_000) -> pd.DataFrame:
    """Generate n synthetic rideshare trip records."""
    print(f"Generating {n:,} rideshare trip records...")

    start_date = datetime(2024, 1, 1)
    end_date = datetime(2024, 12, 31)
    date_range_days = (end_date - start_date).days

    records = []
    for i in range(n):
        # Random datetime
        day_offset = random.randint(0, date_range_days)
        trip_date = start_date + timedelta(days=day_offset)
        hour = int(np.random.choice(range(24), p=_hour_distribution()))
        minute = random.randint(0, 59)
        trip_dt = trip_date.replace(hour=hour, minute=minute)

        # City and vehicle
        city = random.choice(CITIES)
        vehicle_type = np.random.choice(
            VEHICLE_TYPES, p=[0.45, 0.30, 0.15, 0.10]
        )

        # Distance and price
        base_distance = {"Economy": 8, "Comfort": 12, "Premium": 15, "XL": 10}[vehicle_type]
        distance_km = round(max(1.0, np.random.normal(base_distance, 4)), 2)
        base_price = {"Economy": 1.2, "Comfort": 1.8, "Premium": 2.5, "XL": 2.0}[vehicle_type]
        price = round(distance_km * base_price + random.uniform(2, 5), 2)

        # Status with weighted random
        status = np.random.choice(STATUSES, p=STATUS_WEIGHTS)

        # Cancellation / incomplete reason
        driver_cancel_reason = None
        customer_cancel_reason = None
        incomplete_reason = None
        if status == "Driver Cancelled":
            driver_cancel_reason = random.choice(CANCELLATION_REASONS_DRIVER)
        elif status == "Customer Cancelled":
            customer_cancel_reason = random.choice(CANCELLATION_REASONS_CUSTOMER)
        elif status == "Incomplete":
            incomplete_reason = random.choice(INCOMPLETE_REASONS)

        # Ratings (only for completed)
        customer_rating = round(random.uniform(3.5, 5.0), 1) if status == "Completed" else None
        driver_rating = round(random.uniform(3.5, 5.0), 1) if status == "Completed" else None

        # DB delay correlation: high delay hours → higher demand
        db_delay_min = max(0, int(np.random.exponential(5) * time_of_day_multiplier(hour)))

        records.append({
            "trip_id": f"TRIP-{i+1:07d}",
            "trip_datetime": trip_dt,
            "trip_date": trip_dt.date(),
            "trip_hour": hour,
            "day_of_week": trip_dt.weekday(),
            "day_name": trip_dt.strftime("%A"),
            "city": city,
            "vehicle_type": vehicle_type,
            "distance_km": distance_km,
            "fare_eur": price,
            "status": status,
            "payment_method": random.choice(PAYMENT_METHODS),
            "driver_cancel_reason": driver_cancel_reason,
            "customer_cancel_reason": customer_cancel_reason,
            "incomplete_reason": incomplete_reason,
            "customer_rating": customer_rating,
            "driver_rating": driver_rating,
            "nearby_db_delay_min": db_delay_min,
            "surge_multiplier": round(
                time_of_day_multiplier(hour) * day_of_week_multiplier(trip_dt.weekday()) * random.uniform(0.9, 1.1), 2
            ),
        })

    df = pd.DataFrame(records)
    print(f"  ✓ Generated {len(df):,} trip records")
    return df


def generate_db_delays(n: int = 50_000) -> pd.DataFrame:
    """Generate synthetic Deutsche Bahn delay records."""
    print(f"Generating {n:,} DB delay records...")

    start_date = datetime(2024, 1, 1)
    date_range_days = 365

    records = []
    for i in range(n):
        day_offset = random.randint(0, date_range_days)
        event_date = start_date + timedelta(days=day_offset)
        hour = int(np.random.choice(range(24), p=_hour_distribution()))
        route = random.choice(DB_ROUTES)

        delay_min = max(0, int(np.random.exponential(12)))
        delay_category = (
            "On Time" if delay_min < 5
            else "Minor" if delay_min < 15
            else "Moderate" if delay_min < 30
            else "Severe"
        )

        delay_cause = np.random.choice(
            ["Infrastructure", "Operations", "External", "Rolling Stock", "Weather"],
            p=[0.30, 0.25, 0.20, 0.15, 0.10]
        )

        records.append({
            "delay_id": f"DELAY-{i+1:07d}",
            "event_datetime": event_date.replace(hour=hour, minute=random.randint(0, 59)),
            "event_date": event_date.date(),
            "event_hour": hour,
            "day_of_week": event_date.weekday(),
            "route": route["route"],
            "route_distance_km": route["distance_km"],
            "delay_minutes": delay_min,
            "delay_category": delay_category,
            "delay_cause": delay_cause,
            "train_type": np.random.choice(["ICE", "IC", "RE", "S-Bahn"], p=[0.2, 0.2, 0.35, 0.25]),
            "passengers_affected": random.randint(50, 800) if delay_min > 5 else 0,
        })

    df = pd.DataFrame(records)
    print(f"  ✓ Generated {len(df):,} delay records")
    return df


def _hour_distribution() -> np.ndarray:
    """Weighted hour distribution (more trips during day)."""
    weights = np.array([
        0.5, 0.3, 0.2, 0.2, 0.3, 0.8,   # 0-5
        1.5, 3.5, 3.0, 2.0, 1.5, 1.5,   # 6-11
        2.0, 1.8, 1.5, 1.5, 2.0, 3.5,   # 12-17
        3.0, 2.5, 2.0, 2.0, 1.5, 1.0,   # 18-23
    ])
    return weights / weights.sum()


def generate_hourly_aggregates(trips_df: pd.DataFrame, delays_df: pd.DataFrame) -> pd.DataFrame:
    """Create pre-aggregated hourly demand + delay table for ML."""
    print("Generating hourly aggregates for ML training...")

    trips_agg = (
        trips_df[trips_df["status"] == "Completed"]
        .groupby(["trip_date", "trip_hour", "city"])
        .agg(
            trip_count=("trip_id", "count"),
            avg_fare=("fare_eur", "mean"),
            total_revenue=("fare_eur", "sum"),
            avg_distance=("distance_km", "mean"),
        )
        .reset_index()
    )

    delays_agg = (
        delays_df
        .groupby(["event_date", "event_hour"])
        .agg(
            avg_delay_min=("delay_minutes", "mean"),
            max_delay_min=("delay_minutes", "max"),
            total_delays=("delay_id", "count"),
            severe_delays=("delay_minutes", lambda x: (x >= 30).sum()),
        )
        .reset_index()
        .rename(columns={"event_date": "trip_date", "event_hour": "trip_hour"})
    )

    merged = trips_agg.merge(delays_agg, on=["trip_date", "trip_hour"], how="left")
    merged["avg_delay_min"] = merged["avg_delay_min"].fillna(0)
    merged["max_delay_min"] = merged["max_delay_min"].fillna(0)
    merged["total_delays"] = merged["total_delays"].fillna(0)
    merged["severe_delays"] = merged["severe_delays"].fillna(0)
    merged["day_of_week"] = pd.to_datetime(merged["trip_date"]).dt.dayofweek
    merged["is_weekend"] = merged["day_of_week"].isin([5, 6]).astype(int)

    print(f"  ✓ Generated {len(merged):,} hourly aggregate rows")
    return merged


if __name__ == "__main__":
    os.makedirs("data", exist_ok=True)

    trips = generate_rideshare_trips(100_000)
    delays = generate_db_delays(50_000)
    hourly = generate_hourly_aggregates(trips, delays)

    trips.to_csv("data/rideshare_trips.csv", index=False)
    delays.to_csv("data/db_delays.csv", index=False)
    hourly.to_csv("data/hourly_aggregates.csv", index=False)

    print("\n✅ All datasets saved to data/")
    print(f"   rideshare_trips.csv   → {len(trips):,} rows")
    print(f"   db_delays.csv         → {len(delays):,} rows")
    print(f"   hourly_aggregates.csv → {len(hourly):,} rows")
