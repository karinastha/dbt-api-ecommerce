# Production-Ready ELT Pipeline - Enhanced Documentation

## Overview

This is a **production-grade ELT (Extract, Load, Transform) pipeline** that extracts data from an E-commerce REST API, validates it using Pydantic, loads raw data into PostgreSQL, and transforms it using dbt.

### Key Production Features

✅ **Centralized Error Logging** - All failures logged with context  
✅ **OAuth Token Management** - Automatic token refresh before expiry  
✅ **Idempotent Extraction** - Skip already-extracted data  
✅ **Schema Validation** - Pydantic models validate data structure  
✅ **Retry Logic** - Exponential backoff for transient failures  
✅ **Invalid Data Handling** - Segregate and track validation failures  
✅ **Connection Pooling** - Efficient HTTP session management  
✅ **Metadata Tracking** - Track extraction history and changes  

---

## Architecture

```
API → Python (Extract + Validate) → JSON Files → Python (Load) → PostgreSQL (Raw) → dbt (Transform) → PostgreSQL (Marts)
```

### Data Flow

1. **Extract**: Python script fetches data from API with authentication
2. **Validate**: Pydantic schemas validate data structure
3. **Persist**: Raw data saved to local JSON files
4. **Load**: Bulk insert into PostgreSQL raw schema
5. **Transform**: dbt models clean and build dimensional model

---

## Tech Stack

- **Language**: Python 3.11+
- **Database**: PostgreSQL 16+
- **Transformation**: dbt Core (v1.11+) with dbt-postgres adapter
- **Validation**: Pydantic v2.5+
- **Key Libraries**: requests, pandas, sqlalchemy, python-dotenv

---

## Project Structure

```
dbt_ecom1/
├── etl_pipeline/
│   ├── client.py              # Enhanced API client with error logging
│   ├── extract.py             # Idempotent extraction with validation
│   ├── schemas.py             # Pydantic validation schemas
│   ├── load_raw_data.py       # Load JSON to PostgreSQL
│   └── extract1.py            # Alternative extractor
├── ecom_transformation/       # dbt project
│   ├── models/
│   │   ├── staging/          # Staging models
│   │   └── marts/            # Dimension & Fact tables
│   ├── macros/               # Custom macros
│   └── tests/                # Data quality tests
├── data/
│   └── raw/                  # Extracted JSON files
│       └── invalid/          # Invalid records for analysis
├── logs/                     # Application logs
├── .env                      # Environment variables (gitignored)
├── .env_example              # Template for environment setup
├── requirements.txt          # Python dependencies
└── README.md                 # This file
```

---

## Getting Started

### 1. Prerequisites

- Python 3.11+ installed
- PostgreSQL 16+ installed and running
- API credentials (username/password or OAuth)

### 2. Environment Setup

**Clone and install dependencies:**

```bash
# Install Python dependencies
pip install -r requirements.txt
```

**Create `.env` file** (copy from `.env_example`):

```bash
# PostgreSQL Database
DB_USER=postgres
DB_PASSWORD=your_password
DB_HOST=localhost
DB_PORT=5432
DB_NAME=ecom_db

# API Credentials
USER_NAME=your_api_username
PASSWORD=your_api_password
```

### 3. Configure dbt

Ensure your `~/.dbt/profiles.yml` is configured:

```yaml
ecom_transformation:
  target: dev
  outputs:
    dev:
      type: postgres
      host: localhost
      user: postgres
      password: your_password
      port: 5432
      dbname: ecom_db
      schema: public
      threads: 4
```

---

## Running the Pipeline

### Step 1: Extract Data (with Validation)

```bash
cd etl_pipeline
python extract.py
```

**What it does:**
- Authenticates with API (auto-refreshes tokens)
- Fetches data from all endpoints with pagination
- Validates data against Pydantic schemas
- Saves raw data to `data/raw/` as JSON
- Tracks metadata for idempotency
- Logs all errors to `extraction.log`
- Saves invalid records to `data/raw/invalid/`

**Features:**
- ✅ **Idempotent**: Skips data extracted within last hour
- ✅ **Change Detection**: Only saves if data has changed (MD5 hash)
- ✅ **Retry Logic**: 3 attempts with exponential backoff
- ✅ **Schema Validation**: Validates structure before saving
- ✅ **Error Logging**: Categorizes auth, token, API, schema errors

**Output:**
```
[+] Extracting: products...
   ✓ Success: 1250 valid records, 0 invalid
   → Saved 1250 records to data/raw/products_20260126_143022.json

[+] Extracting: customers...
   ⊘ Skipping: extracted 15 minutes ago

[+] Extracting: orders...
   ✓ Success: 3420 valid records, 5 invalid
   → Saved 3420 records to data/raw/orders_20260126_143025.json
   → Saved 5 invalid records to data/raw/invalid/orders_invalid_20260126_143025.json
```

### Step 2: Load to PostgreSQL

```bash
python load_raw_data.py
```

**What it does:**
- Reads JSON files from `data/raw/`
- Bulk inserts into PostgreSQL `raw` schema
- Tracks loaded files to prevent duplicates

### Step 3: Transform with dbt

```bash
cd ../ecom_transformation
dbt run
dbt test
```

**What it does:**
- Builds staging views (cleaning, deduplication)
- Creates dimension and fact tables
- Runs data quality tests

---

