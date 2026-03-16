-- =====================================================
-- Staging Schema Migration
-- =====================================================
-- Purpose: Create staging layer with typed columns
-- This layer receives validated data from raw JSONB
-- and applies proper data types and constraints
-- =====================================================

-- Create staging schema
CREATE SCHEMA IF NOT EXISTS staging;

-- =====================================================
-- Staging Tables
-- =====================================================

CREATE TABLE IF NOT EXISTS staging.products (
    id SERIAL PRIMARY KEY,
    product_id VARCHAR(255) NOT NULL UNIQUE,
    product_category_name TEXT,
    product_category_name_english TEXT,
    product_name_length INTEGER CHECK (product_name_length >= 0),
    product_description_length INTEGER CHECK (product_description_length >= 0),
    product_photos_qty INTEGER CHECK (product_photos_qty >= 0),
    product_weight_g DECIMAL(10,2) CHECK (product_weight_g >= 0),
    product_length_cm DECIMAL(10,2) CHECK (product_length_cm >= 0),
    product_height_cm DECIMAL(10,2) CHECK (product_height_cm >= 0),
    product_width_cm DECIMAL(10,2) CHECK (product_width_cm >= 0),
    
    -- Metadata
    raw_record_id INTEGER REFERENCES raw.products(id),
    loaded_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS staging.customers (
    id SERIAL PRIMARY KEY,
    customer_id VARCHAR(255) NOT NULL UNIQUE,
    customer_unique_id VARCHAR(255),
    customer_zip_code_prefix VARCHAR(50),
    customer_city VARCHAR(255),
    customer_state VARCHAR(2),  -- Brazilian state codes are 2 letters
    
    -- Metadata
    raw_record_id INTEGER REFERENCES raw.customers(id),
    loaded_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS staging.sellers (
    id SERIAL PRIMARY KEY,
    seller_id VARCHAR(255) NOT NULL UNIQUE,
    seller_zip_code_prefix VARCHAR(50),
    seller_city VARCHAR(255),
    seller_state VARCHAR(2),  -- Brazilian state codes are 2 letters
    
    -- Metadata
    raw_record_id INTEGER REFERENCES raw.sellers(id),
    loaded_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS staging.orders (
    id SERIAL PRIMARY KEY,
    order_id VARCHAR(255) NOT NULL UNIQUE,
    customer_id VARCHAR(255) NOT NULL,
    order_status VARCHAR(50),
    order_purchase_timestamp TIMESTAMPTZ,
    order_approved_at TIMESTAMPTZ,
    order_delivered_carrier_date TIMESTAMPTZ,
    order_delivered_customer_date TIMESTAMPTZ,
    order_estimated_delivery_date TIMESTAMPTZ,
    
    -- Metadata
    raw_record_id INTEGER REFERENCES raw.orders(id),
    loaded_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS staging.orders_reviews (
    id SERIAL PRIMARY KEY,
    review_id VARCHAR(255) NOT NULL UNIQUE,
    order_id VARCHAR(255) NOT NULL,
    review_score INTEGER CHECK (review_score BETWEEN 1 AND 5),
    review_comment_title TEXT,
    review_comment_message TEXT,
    review_creation_date TIMESTAMPTZ,
    review_answer_timestamp TIMESTAMPTZ,
    
    -- Metadata
    raw_record_id INTEGER REFERENCES raw.orders_reviews(id),
    loaded_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS staging.orders_payments (
    id SERIAL PRIMARY KEY,
    order_id VARCHAR(255) NOT NULL,
    payment_sequential INTEGER,
    payment_type VARCHAR(100),
    payment_installments INTEGER CHECK (payment_installments > 0),
    payment_value DECIMAL(10,2) CHECK (payment_value >= 0),
    
    -- Metadata
    raw_record_id INTEGER REFERENCES raw.orders_payments(id),
    loaded_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    
    -- Composite unique constraint (order can have multiple payments)
    UNIQUE (order_id, payment_sequential)
);

CREATE TABLE IF NOT EXISTS staging.orders_items (
    id SERIAL PRIMARY KEY,
    order_id VARCHAR(255) NOT NULL,
    order_item_id INTEGER NOT NULL,
    product_id VARCHAR(255) NOT NULL,
    seller_id VARCHAR(255) NOT NULL,
    shipping_limit_date TIMESTAMPTZ,
    price DECIMAL(10,2) CHECK (price >= 0),
    freight_value DECIMAL(10,2) CHECK (freight_value >= 0),
    
    -- Metadata
    raw_record_id INTEGER REFERENCES raw.orders_items(id),
    loaded_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    
    -- Composite unique constraint
    UNIQUE (order_id, order_item_id, product_id)
);

-- =====================================================
-- Indexes for Performance
-- =====================================================

-- Primary key indexes
CREATE INDEX IF NOT EXISTS idx_staging_products_product_id ON staging.products(product_id);
CREATE INDEX IF NOT EXISTS idx_staging_customers_customer_id ON staging.customers(customer_id);
CREATE INDEX IF NOT EXISTS idx_staging_sellers_seller_id ON staging.sellers(seller_id);
CREATE INDEX IF NOT EXISTS idx_staging_orders_order_id ON staging.orders(order_id);
CREATE INDEX IF NOT EXISTS idx_staging_orders_reviews_review_id ON staging.orders_reviews(review_id);

-- Foreign key indexes
CREATE INDEX IF NOT EXISTS idx_staging_orders_customer_id ON staging.orders(customer_id);
CREATE INDEX IF NOT EXISTS idx_staging_orders_reviews_order_id ON staging.orders_reviews(order_id);
CREATE INDEX IF NOT EXISTS idx_staging_orders_payments_order_id ON staging.orders_payments(order_id);
CREATE INDEX IF NOT EXISTS idx_staging_orders_items_order_id ON staging.orders_items(order_id);
CREATE INDEX IF NOT EXISTS idx_staging_orders_items_product_id ON staging.orders_items(product_id);
CREATE INDEX IF NOT EXISTS idx_staging_orders_items_seller_id ON staging.orders_items(seller_id);

-- Timestamp indexes for time-based queries
CREATE INDEX IF NOT EXISTS idx_staging_orders_purchase_timestamp ON staging.orders(order_purchase_timestamp);
CREATE INDEX IF NOT EXISTS idx_staging_orders_delivered_date ON staging.orders(order_delivered_customer_date);

-- =====================================================
-- Comments for Documentation
-- =====================================================

COMMENT ON SCHEMA staging IS 'Staging layer with validated and typed data from raw JSONB';

COMMENT ON TABLE staging.products IS 'Validated product data with proper data types';
COMMENT ON TABLE staging.customers IS 'Validated customer data with proper data types';
COMMENT ON TABLE staging.sellers IS 'Validated seller data with proper data types';
COMMENT ON TABLE staging.orders IS 'Validated order data with proper data types';
COMMENT ON TABLE staging.orders_reviews IS 'Validated order review data with proper data types';
COMMENT ON TABLE staging.orders_payments IS 'Validated order payment data with proper data types';
COMMENT ON TABLE staging.orders_items IS 'Validated order item data with proper data types';

COMMENT ON COLUMN staging.products.raw_record_id IS 'Reference to the source record in raw layer';
COMMENT ON COLUMN staging.customers.raw_record_id IS 'Reference to the source record in raw layer';
COMMENT ON COLUMN staging.sellers.raw_record_id IS 'Reference to the source record in raw layer';
COMMENT ON COLUMN staging.orders.raw_record_id IS 'Reference to the source record in raw layer';
COMMENT ON COLUMN staging.orders_reviews.raw_record_id IS 'Reference to the source record in raw layer';
COMMENT ON COLUMN staging.orders_payments.raw_record_id IS 'Reference to the source record in raw layer';
COMMENT ON COLUMN staging.orders_items.raw_record_id IS 'Reference to the source record in raw layer';
