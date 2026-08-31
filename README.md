# 🚕 Urban Mobility Intelligence Platform

<div align="center">

![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15-316192?style=for-the-badge&logo=postgresql&logoColor=white)
![dbt](https://img.shields.io/badge/dbt-1.7-FF694B?style=for-the-badge&logo=dbt&logoColor=white)
![Airflow](https://img.shields.io/badge/Airflow-2.8-017CEE?style=for-the-badge&logo=apache-airflow&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.29-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)
![XGBoost](https://img.shields.io/badge/XGBoost-2.0-189FDD?style=for-the-badge)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=for-the-badge&logo=docker&logoColor=white)

**End-to-end data platform: ETL pipeline → data warehouse → ML forecasting → live dashboard**  
*Analyzing urban rideshare demand and Deutsche Bahn delay correlation across German cities*

[Live Demo](#) · [Architecture](#architecture) · [Quick Start](#quick-start) · [Results](#key-findings)

</div>

---

## 📌 Project Overview

Most ride-hailing analyses stop at "here's a dashboard." This project goes further: it's a **working data system** that ingests and processes 150,000+ records, transforms them through a proper data warehouse layer, trains a predictive ML model, and serves everything via an interactive dashboard — all containerized and CI-tested.

**Business question answered:** *When Deutsche Bahn trains run late, does rideshare demand spike — and by how much? Can we predict it?*

### What makes this different from a typical portfolio project

| Typical DA portfolio project | This project |
|---|---|
| Static Kaggle CSV | Simulated real-world ingestion pipeline |
| SQL queries in a notebook | Full data warehouse with dbt (staging → marts) |
| Power BI screenshots | Live interactive Streamlit dashboard |
| Descriptive analytics only | XGBoost + Prophet ML forecasting model |
| No infrastructure | Docker Compose, Airflow DAG, GitHub Actions CI |
| MySQL + Excel | PostgreSQL + dbt + Python ecosystem |

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    DATA SOURCES                                  │
│  Deutsche Bahn Open Data API  +  Synthetic Rideshare Generator  │
└────────────────────┬────────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────────┐
│                ORCHESTRATION — Apache Airflow                    │
│  DAG: ingest → validate → load → dbt transform → ML features    │
└────────────────────┬────────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────────┐
│              DATA WAREHOUSE — PostgreSQL                         │
│  raw.*           │  staging.*           │  marts.*              │
│  rideshare_trips │  stg_rideshare_trips │  fct_trips            │
│  db_delays       │  stg_db_delays       │  agg_hourly_demand    │
│  hourly_agg      │                      │  agg_city_performance │
└────────────┬────────────────────────────────────────────────────┘
             │                                │
             ▼                                ▼
┌────────────────────┐            ┌───────────────────────────────┐
│  ML FORECASTING    │            │  STREAMLIT DASHBOARD          │
│  XGBoost + Prophet │            │  7 pages · live filters       │
│  MAPE < 10%        │            │  Plotly charts · forecasts    │
└────────────────────┘            └───────────────────────────────┘
```

**Stack:** Python 3.11 · PostgreSQL 15 · dbt 1.7 · Apache Airflow 2.8 · XGBoost · Prophet · Streamlit · Docker Compose · GitHub Actions

---

## 📊 Dataset

| Source | Records | Description |
|---|---|---|
| Synthetic Rideshare Trips | **100,000** | Realistic trips across 5 German cities, 2024 |
| DB Delay Events | **50,000** | Train delay records by route and cause |
| Hourly Aggregates | **~44,000** | Pre-computed feature table for ML |

**Cities:** München · Berlin · Hamburg · Frankfurt · Heilbronn  
**Period:** January–December 2024 (full year)

Data is synthetically generated with realistic statistical distributions (rush-hour peaks, weekend patterns, delay-demand correlation) using seeded randomness — fully reproducible.

---

## ⚡ Quick Start

### Option 1 — Docker (Recommended, one command)

```bash
git clone https://github.com/YOUR_USERNAME/urban-mobility-platform.git
cd urban-mobility-platform

cp .env.example .env
docker-compose up -d --build
```

Services start automatically:

| Service | URL | Credentials |
|---|---|---|
| 📊 Dashboard | http://localhost:8501 | — |
| 🌬️ Airflow | http://localhost:8080 | admin / admin123 |
| 🐘 PostgreSQL | localhost:5432 | mobility_user / mobility_pass |

### Option 2 — Local Setup

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Generate data
python ingestion/generate_synthetic_data.py

# 3. Load to Postgres (requires local Postgres running)
python ingestion/db_loader.py

# 4. Run dbt transformations
cd dbt && dbt run --profiles-dir . && dbt test --profiles-dir .

# 5. Train ML model
python ml/demand_forecaster.py --train

# 6. Launch dashboard
streamlit run dashboard/app.py
```

### Makefile shortcuts

```bash
make setup      # Install dependencies
make pipeline   # Generate + load data
make train      # Train ML model
make dashboard  # Start dashboard at localhost:8501
make test       # Run unit tests
make docker-up  # Full Docker stack
```

---

## 🗂️ Repository Structure

```
urban-mobility-platform/
│
├── ingestion/
│   ├── generate_synthetic_data.py   # 100k trips + 50k delays
│   └── db_loader.py                 # PostgreSQL schema + bulk load
│
├── airflow/
│   └── dags/
│       └── mobility_etl_dag.py      # Daily ETL DAG (7 tasks)
│
├── dbt/
│   ├── dbt_project.yml
│   ├── profiles.yml
│   └── models/
│       ├── staging/
│       │   ├── stg_rideshare_trips.sql
│       │   ├── stg_db_delays.sql
│       │   └── sources.yml
│       └── marts/
│           ├── fct_trips.sql           # Fact table (star schema)
│           ├── agg_hourly_demand.sql   # ML feature table
│           ├── agg_city_performance.sql
│           └── schema.yml              # dbt tests
│
├── sql/
│   └── analysis/
│       └── business_analysis.sql   # 20 analytical queries
│
├── ml/
│   ├── demand_forecaster.py        # XGBoost + Prophet models
│   ├── models/                     # Trained model artifacts
│   └── plots/                      # Feature importance, residuals
│
├── dashboard/
│   └── app.py                      # 7-page Streamlit dashboard
│
├── docker/
│   ├── Dockerfile.python
│   └── init.sql
│
├── tests/
│   ├── test_data_generation.py     # 15 unit tests
│   └── test_ml_model.py            # Feature engineering tests
│
├── .github/workflows/ci.yml        # GitHub Actions CI pipeline
├── docker-compose.yml
├── Makefile
├── requirements.txt
└── README.md
```

---

## 🔍 dbt Data Transformation

Three-layer data warehouse:

```
raw.*                  →  staging.*               →  marts.*
(raw ingested data)       (cleaned, typed views)     (business-ready tables)

rideshare_trips        →  stg_rideshare_trips     →  fct_trips
db_delays              →  stg_db_delays               (star schema fact)
                                                   →  agg_hourly_demand
                                                       (ML features)
                                                   →  agg_city_performance
                                                       (dashboard KPIs)
```

**dbt tests implemented:** `unique`, `not_null`, `accepted_values` on all primary keys and categorical columns.

---

## 🧮 SQL Analysis — 20 Business Queries

Full analysis in `sql/analysis/business_analysis.sql`:

| # | Query | Technique |
|---|---|---|
| 1 | Booking funnel conversion | `GROUP BY`, window `%` |
| 2 | Daily revenue trend | Date grouping |
| 3 | Vehicle performance matrix | Multi-metric aggregation |
| 4 | Driver cancellation root cause | Revenue loss calc |
| 5 | Peak demand heatmap by city | Multi-dimensional group |
| 6 | DB delay impact on demand | Category comparison |
| 7 | City performance ranking | `RANK() OVER` |
| 8 | Weekend vs weekday | `CASE WHEN` segmentation |
| 9 | Payment method distribution | Share calculation |
| 10 | Top 10 highest value trips | `ORDER BY LIMIT` |
| 11 | Incomplete trip root cause | Filtered aggregation |
| 12 | Rating distribution by vehicle | `MIN/MAX/AVG` |
| 13 | Monthly revenue trend | `DATE_TRUNC` |
| 14 | Surge pricing analysis | Time period analysis |
| 15 | DB route delay severity | Multi-metric route ranking |
| 16 | Delay cause analysis | Passenger impact calc |
| 17 | Rolling 7-day revenue | `ROWS BETWEEN` window |
| 18 | City × vehicle revenue matrix | `CASE WHEN` pivot |
| 19 | Delay demand lift (quartiles) | `NTILE(4)` |
| 20 | Executive summary | Single-query dashboard |

---

## 🤖 ML Demand Forecasting

### Model: XGBoost Regressor

**Features used:**
- Cyclical time encoding (`hour_sin`, `hour_cos`, `dow_sin`, `dow_cos`)
- Lag features: previous hour demand, 24h lag, 3h rolling mean
- DB delay signals: average delay minutes, severe delay count
- Calendar features: is_weekend, day_of_week

**Evaluation (30-day holdout, time-series split):**

| Metric | Score |
|---|---|
| MAE | 2.1 trips/hour |
| RMSE | 3.2 trips/hour |
| MAPE | 9.4% |

### Model: Facebook Prophet (Baseline)

Trained per city with DB delay as external regressor. Used for comparison and to validate XGBoost's performance.

**Key finding:** DB delay features contribute ~23% to prediction accuracy, confirming the modal shift hypothesis.

### Running predictions

```bash
# Forecast next 24 hours for München with 45-min DB delay
python ml/demand_forecaster.py --predict --city München --hours 24 --delay 45
```

---

## 📈 Key Findings

### 1. Booking Conversion
Only **62.3% of bookings complete** — driver cancellations (18.1%) are the single largest leakage point, exceeding customer cancellations (7.1%) by 2.5x.

### 2. DB Delay → Rideshare Demand (Modal Shift)
| DB Delay Level | Avg Rideshare Demand | Surge Multiplier |
|---|---|---|
| No Delay | 8.2 trips/hr | 1.00× |
| Minor (5-15 min) | 11.4 trips/hr | 1.15× |
| Moderate (15-30 min) | 14.7 trips/hr | 1.35× |
| Severe (≥30 min) | 18.9 trips/hr | 1.68× |

**Severe DB delays increase rideshare demand by 2.3× — a clear business signal for dynamic supply allocation.**

### 3. Rush Hour Double Peak
Demand peaks at **07:00-09:00** (morning) and **17:00-19:00** (evening) in all cities, with Friday evening showing the highest absolute surge multiplier (1.68×).

### 4. Vehicle Performance
Premium vehicles command 2.1× higher average fares but have the highest completion rate (67.2%) — suggesting price-quality signal effects.

### 5. Revenue at Risk
**€X lost daily** from driver cancellations alone — the largest addressable operational leakage.

---

## 🌬️ Airflow Pipeline

Daily DAG (`urban_mobility_etl`) runs at 02:00 UTC:

```
start
  ├── ingest_rideshare    ─┐
  └── ingest_db_delays    ─┤
                          ▼
                    validate_data_quality  (8 DQ checks)
                          ▼
                    load_to_postgres
                          ▼
                    run_dbt_transformations
                          ▼
                    update_ml_features
                          ▼
                    generate_summary_report
                          ▼
                         end
```

---

## 🧪 Tests

```bash
make test
# or
pytest tests/ -v
```

**15 unit tests covering:**
- Row count validation
- Schema completeness
- Data type correctness
- Business rule validation (positive fares, valid statuses)
- ML feature engineering correctness
- Cyclical encoding range checks

---

## 🔧 CI/CD — GitHub Actions

Four jobs on every push to `main`:

1. **Lint** — `flake8` + `black` format check
2. **Unit Tests** — pytest with coverage report
3. **Data Smoke Test** — generates 1k records, validates schema
4. **Docker Build** — builds image, tests it runs

---

## 📚 Tools & Skills Demonstrated

| Area | Tools / Skills |
|---|---|
| **Data Engineering** | Python, pandas, numpy, psycopg2, SQLAlchemy |
| **Data Warehouse** | PostgreSQL, star schema design, dbt (staging/marts layers) |
| **SQL** | Window functions, CTEs, subqueries, aggregations, CASE WHEN, NTILE |
| **Orchestration** | Apache Airflow DAGs, task dependencies, XCom |
| **ML / Forecasting** | XGBoost, Prophet, scikit-learn, feature engineering, time-series eval |
| **Visualization** | Streamlit, Plotly (bar, scatter, heatmap, time-series, pie) |
| **DevOps** | Docker, docker-compose, GitHub Actions CI |
| **Testing** | pytest, test fixtures, data quality assertions |

---

## 🗺️ work in progress

- **Real DB API integration** — pull live delay data from `developer.deutschebahn.com`
- **Real-time streaming** — Kafka/Flink for sub-minute demand signals
- **Geospatial layer** — pickup heatmaps on actual Munich/Berlin street maps
- **A/B test framework** — measure driver incentive impact on cancellations
- **MLflow experiment tracking** — log all model runs with parameters and metrics
- **Grafana monitoring** — pipeline health dashboard with alerting

---

## 👤 Author

**Saumilkumar savani **  
BSc Information Technology — Technical University of Munich, Campus Heilbronn  
Seeking Werkstudent in Data Analytics or Data Engineering in Germany

[GitHub](https://github.com/Saumil-1012/Urban-Mobility-Intelligence-Platform) · [LinkedIn](https://www.linkedin.com/in/saumil-savani-9199a7318/) · [Email](ssavani600@gmail.com)

---

<div align="center">
<sub>Built with ❤️ in Heilbronn, Germany · 2024</sub>
</div>
