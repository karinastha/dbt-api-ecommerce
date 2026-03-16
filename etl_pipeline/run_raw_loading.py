"""
Main script to load raw data into PostgreSQL.
"""
import logging
from database.connection import create_all_schemas
from database.raw_loader import RawDataLoader

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('database_loading.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


def main():
    """Main function to load raw data."""
    try:
        logger.info("="*70)
        logger.info("Starting Raw Data Loading")
        logger.info("="*70)
        
        # Run migrations first
        logger.info("Running database migrations...")
        from database.run_migrations import run_migrations
        run_migrations()
        
        # Dispose the engine to ensure fresh connections see the new schema
        logger.info("Refreshing database connections...")
        from database.connection import get_engine
        engine = get_engine()
        engine.dispose()
        
        # Initialize loader
        loader = RawDataLoader()
        
        # Load all files
        logger.info("Loading JSON files...")
        results = loader.load_all_files(data_dir="data/raw", force=False)
        
        # Print summary
        logger.info(f"\n{'='*70}")
        logger.info("Loading Summary:")
        logger.info(f"  Total Files: {results['summary']['total']}")
        logger.info(f"  [OK] Loaded: {results['summary']['loaded']}")
        logger.info(f"  [SKIP] Skipped: {results['summary']['skipped']}")
        logger.info(f"  [FAIL] Failed: {results['summary']['failed']}")
        logger.info(f"{'='*70}")
        
    except Exception as e:
        logger.critical(f"Critical Error: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    main()
