"""
Unit tests for ML demand forecasting model.
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
import numpy as np
import pandas as pd
from ml.demand_forecaster import engineer_features, FEATURE_COLS, TARGET_COL


@pytest.fixture(scope="module")
def sample_df():
    """Minimal dataframe for feature engineering tests."""
    rows = []
    from datetime import date, timedelta
    for d in range(30):
        for h in range(24):
            for city in ["München", "Berlin"]:
                rows.append({
                    "trip_date": date(2024, 1, 1) + timedelta(days=d),
                    "trip_hour": h,
                    "day_of_week": (d) % 7,
                    "is_weekend": 1 if (d % 7) in [5, 6] else 0,
                    "city": city,
                    "trip_count": max(1, int(10 + 5 * np.sin(h / 3) + np.random.normal(0, 1))),
                    "avg_delay_min": abs(np.random.normal(5, 3)),
                    "severe_delays": int(np.random.random() < 0.1),
                    "total_revenue": 100.0,
                    "avg_fare": 10.0,
                    "avg_distance": 8.0,
                })
    return pd.DataFrame(rows)


class TestFeatureEngineering:
    def test_cyclical_features_created(self, sample_df):
        result = engineer_features(sample_df)
        assert "hour_sin" in result.columns
        assert "hour_cos" in result.columns
        assert "dow_sin" in result.columns
        assert "dow_cos" in result.columns

    def test_cyclical_range(self, sample_df):
        result = engineer_features(sample_df)
        assert result["hour_sin"].between(-1, 1).all()
        assert result["hour_cos"].between(-1, 1).all()

    def test_lag_features_created(self, sample_df):
        result = engineer_features(sample_df)
        assert "lag_1h" in result.columns
        assert "lag_24h" in result.columns
        assert "rolling_3h_mean" in result.columns

    def test_all_feature_cols_present(self, sample_df):
        result = engineer_features(sample_df).dropna(subset=FEATURE_COLS)
        for col in FEATURE_COLS:
            assert col in result.columns, f"Missing feature: {col}"

    def test_no_negative_lags(self, sample_df):
        result = engineer_features(sample_df)
        assert (result["lag_1h"].fillna(0) >= 0).all()
        assert (result["rolling_3h_mean"].fillna(0) >= 0).all()
