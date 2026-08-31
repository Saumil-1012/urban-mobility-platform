# ================================================================
# Urban Mobility Intelligence Platform — Makefile
# Usage: make <target>
# ================================================================

.PHONY: all setup generate load train dashboard docker-up docker-down test dbt-run clean help

# Default
all: help

# ── Setup ────────────────────────────────────────────────────────
setup:
	@echo "📦 Installing Python dependencies..."
	pip install -r requirements.txt
	@echo "✅ Setup complete"

# ── Data Pipeline ────────────────────────────────────────────────
generate:
	@echo "🔄 Generating synthetic data..."
	python ingestion/generate_synthetic_data.py
	@echo "✅ Data generated in data/"

load:
	@echo "📥 Loading data to PostgreSQL..."
	python ingestion/db_loader.py
	@echo "✅ Data loaded"

pipeline: generate load
	@echo "✅ Full pipeline complete"

# ── ML ───────────────────────────────────────────────────────────
train:
	@echo "🤖 Training demand forecasting model..."
	python ml/demand_forecaster.py --train
	@echo "✅ Model trained and saved to ml/models/"

predict:
	@echo "🔮 Running demand forecast..."
	python ml/demand_forecaster.py --predict --city München --hours 24

# ── Dashboard ────────────────────────────────────────────────────
dashboard:
	@echo "🚀 Starting Streamlit dashboard..."
	@echo "   Open: http://localhost:8501"
	streamlit run dashboard/app.py

# ── dbt ──────────────────────────────────────────────────────────
dbt-run:
	@echo "🔧 Running dbt transformations..."
	cd dbt && dbt run --profiles-dir . && dbt test --profiles-dir .

dbt-test:
	cd dbt && dbt test --profiles-dir .

# ── Docker ───────────────────────────────────────────────────────
docker-up:
	@echo "🐳 Starting all services..."
	docker-compose up -d --build
	@echo ""
	@echo "Services:"
	@echo "  Dashboard : http://localhost:8501"
	@echo "  Airflow   : http://localhost:8080 (admin/admin123)"
	@echo "  Postgres  : localhost:5432"

docker-down:
	docker-compose down

docker-logs:
	docker-compose logs -f dashboard

# ── Tests ─────────────────────────────────────────────────────────
test:
	@echo "🧪 Running tests..."
	pytest tests/ -v --tb=short
	@echo "✅ Tests complete"

test-cov:
	pytest tests/ -v --cov=ingestion --cov=ml --cov-report=html
	@echo "Coverage report: htmlcov/index.html"

# ── Cleanup ───────────────────────────────────────────────────────
clean:
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null; true
	rm -rf dbt/target dbt/dbt_packages .pytest_cache htmlcov .coverage

# ── Help ──────────────────────────────────────────────────────────
help:
	@echo ""
	@echo "Urban Mobility Intelligence Platform"
	@echo "====================================="
	@echo ""
	@echo "Quick Start:"
	@echo "  make setup      Install dependencies"
	@echo "  make pipeline   Generate data + load to Postgres"
	@echo "  make train      Train ML model"
	@echo "  make dashboard  Launch Streamlit at localhost:8501"
	@echo ""
	@echo "Docker:"
	@echo "  make docker-up  Start all services (recommended)"
	@echo "  make docker-down Stop all services"
	@echo ""
	@echo "Other:"
	@echo "  make test       Run unit tests"
	@echo "  make dbt-run    Run dbt transformations"
	@echo "  make clean      Remove cache files"
	@echo ""
