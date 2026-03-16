import json
import os
import logging
import io
import csv
from datetime import datetime
from dotenv import load_dotenv
from sqlalchemy import create_engine, text, inspect
from pydantic import ValidationError

# Import schemas
from schemas.raw import (
    Customer, Order, Product, Seller, 
    OrderReview, OrderPayment, OrderItem, CONFIG_MAP
)

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

load_dotenv()

# Database Config
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT")
DB_NAME = os.getenv("DB_NAME")
SCHEMA = "raw"
INVALID_TABLE = "invalid_records"

def get_engine():
    url = f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
    return create_engine(url)

def prepare_tables(engine, target_table):
    """
    Prepares both the Target Table and the centralized Invalid Table.
    """
    inspector = inspect(engine)
    
    with engine.begin() as conn:
        conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}"))

    # 1. Setup Target Table (Truncate if exists, Create if not)
    if inspector.has_table(target_table, schema=SCHEMA):
        # Check if schema is correct (simple check)
        columns = [col['name'] for col in inspector.get_columns(target_table, schema=SCHEMA)]
        if 'data' in columns:
            with engine.begin() as conn:
                conn.execute(text(f"TRUNCATE TABLE {SCHEMA}.{target_table}"))
        else:
            with engine.begin() as conn:
                conn.execute(text(f"DROP TABLE {SCHEMA}.{target_table} CASCADE"))
                # Re-create below
    
    if not inspector.has_table(target_table, schema=SCHEMA):
        create_target_ddl = f"""
        CREATE TABLE {SCHEMA}.{target_table} (
            id SERIAL PRIMARY KEY,
            data JSONB,
            _loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
        with engine.begin() as conn:
            conn.execute(text(create_target_ddl))

    # 2. Setup Invalid Records Table (Centralized DLQ)
    # This table does NOT get truncated every run; we want history of errors.
    if not inspector.has_table(INVALID_TABLE, schema=SCHEMA):
        create_invalid_ddl = f"""
        CREATE TABLE {SCHEMA}.{INVALID_TABLE} (
            id SERIAL PRIMARY KEY,
            source_table TEXT,
            raw_payload JSONB,
            error_message TEXT,
            _loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
        with engine.begin() as conn:
            conn.execute(text(create_invalid_ddl))

def validate_and_split(records, schema_model):
    """
    Splits records into 'valid' and 'invalid' buckets.
    """
    valid_records = []
    invalid_records = []

    for record in records:
        try:
            # Strict Validation
            obj = schema_model(**record)
            valid_records.append(obj.model_dump(mode='json')) 
        except ValidationError as e:
            # Capture the failure
            invalid_entry = {
                "raw_payload": record,
                "error_message": str(e) # e.json() is also good but verbose
            }
            invalid_records.append(invalid_entry)
            
    return valid_records, invalid_records

def bulk_insert_csv(engine, table_name, records, columns):
    """
    Generic helper for COPY commands.
    columns: list of strings, e.g. ["data"] or ["source_table", "raw_payload", "error_message"]
    """
    if not records:
        return

    output = io.StringIO()
    csv_writer = csv.writer(output, delimiter='\t', quotechar='"', quoting=csv.QUOTE_MINIMAL)

    for row in records:
        # row must be a list matching 'columns' order
        # Ensure dicts/lists are dumped to JSON string for Postgres JSONB
        formatted_row = []
        for item in row:
            if isinstance(item, (dict, list)):
                formatted_row.append(json.dumps(item))
            else:
                formatted_row.append(item)
        csv_writer.writerow(formatted_row)

    output.seek(0)

    raw_conn = engine.raw_connection()
    try:
        cursor = raw_conn.cursor()
        cols_str = ",".join(columns)
        sql = f"COPY {SCHEMA}.{table_name} ({cols_str}) FROM STDIN WITH (FORMAT CSV, DELIMITER '\t', QUOTE '\"')"
        cursor.copy_expert(sql, output)
        raw_conn.commit()
    except Exception as e:
        raw_conn.rollback()
        raise e
    finally:
        cursor.close()
        raw_conn.close()

def load_file_to_table_bulk(engine, filepath, table_config):
    table_name = table_config['table']
    schema_model = table_config['schema']

    try:
        # 1. Read File
        raw_records = []
        with open(filepath, 'r', encoding='utf-8') as f:
            # Detect format (JSON vs JSONL)
            first_char = f.read(1)
            f.seek(0)
            
            if first_char in ['[', '{']:
                content = json.load(f)
                if isinstance(content, dict) and "data" in content:
                    raw_records = content["data"]
                elif isinstance(content, list):
                    raw_records = content
            else:
                for line in f:
                    if line.strip():
                        raw_records.append(json.loads(line))

        if not raw_records:
            logger.info(f"Skipping {table_name}: Empty.")
            return

        # 2. Prepare DB
        prepare_tables(engine, table_name)

        # 3. Validate and Split
        logger.info(f"Validating {len(raw_records)} records for {table_name}...")
        valid_batch, invalid_batch = validate_and_split(raw_records, schema_model)

        # 4. Load VALID Data
        if valid_batch:
            # Format for CSV writer: [[json_data], [json_data]]
            valid_rows = [[r] for r in valid_batch]
            bulk_insert_csv(engine, table_name, valid_rows, columns=["data"])
            logger.info(f"   -> Loaded {len(valid_batch)} VALID records to {SCHEMA}.{table_name}")

        # 5. Load INVALID Data
        if invalid_batch:
            # Format for CSV writer: [[source, payload, error], ...]
            invalid_rows = []
            for item in invalid_batch:
                invalid_rows.append([
                    table_name,             # source_table
                    item['raw_payload'],    # raw_payload
                    item['error_message']   # error_message
                ])
            
            bulk_insert_csv(engine, INVALID_TABLE, invalid_rows, columns=["source_table", "raw_payload", "error_message"])
            logger.warning(f"   -> Moved {len(invalid_batch)} INVALID records to {SCHEMA}.{INVALID_TABLE}")

    except Exception as e:
        logger.error(f"Critical Failure processing {table_name}: {e}")

def main():
    engine = get_engine()
    base_dir = os.path.join(os.getcwd(), 'data', 'raw')
    
    logger.info("--- Starting Quality-Controlled Ingestion ---")
    
    # Needs to match the keys in your schemas.py CONFIG_MAP
    # Ensure schemas.py exports CONFIG_MAP
    for filename, config in CONFIG_MAP.items():
        file_path = os.path.join(base_dir, filename)
        
        # Check JSON or JSONL
        if not os.path.exists(file_path):
            file_path += 'l' 
            
        if os.path.exists(file_path):
            load_file_to_table_bulk(engine, file_path, config)
        else:
            logger.warning(f"File missing: {filename}")

if __name__ == "__main__":
    main()