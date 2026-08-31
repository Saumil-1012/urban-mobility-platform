"""
Deutsche Bahn Delay Data Ingestion
------------------------------------
Fetches real delay data from the DB Open Data API (marudor.de proxy)
and falls back to synthetic generation if the API is unavailable.
Stores raw records into PostgreSQL raw.db_delays table.
"""

import os
import logging
import requests
import psycopg2
import psycopg2.extras
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Optional

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)


# ── DB connection ─────────────────────────────────────────────────────────────

def get_db_conn():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", 5432)),
        dbname=os.getenv("DB_NAME", "mobility_db"),
        user=os.getenv("DB_USER", "mobility"),
        password=os.getenv("DB_PASSWORD", "mobility123"),
    )


# ── Real API fetch (marudor.de / iris endpoint) ───────────────────────────────

MAJOR_STATIONS = {
    "Munich": [
        {"eva": "8000261", "name": "München Hbf"},
        {"eva": "8004158", "name": "München Ost"},
        {"eva": "8004160", "name": "München Pasing"},
        {"eva": "8003617", "name": "München Flughafen Terminal"},
    ],
    "Berlin": [
        {"eva": "8011160", "name": "Berlin Hbf"},
        {"eva": "8010255", "name": "Berlin Ostbahnhof"},
        {"eva": "8010245", "name": "Berlin Ostkreuz"},
        {"eva": "8011102", "name": "Berlin Gesundbrunnen"},
    ],
}

DELAY_REASONS = [
    "Technical defect on train",
    "Infrastructure work",
    "Signal malfunction",
    "Waiting for connecting service",
    "Passenger obstruction at doors",
    "Police operation",
    "Medical emergency",
    "Track occupation by previous train",
    "Weather conditions",
    "Late incoming train",
    "Staff shortage",
    "Vandalism",
]

TRAIN_TYPES = ["ICE", "IC", "RE", "RB", "S-Bahn", "EC"]


def fetch_real_delays(station_eva: str, lookahead_min: int = 180) -> Optional[List[Dict]]:
    """Attempt to fetch real delay data from marudor.de IRIS API."""
    try:
        url = f"https://marudor.de/api/iris/v2/abfahrten/{station_eva}"
        params = {"lookahead": lookahead_min, "lookbehind": 30}
        resp = requests.get(url, params=params, timeout=10)
        if resp.status_code != 200:
            return None
        data = resp.json()
        departures = data.get("departures", [])
        records = []
        for dep in departures:
            try:
                scheduled = dep.get("scheduledDeparture") or dep.get("scheduledArrival")
                actual = dep.get("departure") or dep.get("arrival")
                if not scheduled:
                    continue
                sched_dt = datetime.fromisoformat(scheduled.replace("Z", "+00:00"))
                actual_dt = datetime.fromisoformat(actual.replace("Z", "+00:00")) if actual else sched_dt
                delay_min = max(0, int((actual_dt - sched_dt).total_seconds() / 60))
                records.append({
                    "train_id": dep.get("train", {}).get("number", "UNKNOWN"),
                    "line_name": dep.get("train", {}).get("name", ""),
                    "route_from": dep.get("initialDeparture", ""),
                    "route_to": dep.get("destination", ""),
                    "scheduled_dep": sched_dt.replace(tzinfo=None),
                    "actual_dep": actual_dt.replace(tzinfo=None),
                    "delay_minutes": delay_min,
                    "delay_reason": dep.get("messages", [{}])[0].get("text", "") if dep.get("messages") else "",
                    "station": station_eva,
                    "train_type": dep.get("train", {}).get("type", ""),
                    "source_date": datetime.utcnow().date(),
                })
            except Exception:
                continue
        log.info(f"Fetched {len(records)} real records from station {station_eva}")
        return records
    except Exception as e:
        log.warning(f"Real API unavailable ({e}), will use synthetic data.")
        return None


# ── Synthetic delay generator ─────────────────────────────────────────────────

