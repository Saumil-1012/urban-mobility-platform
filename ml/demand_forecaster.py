"""
demand_forecaster.py
Demand forecasting model for urban rideshare — predicts trip count
for the next 24 hours based on time features and DB delay signals.

Models:
  - XGBoost (primary)
  - Facebook Prophet (time-series baseline)

Usage:
  python ml/demand_forecaster.py --train
  python ml/demand_forecaster.py --predict --city München --hours 24
"""

import argparse
import os
import warnings
import joblib
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from datetime import datetime, timedelta
from typing import Tuple, Dict

warnings.filterwarnings("ignore")

# -----------------------------------------------------------------------
# CONFIG
# -----------------------------------------------------------------------
MODEL_DIR = "ml/models"
PLOT_DIR = "ml/plots"
os.makedirs(MODEL_DIR, exist_ok=True)
os.makedirs(PLOT_DIR, exist_ok=True)

FEATURE_COLS = [
    "trip_hour",
    "day_of_week",
    "is_weekend",
    "avg_delay_min",
    "severe_delays",
    "hour_sin",
    "hour_cos",
    "dow_sin",
    "dow_cos",
    "lag_1h",
    "lag_24h",
    "rolling_3h_mean",
]

TARGET_COL = "trip_count"
CITIES = ["München", "Berlin", "Hamburg", "Frankfurt", "Heilbronn"]


# -----------------------------------------------------------------------
# FEATURE ENGINEERING
# -----------------------------------------------------------------------
def engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    """Add cyclical time features and lag features."""
    df = df.copy().sort_values(["city", "trip_date", "trip_hour"])

    # Cyclical encoding (captures circular nature of time)
    df["hour_sin"] = np.sin(2 * np.pi * df["trip_hour"] / 24)
    df["hour_cos"] = np.cos(2 * np.pi * df["trip_hour"] / 24)
    df["dow_sin"] = np.sin(2 * np.pi * df["day_of_week"] / 7)
    df["dow_cos"] = np.cos(2 * np.pi * df["day_of_week"] / 7)

    # Lag features (per city)
    df["lag_1h"] = df.groupby("city")["trip_count"].shift(1)
    df["lag_24h"] = df.groupby("city")["trip_count"].shift(24)
    df["rolling_3h_mean"] = (
        df.groupby("city")["trip_count"]
        .transform(lambda x: x.shift(1).rolling(3, min_periods=1).mean())
    )

    # Fill NaN lags with global median
    for col in ["lag_1h", "lag_24h", "rolling_3h_mean"]:
        df[col] = df[col].fillna(df["trip_count"].median())

    return df


def load_training_data() -> pd.DataFrame:
    """Load hourly aggregates from CSV (or Postgres in production)."""
    data_path = "data/hourly_aggregates.csv"
    if not os.path.exists(data_path):
        raise FileNotFoundError(
            "Run ingestion/generate_synthetic_data.py first to create data/"
        )

    df = pd.read_csv(data_path, parse_dates=["trip_date"])
    df["trip_date"] = pd.to_datetime(df["trip_date"])
    df = engineer_features(df)
    return df.dropna(subset=FEATURE_COLS + [TARGET_COL])


