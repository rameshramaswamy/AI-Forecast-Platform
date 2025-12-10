**Forecast Platform** is an enterprise-grade forecasting engine designed for high-volatility pharmaceutical supply chains in emerging markets. It combines state-of-the-art Deep Learning (Temporal Fusion Transformers) with Inventory Control Theory (EOQ, Safety Stock) to prevent stockouts and financial waste in hospitals.

---

## System Architecture

The platform follows a **Hybrid Lakehouse** architecture composed of four decoupled microservices:

1.  **Data Plane (The Plumbing):** Streaming ingestion, sanitization, and warehousing.
2.  **ML Plane (The Arena):** A competitive inference engine where Baseline models (ARIMA/Prophet) fight Deep Learning models (TFT) for accuracy.
3.  **Intelligence Plane (The Solver):** Vectorized Monte Carlo simulations and Inventory Logic to convert predictions into orders.
4.  **Application Plane (The Gateway):** Secure, cached APIs serving the frontend dashboard.

```mermaid
graph TD
    Sources[ERPs / CSVs] -->|Stream| API[Ingestion API]
    API -->|AES-256| MinIO[Data Lake (MinIO)]
    MinIO -->|Polars ETL| Dagster[Dagster Pipeline]
    Dagster -->|Bulk Copy| DB[(TimescaleDB)]

    DB -->|Training Data| ML[ML Engine (The Arena)]
    ML -->|Metrics| MLflow[MLflow Registry]
    ML -->|Forecasts| DB

    DB -->|Forecasts| Opt[Optimization Engine]
    Opt -->|Monte Carlo / EOQ| DB

    User -->|JWT Auth| Backend[FastAPI Backend]
    Backend -->|Cache| Redis
    Backend -->|Read| DB
```

---

## Quick Start

### Prerequisites

- **Docker Desktop** (with Docker Compose v2)
- **Python 3.10+** (for local scripting)
- **Make** (optional, for convenience)

### 1. Installation

Clone the repository and generate the scaffolding (if starting fresh):

```bash
git clone https://github.com/niora-systems/niora-horizon.git
cd niora-horizon
```

### 2. Launch the Platform

We use Docker Compose to orchestrate the entire stack (Database, Redis, MinIO, MLflow, API, Workers).

```bash
cd infrastructure/docker
docker-compose up --build -d
```

### 3. Initialize Services

Apply database migrations and seed initial policies.

```bash
# 1. Apply Schema Migrations
docker-compose exec api alembic upgrade head

# 2. (Optional) Seed Admin User
docker-compose exec api python scripts/create_superuser.py
```

---

## Modules & Features

### 1. Data Plumbing (`data-pipeline/`)

- **Tech:** Dagster, Polars, Great Expectations, MinIO.
- **Features:**
  - **Shift-Left Validation:** API rejects bad CSV schemas instantly before upload.
  - **Streaming ETL:** Processes GB-sized files in chunks using Polars LazyFrames.
  - **Idempotency:** `etl_manifest` table prevents duplicate processing of files.
  - **Dead Letter Queue:** Automatically moves failed files to `rejected/` bucket.

### 2. Machine Learning Engine (`ml-engine/`)

- **Tech:** PyTorch (NeuralForecast), StatsForecast, MLflow, Joblib.
- **Features:**
  - **The Arena:** Automatically pits **Prophet** against **Temporal Fusion Transformers (TFT)**. The winner (lowest MAE on backtest) is selected for production.
  - **Vectorization:** Uses `StatsForecast` to train 10,000+ ARIMA models in seconds.
  - **Drift Detection:** Alerts operators if model accuracy degrades (High MAE).
  - **Resilience:** Automatic fallback to Exponential Smoothing if data is sparse.

### 3. Optimization Engine (`optimization-engine/`)

- **Tech:** NumPy, Numba (JIT), SciPy.
- **Features:**
  - **Financial Logic:** Calculates **Economic Order Quantity (EOQ)** to optimize spend.
  - **Risk Engine:** Runs 2,000 **Monte Carlo simulations** per SKU using Numba-compiled kernels to predict stockout probability.
  - **Supplier Constraints:** Handles MOQ (Minimum Order Quantity) and Pack Size rounding.
  - **Dynamic Service Levels:** Automatically targets 99% availability for Class A drugs (Life-saving) vs 85% for Class C.

### 4. Backend API (`backend/`)

- **Tech:** FastAPI, Pydantic, SQLAlchemy 2.0 (Async), Redis.
- **Features:**
  - **Security:** OAuth2 (JWT) with Row-Level Security (Hospital A cannot see Hospital B's data).
  - **Performance:** Redis Caching for dashboard endpoints.
  - **Auditability:** Structured JSON logging with PII redaction.

---

## Developer Interface

Once the stack is up, access the following interfaces:

| Service        | URL                          | Credentials (Dev)           | Description                  |
| :------------- | :--------------------------- | :-------------------------- | :--------------------------- |
| **API Docs**   | `http://localhost:8000/docs` | `admin@niora.org`           | Swagger UI for all endpoints |
| **Dagster UI** | `http://localhost:3000`      | N/A                         | ETL Pipeline Orchestrator    |
| **MLflow UI**  | `http://localhost:5000`      | N/A                         | Model Experiments & Registry |
| **MinIO**      | `http://localhost:9001`      | `minioadmin` / `minioadmin` | S3 Object Storage Browser    |

---

## Testing & Verification

### Run Unit Tests

```bash
# Backend Tests
docker-compose exec api pytest

# ML Engine Tests
docker-compose exec ml-engine pytest
```

### End-to-End Test Workflow

1.  **Ingest Data:** POST a CSV to `/api/v1/ingestion/upload`.
2.  **Trigger ETL:** Watch the job complete in Dagster UI.
3.  **Run Forecasting:** `docker-compose up ml-engine`.
4.  **Run Optimization:** `docker-compose up optimization-engine`.
5.  **Get Recommendations:** GET `/api/v1/procurement/recommendations`.

---

## Repository Structure

```text
niora-horizon/
├── backend/                # FastAPI Application (Layer 4)
│   ├── alembic/            # Database Migrations
│   └── app/
│       ├── api/            # Routes (Auth, Ingestion, Forecasts)
│       └── logic/          # Core Business Logic
├── data-pipeline/          # Dagster ETL (Layer 1)
│   └── niora_pipeline/
│       └── assets/         # Polars Cleaning Logic
├── ml-engine/              # Forecasting Service (Layer 2)
│   └── app/
│       ├── core/           # The "Arena" Logic
│       └── models/         # PyTorch & Prophet Models
├── optimization-engine/    # Inventory Solver (Layer 3)
│   └── app/logic/          # EOQ & Monte Carlo Solvers
└── infrastructure/         # Terraform & Docker
    ├── docker/             # Docker Compose files
    └── terraform/          # AWS Infrastructure Code
```

---

## Security & Compliance

- **Encryption at Rest:** All S3 objects are AES-256 encrypted.
- **Least Privilege:** Containers run as non-root user `niora`.
- **Rate Limiting:** `SlowAPI` (Redis-backed) protects against DDoS.
- **PII Protection:** Logs are scrubbed of sensitive tokens and patient identifiers.

---

## Contributing

1.  Fork the Project
2.  Create your Feature Branch (`git checkout -b feature/AmazingFeature`)
3.  Commit your Changes (`git commit -m 'Add some AmazingFeature'`)
4.  Push to the Branch (`git push origin feature/AmazingFeature`)
5.  Open a Pull Request

---

**Developed by Niora Systems**  
_Predicting Demand. Saving Lives._
