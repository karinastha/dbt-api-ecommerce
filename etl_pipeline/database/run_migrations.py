"""
Script to run database migrations.
"""
import logging
from pathlib import Path
from sqlalchemy import text
from database.connection import get_engine

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def run_migrations():
    """Run all SQL migration scripts."""
    migrations_dir = Path(__file__).parent / "migrations"
    migration_files = sorted(migrations_dir.glob("*.sql"))
    
    if not migration_files:
        logger.warning("No migration files found")
        return
    
    engine = get_engine()
    
    for migration_file in migration_files:
        logger.info(f"Running migration: {migration_file.name}")
        
        with open(migration_file, 'r', encoding='utf-8') as f:
            sql_content = f.read()
        
        # Execute the entire migration file as a single transaction
        try:
            with engine.begin() as conn:  # begin() auto-commits on success, rolls back on error
                # Split by semicolon and execute each statement
                statements = [s.strip() for s in sql_content.split(';') if s.strip()]
                
                for idx, statement in enumerate(statements, 1):
                    try:
                        conn.execute(text(statement))
                        logger.debug(f"  Statement {idx}/{len(statements)} executed")
                    except Exception as e:
                        logger.error(f"Error executing statement {idx}/{len(statements)}: {e}")
                        logger.error(f"Statement: {statement[:200]}...")
                        raise
            
            logger.info(f"[OK] Migration {migration_file.name} completed successfully")
            
        except Exception as e:
            logger.error(f"[FAILED] Migration {migration_file.name} failed: {e}")
            raise
    
    logger.info("All migrations completed successfully")


if __name__ == "__main__":
    run_migrations()