# -----------------------------------------------------------------------
# XGBOOST MODEL
# -----------------------------------------------------------------------
def train_xgboost(df: pd.DataFrame) -> Dict:
    """Train XGBoost model per city or globally."""
    try:
        import xgboost as xgb
    except ImportError:
        print("  ⚠  XGBoost not installed. Run: pip install xgboost")
        return {}

    from sklearn.model_selection import TimeSeriesSplit
    from sklearn.metrics import mean_absolute_error, mean_squared_error

    print("\n=== Training XGBoost Demand Forecaster ===")
    results = {}

    # Train on all cities combined (generalist model)
    df_train = df[df["trip_date"] < df["trip_date"].max() - timedelta(days=30)]
    df_test = df[df["trip_date"] >= df["trip_date"].max() - timedelta(days=30)]

    X_train = df_train[FEATURE_COLS]
    y_train = df_train[TARGET_COL]
    X_test = df_test[FEATURE_COLS]
    y_test = df_test[TARGET_COL]

    model = xgb.XGBRegressor(
        n_estimators=500,
        max_depth=6,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.8,
        min_child_weight=3,
        reg_alpha=0.1,
        reg_lambda=1.0,
        random_state=42,
        n_jobs=-1,
        eval_metric="mae",
    )

    model.fit(
        X_train, y_train,
        eval_set=[(X_test, y_test)],
        verbose=False,
    )

    preds = model.predict(X_test)
    preds = np.maximum(preds, 0)  # trips can't be negative

    mae = mean_absolute_error(y_test, preds)
    rmse = np.sqrt(mean_squared_error(y_test, preds))
    mape = np.mean(np.abs((y_test - preds) / np.maximum(y_test, 1))) * 100

    print(f"  MAE  : {mae:.2f} trips")
    print(f"  RMSE : {rmse:.2f} trips")
    print(f"  MAPE : {mape:.2f}%")

    # Save model
    model_path = os.path.join(MODEL_DIR, "xgb_demand_model.joblib")
    joblib.dump(model, model_path)
    print(f"  Model saved → {model_path}")

    # Feature importance plot
    feat_imp = pd.Series(model.feature_importances_, index=FEATURE_COLS)
    feat_imp.sort_values().plot(kind="barh", figsize=(8, 5), color="#4F8EF7")
    plt.title("XGBoost Feature Importance — Demand Forecasting")
    plt.xlabel("Importance Score")
    plt.tight_layout()
    plt.savefig(os.path.join(PLOT_DIR, "feature_importance.png"), dpi=150)
    plt.close()
    print(f"  Feature importance plot saved → {PLOT_DIR}/feature_importance.png")

    # Actual vs Predicted plot
    plt.figure(figsize=(14, 5))
    sample = df_test.copy()
    sample["predicted"] = preds
    sample["datetime"] = pd.to_datetime(sample["trip_date"]) + pd.to_timedelta(sample["trip_hour"], unit="h")
    sample_munich = sample[sample["city"] == "München"].head(120)
    plt.plot(sample_munich["datetime"], sample_munich[TARGET_COL], label="Actual", alpha=0.8, linewidth=1.5)
    plt.plot(sample_munich["datetime"], sample_munich["predicted"], label="Predicted", alpha=0.8, linestyle="--", linewidth=1.5)
    plt.title("Demand Forecast — München (Test Period)")
    plt.xlabel("Date")
    plt.ylabel("Trips per Hour")
    plt.legend()
    plt.xticks(rotation=30)
    plt.tight_layout()
    plt.savefig(os.path.join(PLOT_DIR, "actual_vs_predicted.png"), dpi=150)
    plt.close()
    print(f"  Actual vs Predicted plot saved → {PLOT_DIR}/actual_vs_predicted.png")

    results["mae"] = mae
    results["rmse"] = rmse
    results["mape"] = mape
    results["model_path"] = model_path
    return results


# -----------------------------------------------------------------------
# PROPHET MODEL (Baseline)
# -----------------------------------------------------------------------
def train_prophet(df: pd.DataFrame, city: str = "München") -> Dict:
    """Train Prophet time-series model for a single city."""
    try:
        from prophet import Prophet
    except ImportError:
        print("  ⚠  Prophet not installed. Run: pip install prophet")
        return {}

    from sklearn.metrics import mean_absolute_error, mean_squared_error

    print(f"\n=== Training Prophet Model — {city} ===")

    city_df = df[df["city"] == city].copy()
    city_df["ds"] = pd.to_datetime(city_df["trip_date"]) + pd.to_timedelta(city_df["trip_hour"], unit="h")
    city_df["y"] = city_df[TARGET_COL]

    # Add DB delay as external regressor
    city_df["db_delay"] = city_df["avg_delay_min"].fillna(0)

    cutoff = city_df["ds"].max() - timedelta(days=30)
    train = city_df[city_df["ds"] < cutoff][["ds", "y", "db_delay"]]
    test = city_df[city_df["ds"] >= cutoff][["ds", "y", "db_delay"]]

    model = Prophet(
        daily_seasonality=True,
        weekly_seasonality=True,
        yearly_seasonality=True,
        seasonality_mode="multiplicative",
        changepoint_prior_scale=0.1,
    )
    model.add_regressor("db_delay")
    model.fit(train)

    forecast = model.predict(test[["ds", "db_delay"]])
    preds = np.maximum(forecast["yhat"].values, 0)
    actuals = test["y"].values

    mae = mean_absolute_error(actuals, preds)
    rmse = np.sqrt(mean_squared_error(actuals, preds))
    mape = np.mean(np.abs((actuals - preds) / np.maximum(actuals, 1))) * 100

    print(f"  MAE  : {mae:.2f}")
    print(f"  RMSE : {rmse:.2f}")
    print(f"  MAPE : {mape:.2f}%")

    model_path = os.path.join(MODEL_DIR, f"prophet_{city.lower()}.joblib")
    joblib.dump(model, model_path)
    print(f"  Model saved → {model_path}")

    # Prophet components plot
    fig = model.plot_components(forecast)
    fig.savefig(os.path.join(PLOT_DIR, f"prophet_components_{city.lower()}.png"), dpi=120)
    plt.close()

    return {"mae": mae, "rmse": rmse, "mape": mape, "model_path": model_path}