## Error Logging & Monitoring

### Centralized Error Logging

All errors are logged with detailed context:

**Error Categories:**
- `auth_failure` - Invalid credentials
- `authorization_failure` - Access forbidden (403)
- `token_refresh_failure` - Token refresh failed
- `token_expiration` - Token expired mid-request
- `api_4xx` - Client errors (400-499)
- `api_5xx` - Server errors (500-599)
- `api_timeout` - Request timeout
- `api_connection_error` - Network issues
- `schema_mismatch` - Pydantic validation failure

### Log Files

1. **`extraction.log`** - All extraction activity
2. **`data/raw/error_log.json`** - Structured error log with summary
3. **`data/raw/extraction_summary_*.json`** - Extraction results per run

### View Error Summary

```python
from etl_pipeline.client import EcomAPIClient

client = EcomAPIClient(BASE_URL, username, password)
# ... run extraction ...

# Get error summary
summary = client.get_error_summary()
print(f"Total Errors: {summary['total_errors']}")
print(f"Breakdown: {summary['error_breakdown']}")
```

---

## Idempotent Extraction

The pipeline prevents duplicate extractions:

1. **Time-based**: Skips if extracted within last hour
2. **Hash-based**: Skips if data hasn't changed (MD5 comparison)
3. **Metadata tracking**: Stores extraction history in `*_metadata.json`

**Force re-extraction:**

```python
# In extract.py, modify:
result = extract_endpoint(client, endpoint, force=True)
```

---

## Schema Validation

### Pre-load Validation (Pydantic)

Validates data structure before saving:

```python
class RawProduct(BaseModel):
    product_id: Any = None
    # ... other fields
    
    class Config:
        extra = 'allow'  # Flexible for raw data
```

### Invalid Record Handling

Invalid records are:
1. Logged with validation errors
2. Saved to `data/raw/invalid/` for analysis
3. Excluded from main dataset

**Analyze invalid records:**

```bash
cat data/raw/invalid/orders_invalid_*.json | jq '.invalid_records[].validation_errors'
```

---

## Retry Logic

Automatic retries with exponential backoff:

- **Max Retries**: 3 attempts
- **Backoff**: 2^attempt seconds (2s, 4s, 8s)
- **Retry on**: 429, 500, 502, 503, 504, timeouts, connection errors

---

## Data Model (Galaxy Schema)

### Staging Layer (`staging` schema)
- Base64 decoding
- Date standardization
- Deduplication

### Marts Layer (`marts` schema)

**Dimensions:**
- `dim_customers` - Customer details
- `dim_products` - Product catalog
- `dim_orders` - Order header
- `dim_date` - Date dimension

**Facts:**
- `fact_order_items` - Line items with revenue
- `fct_payments` - Payment transactions
- `fct_reviews` - Customer reviews
- `fact_orders` - Aggregated order metrics

---

## Data Quality Tests

**dbt tests enforce:**
- ✅ Uniqueness of surrogate keys
- ✅ Referential integrity (foreign keys)
- ✅ Not null constraints
- ✅ Custom business rules

```bash
dbt test
```

---

## Monitoring & Observability

### Extraction Metrics

Each run generates a summary:

```json
{
  "summary": {
    "total": 7,
    "successful": 5,
    "failed": 0,
    "skipped": 1,
    "unchanged": 1
  }
}
```

### Error Tracking

```json
{
  "total_errors": 3,
  "error_breakdown": {
    "api_4xx": 2,
    "schema_mismatch": 1
  }
}
```

---

## Production Checklist

- [x] Centralized error logging
- [x] OAuth token management with auto-refresh
- [x] Retry logic with exponential backoff
- [x] Connection pooling
- [x] Idempotent extraction
- [x] Schema validation (Pydantic)
- [x] Invalid data segregation
- [x] Metadata tracking
- [x] Comprehensive logging
- [x] Error categorization
- [ ] Database connection pooling (in load script)
- [ ] dbt incremental models
- [ ] Airflow/scheduler integration
- [ ] Alerting on failures
- [ ] Performance monitoring

---

## Troubleshooting

### Authentication Failures

Check `extraction.log` for:
```
[AUTH_FAILURE] Invalid credentials | Details: {"username": "...", "status_code": 401}
```

**Fix**: Verify `USER_NAME` and `PASSWORD` in `.env`

### Token Refresh Failures

```
[TOKEN_REFRESH_FAILURE] Refresh token expired
```

**Fix**: Client will automatically re-login

### Schema Validation Failures

```
Schema validation failed for products record 42: ValidationError(...)
```

**Fix**: Check `data/raw/invalid/products_invalid_*.json` for details

### API Errors

**4xx errors**: Check request parameters
**5xx errors**: API server issue, will retry automatically

---

## Next Steps

1. **Add Database Loading**: Enhance `load_raw_data.py` with connection pooling
2. **Implement dbt Incremental Models**: For efficient updates
3. **Add Data Quality Checks**: Custom dbt tests for business rules
4. **Set Up Orchestration**: Airflow DAG for scheduled runs
5. **Add Alerting**: Email/Slack notifications on failures
6. **Performance Tuning**: Optimize bulk inserts and queries

---

## License

MIT License

---

## Support

For issues or questions, check:
- `extraction.log` for detailed logs
- `data/raw/error_log.json` for error summary
- `data/raw/invalid/` for validation failures