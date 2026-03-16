-- =====================================================
-- DROP OLD SCHEMA (if exists from previous migration)
-- =====================================================

-- Drop old invalid schema tables
DROP TABLE IF EXISTS invalid.audit_log CASCADE;
DROP TABLE IF EXISTS invalid.validation_failures CASCADE;

-- Drop old raw schema tables
DROP TABLE IF EXISTS raw.loaded_files CASCADE;
DROP TABLE IF EXISTS raw.orders_items CASCADE;
DROP TABLE IF EXISTS raw.orders_payments CASCADE;
DROP TABLE IF EXISTS raw.orders_reviews CASCADE;
DROP TABLE IF EXISTS raw.orders CASCADE;
DROP TABLE IF EXISTS raw.sellers CASCADE;
DROP TABLE IF EXISTS raw.customers CASCADE;
DROP TABLE IF EXISTS raw.products CASCADE;

-- =====================================================
-- Simplified JSONB-Based Raw Schema Migration
-- =====================================================
-- Purpose: Store raw API responses as JSONB for maximum flexibility
-- No schema migrations needed when API changes
-- Pydantic validation happens BEFORE load
-- Invalid data segregated to invalid schema

-- Create schemas
CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS marts;
CREATE SCHEMA IF NOT EXISTS invalid;

-- =====================================================
-- RAW LAYER: JSONB-Only Tables
-- =====================================================

CREATE TABLE IF NOT EXISTS raw.products (
    id SERIAL PRIMARY KEY,
    data JSONB NOT NULL,
    loaded_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    source_file VARCHAR(500)
);

CREATE TABLE IF NOT EXISTS raw.customers (
    id SERIAL PRIMARY KEY,
    data JSONB NOT NULL,
    loaded_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    source_file VARCHAR(500)
);

CREATE TABLE IF NOT EXISTS raw.sellers (
    id SERIAL PRIMARY KEY,
    data JSONB NOT NULL,
    loaded_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    source_file VARCHAR(500)
);

CREATE TABLE IF NOT EXISTS raw.orders (
    id SERIAL PRIMARY KEY,
    data JSONB NOT NULL,
    loaded_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    source_file VARCHAR(500)
);

CREATE TABLE IF NOT EXISTS raw.orders_reviews (
    id SERIAL PRIMARY KEY,
    data JSONB NOT NULL,
    loaded_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    source_file VARCHAR(500)
);

CREATE TABLE IF NOT EXISTS raw.orders_payments (
    id SERIAL PRIMARY KEY,
    data JSONB NOT NULL,
    loaded_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    source_file VARCHAR(500)
);

CREATE TABLE IF NOT EXISTS raw.orders_items (
    id SERIAL PRIMARY KEY,
    data JSONB NOT NULL,
    loaded_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    source_file VARCHAR(500)
);

-- =====================================================
-- GIN Indexes for Fast JSONB Queries
-- =====================================================

CREATE INDEX IF NOT EXISTS idx_products_data ON raw.products USING GIN (data);
CREATE INDEX IF NOT EXISTS idx_customers_data ON raw.customers USING GIN (data);
CREATE INDEX IF NOT EXISTS idx_sellers_data ON raw.sellers USING GIN (data);
CREATE INDEX IF NOT EXISTS idx_orders_data ON raw.orders USING GIN (data);
CREATE INDEX IF NOT EXISTS idx_orders_reviews_data ON raw.orders_reviews USING GIN (data);
CREATE INDEX IF NOT EXISTS idx_orders_payments_data ON raw.orders_payments USING GIN (data);
CREATE INDEX IF NOT EXISTS idx_orders_items_data ON raw.orders_items USING GIN (data);

-- =====================================================
-- File Tracking Table
-- =====================================================

CREATE TABLE IF NOT EXISTS raw.loaded_files (
    id SERIAL PRIMARY KEY,
    file_path VARCHAR(500) UNIQUE NOT NULL,
    endpoint VARCHAR(255) NOT NULL,
    loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    record_count INTEGER
);

CREATE INDEX IF NOT EXISTS idx_loaded_files_endpoint ON raw.loaded_files(endpoint);
CREATE INDEX IF NOT EXISTS idx_loaded_files_loaded_at ON raw.loaded_files(loaded_at);

-- =====================================================
-- INVALID SCHEMA: Data Quality Tracking
-- =====================================================

-- Validation failures from Pydantic (Python layer)
CREATE TABLE IF NOT EXISTS invalid.validation_failures (
    id SERIAL PRIMARY KEY,
    source_table VARCHAR(255) NOT NULL,
    source_endpoint VARCHAR(255),
    record_data JSONB NOT NULL,
    failure_reason TEXT NOT NULL,
    failed_rule VARCHAR(255),
    validation_errors JSONB,
    ingestion_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_validation_failures_source ON invalid.validation_failures(source_table);
CREATE INDEX IF NOT EXISTS idx_validation_failures_timestamp ON invalid.validation_failures(ingestion_timestamp);
CREATE INDEX IF NOT EXISTS idx_validation_failures_rule ON invalid.validation_failures(failed_rule);
CREATE INDEX IF NOT EXISTS idx_validation_failures_endpoint ON invalid.validation_failures(source_endpoint);

-- Audit log for tracking ETL runs across all layers
CREATE TABLE IF NOT EXISTS invalid.audit_log (
    id SERIAL PRIMARY KEY,
    layer VARCHAR(50) NOT NULL,
    model_name VARCHAR(255) NOT NULL,
    run_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    rows_processed INTEGER,
    rows_valid INTEGER,
    rows_invalid INTEGER,
    status VARCHAR(50),
    error_message TEXT
);

CREATE INDEX IF NOT EXISTS idx_audit_log_layer ON invalid.audit_log(layer);
CREATE INDEX IF NOT EXISTS idx_audit_log_model ON invalid.audit_log(model_name);
CREATE INDEX IF NOT EXISTS idx_audit_log_timestamp ON invalid.audit_log(run_timestamp);
CREATE INDEX IF NOT EXISTS idx_audit_log_status ON invalid.audit_log(status);

-- =====================================================
-- Comments for Documentation
-- =====================================================

COMMENT ON SCHEMA raw IS 'Raw layer: JSONB storage of API responses, no transformations';
COMMENT ON SCHEMA staging IS 'Staging layer: Cleaned and typed data from raw layer (dbt models)';
COMMENT ON SCHEMA marts IS 'Marts layer: Business logic and aggregations (dbt models)';
COMMENT ON SCHEMA invalid IS 'Invalid data tracking: Failed validations and audit logs';

COMMENT ON TABLE raw.products IS 'Raw product data from API stored as JSONB';
COMMENT ON TABLE raw.customers IS 'Raw customer data from API stored as JSONB';
COMMENT ON TABLE raw.sellers IS 'Raw seller data from API stored as JSONB';
COMMENT ON TABLE raw.orders IS 'Raw order data from API stored as JSONB';
COMMENT ON TABLE raw.orders_reviews IS 'Raw review data from API stored as JSONB';
COMMENT ON TABLE raw.orders_payments IS 'Raw payment data from API stored as JSONB';
COMMENT ON TABLE raw.orders_items IS 'Raw order item data from API stored as JSONB';

COMMENT ON TABLE invalid.validation_failures IS 'Records that failed Pydantic validation before loading to raw layer';
COMMENT ON TABLE invalid.audit_log IS 'Audit trail of all ETL runs across raw, staging, and marts layers';