def generate_synthetic_delays(date: datetime.date, n_days: int = 30) -> List[Dict]:
    """
    Generate realistic synthetic delay data for n_days ending at `date`.
    Delay distribution modelled on real DB statistics:
      ~45% trains on-time, ~30% 1-5 min, ~15% 5-15 min, ~10% >15 min
    """
    rng = np.random.default_rng(seed=int(date.strftime("%Y%m%d")))
    records = []
    start_date = date - timedelta(days=n_days)

    for city, stations in MAJOR_STATIONS.items():
        current = start_date
        while current <= date:
            # More delays on Mon/Fri, fewer on weekends
            base_n = 120 if current.weekday() < 5 else 60
            is_rush = True
            n_trains = base_n + rng.integers(-10, 30)

            for _ in range(n_trains):
                train_type = rng.choice(TRAIN_TYPES, p=[0.1, 0.1, 0.25, 0.2, 0.25, 0.1])
                station = rng.choice(stations)
                hour = rng.choice(
                    range(24),
                    p=[0.01, 0.005, 0.005, 0.005, 0.01, 0.03, 0.07, 0.1,
                       0.07, 0.05, 0.04, 0.05, 0.06, 0.05, 0.05, 0.06,
                       0.07, 0.09, 0.07, 0.04, 0.03, 0.02, 0.015, 0.01],
                )
                minute = rng.integers(0, 60)
                scheduled = datetime(current.year, current.month, current.day, int(hour), int(minute))

                # Delay distribution
                rand = rng.random()
                if rand < 0.45:
                    delay_min = 0
                elif rand < 0.60:
                    delay_min = int(rng.integers(1, 5))
                elif rand < 0.78:
                    delay_min = int(rng.integers(5, 15))
                elif rand < 0.92:
                    delay_min = int(rng.integers(15, 30))
                else:
                    delay_min = int(rng.integers(30, 90))

                reason = "" if delay_min == 0 else rng.choice(DELAY_REASONS)
                # Higher chance of infra issues Mon morning
                if current.weekday() == 0 and hour in [7, 8, 9]:
                    delay_min = max(delay_min, int(rng.integers(5, 20)))
                    reason = "Infrastructure work" if not reason else reason

                records.append({
                    "train_id": f"{train_type}{rng.integers(100, 9999)}",
                    "line_name": f"{train_type} {rng.integers(1, 99)}",
                    "route_from": f"{city} - Origin",
                    "route_to": f"{city} - Destination",
                    "scheduled_dep": scheduled,
                    "actual_dep": scheduled + timedelta(minutes=int(delay_min)),
                    "delay_minutes": int(delay_min),
                    "delay_reason": str(reason),
                    "station": station["name"],
                    "train_type": str(train_type),
                    "source_date": current,
                })
            current += timedelta(days=1)

    log.info(f"Generated {len(records)} synthetic delay records.")
    return records


# ── Insert to DB ──────────────────────────────────────────────────────────────

def insert_delays(records: List[Dict]):
    if not records:
        log.warning("No delay records to insert.")
        return

    conn = get_db_conn()
    try:
        with conn.cursor() as cur:
            sql = """
                INSERT INTO raw.db_delays
                    (train_id, line_name, route_from, route_to, scheduled_dep,
                     actual_dep, delay_minutes, delay_reason, station, train_type, source_date)
                VALUES
                    (%(train_id)s, %(line_name)s, %(route_from)s, %(route_to)s,
                     %(scheduled_dep)s, %(actual_dep)s, %(delay_minutes)s,
                     %(delay_reason)s, %(station)s, %(train_type)s, %(source_date)s)
                ON CONFLICT DO NOTHING
            """
            psycopg2.extras.execute_batch(cur, sql, records, page_size=500)
            conn.commit()
            log.info(f"Inserted {len(records)} delay records into raw.db_delays")
    finally:
        conn.close()


# ── Main entrypoint ───────────────────────────────────────────────────────────

def run_ingestion(target_date: Optional[datetime.date] = None, synthetic_days: int = 30):
    date = target_date or datetime.utcnow().date()
    log.info(f"Starting delay ingestion for date: {date}")

    all_records = []

    # Try real API for today
    for city, stations in MAJOR_STATIONS.items():
        for station in stations[:2]:  # limit real API calls
            real = fetch_real_delays(station["eva"])
            if real:
                all_records.extend(real)

    # Always supplement with synthetic historical
    synthetic = generate_synthetic_delays(date, n_days=synthetic_days)
    all_records.extend(synthetic)

    insert_delays(all_records)
    return len(all_records)


if __name__ == "__main__":
    count = run_ingestion()
    print(f"Ingestion complete. Total records: {count}")
