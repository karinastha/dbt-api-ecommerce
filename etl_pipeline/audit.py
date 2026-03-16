import os
import json
import logging
from typing import List, Any
from dotenv import load_dotenv
from sqlalchemy import create_engine, text, inspect
from pydantic import ValidationError

# Import from your package structure
# from etl_pipeline.schemas.staging import STAGING_CONFIG_MAP
from schemas.staging import STAGING_CONFIG_MAP
# Configure Logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

load_dotenv()

# DB Config
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT")
DB_NAME = os.getenv("DB_NAME")
SCHEMA = "staging"
INVALID_TABLE = "invalid_staging_records"

def get_engine():
    url = f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
    return create_engine(url)

def prepare_audit_table(engine):
    """Creates the table to store post-transformation errors."""
    inspector = inspect(engine)
    if not inspector.has_table(INVALID_TABLE, schema=SCHEMA):
        logger.info(f"Creating {SCHEMA}.{INVALID_TABLE}...")
        ddl = f"""
        CREATE TABLE {SCHEMA}.{INVALID_TABLE} (
            id SERIAL PRIMARY KEY,
            source_table TEXT,
            record_pk TEXT,  -- Stores the ID of the bad record
            raw_payload JSONB,
            error_message TEXT,
            _quarantined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
        with engine.begin() as conn:
            conn.execute(text(ddl))

def quarantine_records(conn, table_name, pk_def, invalid_batch):
    """
    1. Inserts bad records into invalid table.
    2. Deletes bad records from source table.
    """
    if not invalid_batch:
        return

    # 1. Prepare Insert Data
    insert_rows = []
    pks_to_delete = []

    for item in invalid_batch:
        row_data = item['data']
        
        # Extract PK value for logging and deletion
        if isinstance(pk_def, list):
            # Composite Key: create tuple (val1, val2)
            pk_val = tuple(row_data[k] for k in pk_def)
            pk_str = str(pk_val) # Store as string representation in error log
        else:
            pk_val = row_data[pk_def]
            pk_str = str(pk_val)

        pks_to_delete.append(pk_val)
        
        # Serialize for JSONB
        # We need to handle datetime objects for JSON serialization
        json_ready_data = json.dumps(row_data, default=str)

        insert_rows.append({
            "source_table": table_name,
            "record_pk": pk_str,
            "raw_payload": json_ready_data,
            "error_message": item['error']
        })

    # 2. Perform INSERT to Invalid Table
    stmt_insert = text(f"""
        INSERT INTO {SCHEMA}.{INVALID_TABLE} (source_table, record_pk, raw_payload, error_message)
        VALUES (:source_table, :record_pk, :raw_payload, :error_message)
    """)
    conn.execute(stmt_insert, insert_rows)

    # 3. Perform DELETE from Source Table
    # Constructing the WHERE clause dynamically based on PK type
    if isinstance(pk_def, list):
        # Composite Key Logic: WHERE (col1, col2) IN ((v1, v2), (v3, v4))
        # Postgres supports tuple comparison syntax
        pk_cols = ", ".join(pk_def)
        
        # We need to pass parameters safely. 
        # For simplicity in bulk deletion, we will construct a value string.
        # Note: In strict production, use bindparams, but for auditing logic this is acceptable if internal.
        values_list = []
        for val_tuple in pks_to_delete:
            # quote strings, leave numbers
            sanitized = []
            for v in val_tuple:
                if isinstance(v, str):
                    sanitized.append(f"'{v}'")
                else:
                    sanitized.append(str(v))
            values_list.append(f"({', '.join(sanitized)})")
        
        values_str = ", ".join(values_list)
        delete_sql = f"DELETE FROM {SCHEMA}.{table_name} WHERE ({pk_cols}) IN ({values_str})"
        conn.execute(text(delete_sql))
        
    else:
        # Single Key Logic: WHERE id IN (v1, v2, v3)
        # Convert list to tuple for SQL adapter
        delete_sql = f"DELETE FROM {SCHEMA}.{table_name} WHERE {pk_def} IN :pks"
        conn.execute(text(delete_sql), {"pks": tuple(pks_to_delete)})

    logger.warning(f"   -> Quarantined (Moved) {len(invalid_batch)} records from {table_name}")

def validate_and_clean_table(engine, table_name, config):
    schema_model = config['schema']
    pk_def = config['pk']
    
    logger.info(f"--- Auditing {SCHEMA}.{table_name} ---")
    
    try:
        # We use a transaction so Insert+Delete happens atomically
        with engine.begin() as conn:
            # 1. Read Data
            result = conn.execute(text(f"SELECT * FROM {SCHEMA}.{table_name}"))
            columns = result.keys()
            
            invalid_batch = []
            row_count = 0
            
            for row in result:
                row_count += 1
                row_dict = dict(zip(columns, row))
                
                try:
                    # STRICT Validation
                    schema_model.model_validate(row_dict)
                except ValidationError as e:
                    # Collect invalid row
                    invalid_batch.append({
                        "data": row_dict,
                        "error": str(e)
                    })

            # 2. Process Invalid Records (if any)
            if invalid_batch:
                quarantine_records(conn, table_name, pk_def, invalid_batch)
                logger.error(f"{len(invalid_batch)} / {row_count} records failed and were moved to {INVALID_TABLE}.")
                return False
            else:
                logger.info(f"All {row_count} records passed.")
                return True

    except Exception as e:
        logger.critical(f"Database error auditing {table_name}: {e}")
        return False

def main():
    engine = get_engine()
    prepare_audit_table(engine)
    
    # Track overall status (we don't exit early, we try to clean all tables)
    any_failures = False
    
    for table_name, config in STAGING_CONFIG_MAP.items():
        success = validate_and_clean_table(engine, table_name, config)
        if not success:
            any_failures = True

    if any_failures:
        logger.warning("\n Pipeline finished with warnings. Bad data was quarantined.")
        # We exit 0 because we handled the error gracefully (the bad data is gone from staging).
        # Exit 1 if you want to stop downstream steps.
        exit(0) 
    else:
        logger.info("\nStaging Data is 100% Clean.")
        exit(0)

if __name__ == "__main__":
    main()