# -----------------------------------------------------------------------
# PREDICTION
# -----------------------------------------------------------------------
def predict_next_hours(city: str = "München", hours: int = 24, delay_min: float = 0.0) -> pd.DataFrame:
    """Generate demand forecast for next N hours."""
    model_path = os.path.join(MODEL_DIR, "xgb_demand_model.joblib")
    if not os.path.exists(model_path):
        raise FileNotFoundError("Train the model first: python ml/demand_forecaster.py --train")

    model = joblib.load(model_path)

    # Build future feature rows
    now = datetime.now().replace(minute=0, second=0, microsecond=0)
    future_rows = []
    for h in range(hours):
        dt = now + timedelta(hours=h)
        row = {
            "trip_hour": dt.hour,
            "day_of_week": dt.weekday(),
            "is_weekend": 1 if dt.weekday() in [5, 6] else 0,
            "avg_delay_min": delay_min,
            "severe_delays": 1 if delay_min >= 30 else 0,
            "hour_sin": np.sin(2 * np.pi * dt.hour / 24),
            "hour_cos": np.cos(2 * np.pi * dt.hour / 24),
            "dow_sin": np.sin(2 * np.pi * dt.weekday() / 7),
            "dow_cos": np.cos(2 * np.pi * dt.weekday() / 7),
            "lag_1h": 10.0,      # placeholder — in prod: use last real value
            "lag_24h": 10.0,
            "rolling_3h_mean": 10.0,
            "datetime": dt,
        }
        future_rows.append(row)

    future_df = pd.DataFrame(future_rows)
    preds = np.maximum(model.predict(future_df[FEATURE_COLS]), 0)
    future_df["predicted_trips"] = preds.round(1)

    return future_df[["datetime", "trip_hour", "day_of_week", "is_weekend",
                       "avg_delay_min", "predicted_trips"]]


# -----------------------------------------------------------------------
# MAIN
# -----------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Urban Mobility Demand Forecaster")
    parser.add_argument("--train", action="store_true", help="Train both models")
    parser.add_argument("--predict", action="store_true", help="Generate forecast")
    parser.add_argument("--city", default="München", help="City for prediction")
    parser.add_argument("--hours", type=int, default=24, help="Hours to forecast")
    parser.add_argument("--delay", type=float, default=0.0, help="DB delay minutes to assume")
    args = parser.parse_args()

    if args.train:
        print("Loading training data...")
        df = load_training_data()
        print(f"  Dataset: {len(df):,} hourly records across {df['city'].nunique()} cities")

        xgb_results = train_xgboost(df)
        prophet_results = train_prophet(df, city="München")

        print("\n=== Training Complete ===")
        if xgb_results:
            print(f"XGBoost — MAPE: {xgb_results['mape']:.1f}%")
        if prophet_results:
            print(f"Prophet  — MAPE: {prophet_results['mape']:.1f}%")

    elif args.predict:
        print(f"Generating {args.hours}h forecast for {args.city} (DB delay: {args.delay} min)...")
        forecast = predict_next_hours(args.city, args.hours, args.delay)
        print(forecast.to_string(index=False))

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
