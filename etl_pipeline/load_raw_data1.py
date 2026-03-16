# import json
# import os
# import logging
# import io
# import csv
# from dotenv import load_dotenv
# from sqlalchemy import create_engine, text, inspect

# logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(message)s')
# logger = logging.getLogger(__name__)

# load_dotenv()
# DB_USER = os.getenv("DB_USER")
# DB_PASSWORD = os.getenv("DB_PASSWORD")
# DB_HOST = os.getenv("DB_HOST")
# DB_PORT = os.getenv("DB_PORT")
# DB_NAME = os.getenv("DB_NAME")
# SCHEMA = "raw"

# FILES_MAP = {
#     'customers.json': 'customers',
#     'orders.json': 'orders',
#     'products.json': 'products',
#     'sellers.json': 'sellers',
#     'orders_items.json': 'order_items',       
#     'orders_payments.json': 'order_payments', 
#     'orders_reviews.json': 'order_reviews' 
# }

# def get_engine():
#     url = f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
#     return create_engine(url)

# def prepare_raw_table(engine, table_name):
#     """
#     1. If exists & correct schema -> TRUNCATE (Preserves Views)
#     2. If exists & wrong schema -> DROP CASCADE & CREATE
#     3. If not exists -> CREATE
#     """
#     inspector = inspect(engine)
#     # 1. Check if table exists
#     if inspector.has_table(table_name, schema=SCHEMA):
#         # Get existing columns
#         columns = [col['name'] for col in inspector.get_columns(table_name, schema=SCHEMA)]
        
#         # 2. Validate Schema (Must have 'data' column)
#         if 'data' in columns:
#             logger.info(f"-> Table {SCHEMA}.{table_name} exists. Truncating...")
#             with engine.begin() as conn:
#                 conn.execute(text(f"TRUNCATE TABLE {SCHEMA}.{table_name}"))
#             return
#         else:
#             logger.warning(f"   -> Table {SCHEMA}.{table_name} has wrong schema. Dropping...")
#             with engine.begin() as conn:
#                 # We must CASCADE to remove views dependent on the old wrong schema
#                 conn.execute(text(f"DROP TABLE {SCHEMA}.{table_name} CASCADE"))

#     # 3. Create Table (If not exists or was dropped)
#     logger.info(f"Creating table {SCHEMA}.{table_name}...")
#     create_ddl = f"""
#     CREATE TABLE {SCHEMA}.{table_name} (
#         id SERIAL PRIMARY KEY,
#         data JSONB,
#         _loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
#     );
#     """
#     with engine.begin() as conn:
#         conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}"))
#         conn.execute(text(create_ddl))

# def load_file_to_table_bulk(engine, filepath, table_name):
#     try:
#         with open(filepath, 'r', encoding='utf-8') as f:
#             content = json.load(f)

#         # Handle API response wrapper
#         if isinstance(content, dict) and "data" in content:
#             records = content["data"]
#             print(records[0:3])
#         elif isinstance(content, list):
#             records = content
#             print(records[:3])
#         else:
#             logger.warning(f"Skipping {table_name}: Unexpected format.")
#             return

#         if not records:
#             logger.info(f"Skipping {table_name}: Empty.")
#             return

#         logger.info(f"Processing {len(records)} records for {SCHEMA}.{table_name}...")
#         prepare_raw_table(engine, table_name)
#         # Prepare In-Memory CSV Buffer
#         output = io.StringIO()
#         csv_writer = csv.writer(output, delimiter='\t', quotechar='"', quoting=csv.QUOTE_MINIMAL)

#         for record in records:
#             # Write single column: JSON string
#             csv_writer.writerow([json.dumps(record)])

#         output.seek(0)

#         # Execute High-Performance COPY
#         raw_conn = engine.raw_connection()
#         try:
#             cursor = raw_conn.cursor()
#             sql = f"COPY {SCHEMA}.{table_name} (data) FROM STDIN WITH (FORMAT CSV, DELIMITER '\t', QUOTE '\"')"
#             cursor.copy_expert(sql, output)
#             raw_conn.commit()
#             logger.info(f"   -> Loaded {len(records)} rows successfully.")
            
#         except Exception as db_err:
#             raw_conn.rollback()
#             raise db_err
#         finally:
#             cursor.close()
#             raw_conn.close()

#     except Exception as e:
#         logger.error(f"Failed to load {table_name}: {e}")

# def main():
#     engine = get_engine()
#     base_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'raw')
#     base_dir = os.path.normpath(base_dir)
    
#     logger.info(f"Starting Smart Bulk Load from {base_dir}")
    
#     for filename, table_name in FILES_MAP.items():
#         file_path = os.path.join(base_dir, filename)
#         if os.path.exists(file_path):
#             load_file_to_table_bulk(engine, file_path, table_name)
#         else:
#             logger.warning(f"File not found: {filename}")

# if __name__ == "__main__":
#     main()