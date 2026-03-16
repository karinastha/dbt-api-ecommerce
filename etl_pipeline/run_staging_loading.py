"""
Run staging layer loading process.
This script loads data from raw JSONB tables to typed staging tables with Pydantic validation.
"""
import logging
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from database.staging_loader import StagingLoader

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('database_staging.log'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)


def main():
    """Main entry point for staging layer loading."""
    try:
        logger.info("=" * 70)
        logger.info("Starting Staging Layer Load Process")
        logger.info("=" * 70)
        
        # Run migrations first to ensure staging schema exists
        logger.info("Running database migrations...")
        from database.run_migrations import run_migrations
        run_migrations()
        
        # Refresh database connections
        logger.info("Refreshing database connections...")
        from database.connection import get_engine
        engine = get_engine()
        engine.dispose()
        
        # Initialize staging loader
        loader = StagingLoader()
        
        # Load all endpoints
        results = loader.load_all_endpoints()
        
        # Print summary
        logger.info("\n" + "=" * 70)
        logger.info("Staging Load Complete!")
        logger.info(f"Total Records Processed: {results['total_records']}")
        logger.info(f"Valid Records: {results['total_valid']}")
        logger.info(f"Invalid Records: {results['total_invalid']}")
        logger.info("=" * 70)
        
        # Print per-endpoint results
        logger.info("\nPer-Endpoint Results:")
        for endpoint_result in results['endpoints']:
            status = "✓" if endpoint_result.get('error') is None else "✗"
            logger.info(
                f"  {status} {endpoint_result['endpoint']}: "
                f"{endpoint_result['valid']}/{endpoint_result['total']} valid"
            )
        
        return 0
        
    except Exception as e:
        logger.error(f"Staging load failed: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
