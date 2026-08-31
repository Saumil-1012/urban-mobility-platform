"""
Unit tests for data generation pipeline.
Run: pytest tests/ -v
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
import pandas as pd
import numpy as np
from ingestion.generate_synthetic_data import (
    generate_rideshare_trips,
    generate_db_delays,
    generate_hourly_aggregates,
)


# ─────────────────────────────────────────────
# Fixtures
# ─────────────────────────────────────────────
@pytest.fixture(scope="module")
def trips():
    return generate_rideshare_trips(n=1000)


@pytest.fixture(scope="module")
def delays():
    return generate_db_delays(n=500)


@pytest.fixture(scope="module")
def hourly(trips, delays):
    return generate_hourly_aggregates(trips, delays)


# ─────────────────────────────────────────────
# Rideshare Trip Tests
# ─────────────────────────────────────────────
class TestRideshareTrips:
    def test_row_count(self, trips):
        assert len(trips) == 1000

    def test_required_columns(self, trips):
        required = [
            "trip_id", "trip_datetime", "trip_date", "trip_hour",
            "city", "vehicle_type", "distance_km", "fare_eur",
            "status", "payment_method"
        ]
        for col in required:
            assert col in trips.columns, f"Missing column: {col}"

    def test_unique_trip_ids(self, trips):
        assert trips["trip_id"].nunique() == len(trips), "Trip IDs must be unique"

    def test_positive_fares(self, trips):
        assert (trips["fare_eur"] > 0).all(), "All fares must be positive"

    def test_positive_distances(self, trips):
        assert (trips["distance_km"] > 0).all(), "All distances must be positive"

    def test_valid_statuses(self, trips):
        valid = {"Completed", "Driver Cancelled", "Customer Cancelled", "Incomplete"}
        assert set(trips["status"].unique()).issubset(valid)

    def test_valid_vehicle_types(self, trips):
        valid = {"Economy", "Comfort", "Premium", "XL"}
        assert set(trips["vehicle_type"].unique()).issubset(valid)

    def test_valid_hours(self, trips):
        assert trips["trip_hour"].between(0, 23).all(), "Hours must be 0-23"

    def test_completion_rate_reasonable(self, trips):
        comp_rate = (trips["status"] == "Completed").mean()
        assert 0.50 <= comp_rate <= 0.75, f"Unexpected completion rate: {comp_rate:.2f}"

    def test_ratings_only_for_completed(self, trips):
        non_completed = trips[trips["status"] != "Completed"]
        assert non_completed["customer_rating"].isna().all()
        assert non_completed["driver_rating"].isna().all()

    def test_valid_cities(self, trips):
        valid = {"München", "Berlin", "Hamburg", "Frankfurt", "Heilbronn"}
        assert set(trips["city"].unique()).issubset(valid)


# ─────────────────────────────────────────────
# DB Delay Tests
# ─────────────────────────────────────────────
class TestDBDelays:
    def test_row_count(self, delays):
        assert len(delays) == 500

    def test_required_columns(self, delays):
        required = ["delay_id", "event_datetime", "route", "delay_minutes", "delay_cause"]
        for col in required:
            assert col in delays.columns, f"Missing: {col}"

    def test_non_negative_delays(self, delays):
        assert (delays["delay_minutes"] >= 0).all(), "Delays cannot be negative"

    def test_valid_delay_categories(self, delays):
        valid = {"On Time", "Minor", "Moderate", "Severe"}
        assert set(delays["delay_category"].unique()).issubset(valid)

    def test_unique_delay_ids(self, delays):
        assert delays["delay_id"].nunique() == len(delays)


# ─────────────────────────────────────────────
# Hourly Aggregates Tests
# ─────────────────────────────────────────────
class TestHourlyAggregates:
    def test_has_rows(self, hourly):
        assert len(hourly) > 0

    def test_required_columns(self, hourly):
        required = ["trip_date", "trip_hour", "city", "trip_count", "total_revenue"]
        for col in required:
            assert col in hourly.columns, f"Missing: {col}"

    def test_non_negative_trip_count(self, hourly):
        assert (hourly["trip_count"] >= 0).all()

    def test_non_negative_revenue(self, hourly):
        assert (hourly["total_revenue"] >= 0).all()

    def test_valid_hours(self, hourly):
        assert hourly["trip_hour"].between(0, 23).all()
