# WHO GHO Data Pipeline

A robust, production-ready Extract-Transform-Load (ETL) pipeline to fetch health data from the [WHO Global Health Observatory (GHO) OData API](https://www.who.int/data/gho/info/gho-odata-api) and load it into a PostgreSQL database.

## 🚀 Key Features

- **Robust Extraction**:
    - Handles pagination automatically.
    - **Smart Fallback**: If incremental filtering fails (common with API date truncation issues), it automatically falls back to a full load ensuring data availability.
- **Metadata-Driven**:
    - Automatically fetches **Dimensions** (e.g., Age Groups, Sex) and **Locations** (Regions, Countries) from the API.
    - **Hierarchy Support**: Correctly links Countries to Regions using API `ParentCode` logic.
    - **Name Protection**: Prioritizes official location names from metadata over data placeholders.
- **Incremental Loading**:
    - Tracks state in the database (`last_scraped_at`).
    - Only fetches data updated since the last successful run.
- **Modern Schema**:
    - **UUIDs** for all Primary Keys.
    - **Strict Typing**: PostgreSQL ENUMs and typed columns.
    - **Semantic Dimensions**: Clear `category_1` / `category_1_value` columns instead of generic `dim1`.
- **Data Quality**:
    - Validates numeric ranges and date formats.
    - Logs invalid records to detailed JSON reports.

## 🏗 Architecture

The pipeline consists of modular components:

1.  **Extractor (`extractor.py`)**:
    -   Connects to WHO OData API.
    -   Fetches Dimensions, Locations, and Indicator Data.
    -   Handles retries and error fallback strategies.
2.  **Transformer (`transformer.py`)**:
    -   Validates raw data against `models.py`.
    -   Maps API codes to database Enums (Sex `MLE`/`FMLE`).
    -   Standardizes dates and numeric values.
3.  **Loader (`loader.py`)**:
    -   **Upserts** data into PostgreSQL.
    -   Resolves Foreign Key relationships (Codes -> UUIDs).
    -   Protects existing metadata (e.g., location names).
4.  **Pipeline Orchestrator (`pipeline.py`)**:
    -   Manages the flow: Metadata Refresh -> Extract -> Transform -> Load -> State Update.

## 🛠 Prerequisites

-   **Python 3.8+**
-   **PostgreSQL 12+** (with `uuid-ossp` extension)
-   **Dependencies**: `psycopg2-binary`, `requests`, `pydantic`

## 📦 Installation

1.  **Clone the repository**:
    ```bash
    git clone https://github.com/Jajabenit250/who-data-pipeline.git
    cd who-data-pipeline
    ```

2.  **Create Virtual Environment**:
    ```bash
    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    ```

3.  **Setup Database**:
    Make sure your Postgres server is running. Then apply the schema:
    ```bash
    # Create database and tables
    createdb who_gho
    psql -d who_gho -f setup.sql
    ```
    *Note: Update `loader.py` `DB_CONFIG` if your credentials differ from the default (`postgres`/`12345`).*

## 🏃 Usage

### 1. Initial Setup (Refresh Metadata)
The pipeline automatically refreshes metadata (Regions, Countries, Dimensions) at the start of every run. You don't need a separate command.

### 2. Manual Run
Run for a specific indicator (e.g., Life Expectancy):
```bash
python3 -m src.pipeline --indicator WHOSIS_000001
```
*First run works as a full load. Subsequent runs are incremental.*

### 3. Bulk Load (All Indicators)
Run for ALL available indicators in the WHO API:
```bash
python3 -m src.pipeline --all
```

### 4. Force Full Reload
Ignore the incremental state and re-fetch everything:
```bash
python3 -m src.pipeline --indicator WHOSIS_000001 --force
```

### 5. Filter by Year
Process specific years only:
```bash
python3 -m src.pipeline --indicator MALARIA_EST_CASES --start_year 2015 --end_year 2021
```

### Automated Daily Run
A shell script is provided to handle virtual environment setup and execution:
```bash
./scripts/run_daily.sh
```

## 🗄 Database Schema

The schema is optimized for analytics:

-   **`locations`**: Spatial dimension.
    -   `id` (UUID)
    -   `code` (VARCHAR) e.g., "KEN"
    -   `name` (VARCHAR) e.g., "Kenya"
    -   `location_type` (VARCHAR) e.g., "COUNTRY", "REGION"
    -   `parent_id` (FK) Links Country to Region.
-   **`indicators`**:
    -   `indicator_code` (VARCHAR) e.g., "WHOSIS_000001"
    -   `last_scraped_at` (TIMESTAMP) State tracking.
-   **`dimensions`**: Metadata for categories (Age Group, Residence).
-   **`observations`**: The actual data.
    -   Links to `locations` and `indicators` via UUIDs.
    -   `numeric_value` (NUMERIC)
    -   `category_1` / `category_2` (Generic dimensions).

## ✅ Verification & Testing

Run the test suite to verify pipeline logic:
```bash
python3 test_pipeline.py
```
This tests:
-   Mocked API interactions.
-   Database upsets and conflict resolution.
-   Incremental state logic.

## 🤝 Contributing

1.  Fork the repo.
2.  Create a feature branch.
3.  Ensure `test_pipeline.py` passes.
4.  Submit a Pull Request.

---

### 🐳 Docker Support

Run the entire stack (Postgres + Pipeline) with one command:

```bash
# Build and Run
docker-compose up --build

# Run a specific command in the container
docker-compose run etl python -m src.pipeline --indicator WHOSIS_000001
```

## 🧪 Testing

Run strict location validation tests map to valid/invalid regions:
```bash
python3 -m unittest tests/test_location_validation.py
```

Run pipeline logic tests (Mocked DB):
```bash
python3 -m unittest tests/test_pipeline.py
```

**Run ALL tests:**
```bash
python3 -m unittest discover tests
```

## 🔮 Future Improvements (Roadmap)

To take this from a robust POC to a scalable production system:

1.  **Airflow / Dagster Orchestration**: Replace `run_daily.sh` with a proper DAG scheduler for dependency management and monitoring.
2.  **AsyncIO**: Use `aiohttp` in `extractor.py` for concurrent fetching of multiple indicators (currently sequential).
3.  **Data Lake Integration**: Write raw JSON to S3/GCS before transformation (ELT pattern) for auditability.
4.  **Schema Migrations**: Use **Alembic** for managing database schema changes versioning.
5.  **Observability**: Integrate Prometheus metrics for record counts and latency tracking.
