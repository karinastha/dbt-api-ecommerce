{{
    config(
        materialized='incremental',
        unique_key='product_id',
        on_schema_change='fail'
    )
}}

WITH source AS (
    SELECT * FROM {{ source('ecommerce_raw', 'products') }}
    {% if is_incremental() %}
        WHERE loaded_at > (SELECT COALESCE(MAX(loaded_at), '1900-01-01'::timestamp) FROM {{ this }})
    {% endif %}
),

json_extraction AS (
    SELECT
        id,
        data->>'product_id' as product_id,
        data->>'product_category_name' as product_category_name,
        data->>'product_category_name_english' as product_category_name_english,
        data->>'product_description_length' as product_description_length,
        data->>'product_photos_qty' as product_photos_qty,
        data->>'product_weight_g' as product_weight_g,
        data->>'product_length_cm' as product_length_cm,
        data->>'product_height_cm' as product_height_cm,
        data->>'product_width_cm' as product_width_cm,
        loaded_at
    FROM source
),

-- CRITICAL: Filter out invalid records (they go to invalid_products model)
validated AS (
    SELECT *
    FROM json_extraction
    WHERE {{ validate_not_null('product_id') }}
)

SELECT
    product_id,
    -- 1. Portuguese Category
    CASE 
        WHEN product_category_name ~ '^[a-zA-Z0-9+/=]+$' 
             AND position(' ' in product_category_name) = 0
             AND MOD(LENGTH(product_category_name), 4) = 0
        THEN INITCAP(REPLACE(convert_from(decode(product_category_name, 'base64'), 'LATIN1'), '_', ' '))
        ELSE INITCAP(REPLACE(product_category_name, '_', ' '))
    END AS category_name_pt,
    
    -- 2. English Category
    CASE 
        WHEN product_category_name_english ~ '^[a-zA-Z0-9+/=]+$' 
             AND position(' ' in product_category_name_english) = 0
             AND MOD(LENGTH(product_category_name_english), 4) = 0
        THEN INITCAP(REPLACE(convert_from(decode(product_category_name_english, 'base64'), 'LATIN1'), '_', ' '))
        ELSE INITCAP(REPLACE(TRIM(product_category_name_english), '_', ' '))
    END AS category_name_en,
    
    -- Use safe casting macros
    ROUND({{ safe_cast_numeric('product_description_length') }}, 0) AS product_description_length,
    {{ safe_cast_integer('product_photos_qty') }} AS photos_qty,
    {{ safe_cast_numeric('product_weight_g') }} AS weight_g,
    {{ safe_cast_numeric('product_length_cm') }} AS length_cm,
    {{ safe_cast_numeric('product_height_cm') }} AS height_cm,
    {{ safe_cast_numeric('product_width_cm') }} AS width_cm,
    loaded_at
FROM validated