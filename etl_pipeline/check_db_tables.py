"""Check which tables exist in the database."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from database.connection import get_engine
from sqlalchemy import text

def check_tables():
    engine = get_engine()
    with engine.connect() as conn:
        # Check raw schema tables
        result = conn.execute(text("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'raw'
            ORDER BY table_name
        """))
        raw_tables = [row[0] for row in result]
        
        # Check invalid schema tables
        result = conn.execute(text("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'invalid'
            ORDER BY table_name
        """))
        invalid_tables = [row[0] for row in result]
        
        print("=" * 60)
        print("RAW SCHEMA TABLES:")
        print("=" * 60)
        if raw_tables:
            for table in raw_tables:
                print(f" raw.{table}")
        else:
            print("  (no tables found)")
        
        print("\n" + "=" * 60)
        print("INVALID SCHEMA TABLES:")
        print("=" * 60)
        if invalid_tables:
            for table in invalid_tables:
                print(f" invalid.{table}")
        else:
            print("  (no tables found)")
        
        print("\n" + "=" * 60)
        print("MISSING REQUIRED TABLES:")
        print("=" * 60)
        
        required_raw = ['loaded_files', 'customers', 'products', 'sellers', 
                       'orders', 'order_items', 'order_payments', 'order_reviews']
        required_invalid = ['audit_log', 'validation_failures']
        
        missing = []
        for table in required_raw:
            if table not in raw_tables:
                missing.append(f"raw.{table}")
        
        for table in required_invalid:
            if table not in invalid_tables:
                missing.append(f"invalid.{table}")
        
        if missing:
            for table in missing:
                print(f"  {table}")
        else:
            print("  (all required tables exist)")

if __name__ == "__main__":
    check_tables()
