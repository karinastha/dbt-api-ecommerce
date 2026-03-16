-- Invalid products model: Captures records that fail validation during raw -> staging transition
{{
    config(
        materialized='incremental',
        unique_key='id',
        schema='invalid'
    )
}}

WITH source AS (
    SELECT 
        id,
        data,
        loaded_at
    FROM {{ source('ecommerce_raw', 'products') }}
    {% if is_incremental() %}
        WHERE loaded_at > (SELECT COALESCE(MAX(ingestion_timestamp), '1900-01-01'::timestamp) FROM {{ this }})
    {% endif %}
),

json_extraction AS (
    SELECT
        id,
        data,
        data->>'product_id' as product_id,
        loaded_at
    FROM source
),

-- Identify INVALID records with specific failure reasons
invalid_records AS (
    SELECT
        id,
        'raw.products' as source_table,
        'products' as source_endpoint,
        data as record_data,
        CASE
            WHEN product_id IS NULL THEN 'product_id is NULL'
            WHEN product_id = '' THEN 'product_id is empty string'
            WHEN product_id = 'null' THEN 'product_id is string literal null'
            WHEN TRIM(product_id) = '' THEN 'product_id is whitespace only'
            ELSE 'unknown validation failure'
        END as failure_reason,
        'not_null_check' as failed_rule,
        loaded_at as ingestion_timestamp
    FROM json_extraction
    WHERE product_id IS NULL
       OR product_id = ''
       OR product_id = 'null'
       OR TRIM(product_id) = ''
)

SELECT 
    id,
    source_table,
    source_endpoint,
    record_data,
    failure_reason,
    failed_rule,
    ingestion_timestamp
FROM invalid_records
