from database.connection import get_engine
from sqlalchemy import text

engine = get_engine()
with engine.connect() as conn:
    result = conn.execute(text("""
        SELECT table_schema, table_name 
        FROM information_schema.tables 
        WHERE table_schema IN ('raw', 'invalid') 
        ORDER BY table_schema, table_name
    """))
    
    print("Tables in raw and invalid schemas:")
    for row in result:
        print(f"  {row[0]}.{row[1]}")
