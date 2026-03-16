"""
Verify database tables and data counts.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from database.connection import get_engine
from sqlalchemy import text

def check_tables():
    """Check all tables and their record counts."""
    engine = get_engine()
    
    print("=" * 70)
    print("DATABASE VERIFICATION")
    print("=" * 70)
    
    # Check raw tables
    print("\nRAW LAYER:")
    print("-" * 70)
    raw_tables = ['products', 'customers', 'sellers', 'orders', 'orders_items', 'orders_payments', 'orders_reviews']
    
    with engine.connect() as conn:
        for table in raw_tables:
            try:
                result = conn.execute(text(f"SELECT COUNT(*) FROM raw.{table}"))
                count = result.scalar()
                print(f"  raw.{table:<20} {count:>10} records")
            except Exception as e:
                print(f"  raw.{table:<20} ERROR: {e}")
    
    # Check staging tables
    print("\nSTAGING LAYER:")
    print("-" * 70)
    staging_tables = ['products', 'customers', 'sellers', 'orders', 'orders_items', 'orders_payments', 'orders_reviews']
    
    with engine.connect() as conn:
        for table in staging_tables:
            try:
                result = conn.execute(text(f"SELECT COUNT(*) FROM staging.{table}"))
                count = result.scalar()
                print(f"  staging.{table:<20} {count:>10} records")
            except Exception as e:
                print(f"  staging.{table:<20} ERROR: {e}")
    
    # Check invalid records
    print("\nINVALID RECORDS:")
    print("-" * 70)
    with engine.connect() as conn:
        try:
            result = conn.execute(text("SELECT COUNT(*) FROM invalid.validation_failures"))
            count = result.scalar()
            print(f"  invalid.validation_failures  {count:>10} records")
            
            # Show breakdown by source
            result = conn.execute(text("""
                SELECT source_table, COUNT(*) as count
                FROM invalid.validation_failures
                GROUP BY source_table
                ORDER BY count DESC
            """))
            for row in result:
                print(f"    - {row[0]:<30} {row[1]:>10} records")
        except Exception as e:
            print(f"  ERROR: {e}")
    
    print("=" * 70)

if __name__ == "__main__":
    check_tables()
