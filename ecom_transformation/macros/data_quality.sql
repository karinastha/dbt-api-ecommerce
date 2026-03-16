{% macro incremental_filter(timestamp_column='loaded_at') %}
    {# 
    ================================================================================================
    MACRO: incremental_filter
    ================================================================================================
    
    Purpose:
        Optimizes incremental model loads by filtering only new/updated records based on timestamp.
        Prevents full table scans on subsequent dbt runs.
    
    Parameters:
        - timestamp_column (string): Name of timestamp column to filter on. Default: 'loaded_at'
    
    Returns:
        - WHERE clause filtering for records newer than max existing timestamp
        - Returns empty string on initial run (full load)
    
    Usage:
        SELECT * FROM {{ source('raw', 'orders') }}
        {{ incremental_filter('loaded_at') }}
    
    Business Value:
        - Reduces runtime from hours to minutes for large tables
        - Enables hourly refreshes without full rescans
    ================================================================================================
    #}
    {% if is_incremental() %}
        WHERE {{ timestamp_column }} > (SELECT COALESCE(MAX({{ timestamp_column }}), '1900-01-01'::timestamp) FROM {{ this }})
    {% endif %}
{% endmacro %}


{% macro validate_not_null(column_name) %}
    {# 
    ================================================================================================
    MACRO: validate_not_null
    ================================================================================================
    
    Purpose:
        Comprehensive null validation for JSONB-extracted fields.
        Handles edge cases from API responses (empty strings, literal 'null' strings).
    
    Pa 
    ================================================================================================
    MACRO: validate_type_numeric
    ================================================================================================
    
    Purpose:
        Type validation for numeric fields extracted from JSONB.
        Ensures data can be safely cast to FLOAT/NUMERIC without errors.
    
    Parameters:
        - column_name (string): String column to validate for numeric content
    
    Returns:
        - Boolean SQL expression using regex pattern matching
    
    Usage:
        WHERE {{ validate_type_numeric('price') }}
    
    Valid Patterns:
        ✓ '123' (integers)
        ✓ '123.45' (decimals)
        ✓ '0.99' (leading zero decimals)
        ✗ 'abc', '', 'null'
    ================================================================================================
    Returns:
        - Boolean SQL expression: TRUE if field contains meaningful data
    
    Usage:
        WHERE {{ validate_not_null('product_id') }}
    
    Validation Rules:
        ✓ Rejects SQL NULL
        ✓ Rejects empty strings ''
        ✓ Rejects string literal 'null' (common in API responses)
    ================================================================================================
    #}
    {{ column_name }} IS NOT NULL AND {{ column_name }} != '' AND {{ column_name }} != 'null'
{% endmacro %}


{% macro validate_type_numeric(column_name) %}
    {#
        Macro to check if column contains numeric value.
        Usage: WHERE {{ validate_type_numeric('price') }}
    #}
    {{ column_name }} ~ '^[0-9]+\.?[0-9]*$'
{% endmacro %}


{% macro validate_type_integer(column_name) %}
    {#
        Macro to check if column contains integer value.
        Usage: WHERE {{ validate_type_integer('quantity') }}
    #}
    {{ column_name }} ~ '^[0-9]+$'
{% endmacro %}


{% macro validate_date_format(column_name, format='YYYY-MM-DD') %}
    {#
        Macro to validate date format.
        Usage: WHERE {{ validate_date_format('order_date') }}
    #}
    {{ column_name }} ~ '^\d{4}-\d{2}-\d{2}'
{% endmacro %}


{% macro safe_cast_numeric(column_name, default_value=0) %}
    {#
        Safely cast column to numeric, handling NaN and empty values.
        Usage: {{ safe_cast_numeric('price', 0.0) }}
    #}
    CAST(NULLIF(NULLIF(NULLIF({{ column_name }}, ''), 'NaN'), 'null') AS NUMERIC)
{% endmacro %}


{% macro safe_cast_integer(column_name, default_value=0) %}
    {#
        Safely cast column to integer, handling NaN and empty values.
        Usage: {{ safe_cast_integer('quantity', 0) }}
    #}
    CAST(NULLIF(NULLIF(NULLIF({{ column_name }}, ''), 'NaN'), 'null') AS NUMERIC)::INTEGER
{% endmacro %}


{% macro safe_cast_timestamp(column_name) %}
    {#
        Safely cast column to timestamp, handling empty values.
        Usage: {{ safe_cast_timestamp('order_date') }}
    #}
    CAST(NULLIF(NULLIF({{ column_name }}, ''), 'null') AS TIMESTAMP)
{% endmacro %}


{% macro log_invalid_to_table(source_table, validation_rule, where_clause) %}
    {#
        Macro to log invalid records to invalid schema.
        This is typically used as a post-hook.
        
        Usage in model config:
        {{
            config(
                post_hook=[
                    "{{ log_invalid_to_table('stg_products', 'null_product_id', 'product_id IS NULL') }}"
                ]
            )
        }}
    #}
    INSERT INTO invalid.validation_failures (
        source_table,
        source_endpoint,
        record_data,
        failure_reason,
        failed_rule,
        ingestion_timestamp
    )
    SELECT
        '{{ source_table }}' as source_table,
        '{{ source_table }}' as source_endpoint,
        to_jsonb(invalid_records.*) as record_data,
        'Failed {{ validation_rule }}' as failure_reason,
        '{{ validation_rule }}' as failed_rule,
        CURRENT_TIMESTAMP as ingestion_timestamp
    FROM {{ source_table }} as invalid_records
    WHERE {{ where_clause }}
{% endmacro %}


{% macro get_invalid_records_filter() %}
    {#
        Common filter to exclude invalid records.
        Customize based on your validation rules.
    #}
    1=1  -- Placeholder, override in specific models
{% endmacro %}


{% macro audit_log_insert(layer, model_name, rows_processed, rows_valid, rows_invalid, status='success') %}
    {#
        Macro to insert audit log entry.
        Usage as post-hook:
        post_hook=[
            "{{ audit_log_insert('staging', 'stg_products', 100, 95, 5) }}"
        ]
    #}
    INSERT INTO invalid.audit_log (
        layer,
        model_name,
        rows_processed,
        rows_valid,
        rows_invalid,
        status
    ) VALUES (
        '{{ layer }}',
        '{{ model_name }}',
        {{ rows_processed }},
        {{ rows_valid }},
        {{ rows_invalid }},
        '{{ status }}'
    )
{% endmacro %}
