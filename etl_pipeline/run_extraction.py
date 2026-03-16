"""
Main extraction script - orchestrates the extraction process.
Clean, simple entry point using modular components.
"""
import os
import logging
from datetime import datetime, timezone
from dotenv import load_dotenv
from core.client import APIClient
from extraction.data_extractor import DataExtractor
from extraction.utils import save_json_file

# API Configuration
BASE_URL = "http://localhost:8000/api/v1"
PAGE_SIZE = 100  # Number of records per page request
ENDPOINTS = [
    "products",
    "customers",
    "sellers",
    "orders",
    "orders/reviews/",
    "orders/payments/",
    "orders/items/"
]

# Configure Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('extraction.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


def load_credentials() -> tuple:
    """Load API credentials from environment."""
    load_dotenv()
    username = os.getenv("USER_NAME")
    password = os.getenv("PASSWORD")
    
    if not username or not password:
        raise ValueError("USER_NAME and PASSWORD must be set in .env file")
    
    return username, password


def print_summary(results: dict):
    """Print extraction summary."""
    summary = results['summary']
    
    logger.info(f"\n{'='*70}")
    logger.info("Extraction Summary:")
    logger.info(f"  Total Endpoints: {summary['total']}")
    logger.info(f"  [OK] Successful: {summary['successful']}")
    logger.info(f"  [FAIL] Failed: {summary['failed']}")
    logger.info(f"  [SKIP] Skipped: {summary['skipped']}")
    logger.info(f"  [SAME] Unchanged: {summary['unchanged']}")
    logger.info(f"{'='*70}")


def main():
    """Main extraction function."""
    try:
        # Initialize
        username, password = load_credentials()
        client = APIClient(BASE_URL, username, password)
        extractor = DataExtractor(client)
        
        logger.info(f"{'='*70}")
        logger.info(f"Starting Extraction from {BASE_URL}")
        logger.info(f"Batch Size: {PAGE_SIZE} records per request")
        logger.info(f"{'='*70}")
        
        # Track results
        results = {
            'start_time': datetime.now(timezone.utc).isoformat(),
            'endpoints': {},
            'summary': {'total': len(ENDPOINTS), 'successful': 0, 'failed': 0, 'skipped': 0, 'unchanged': 0}
        }
        
        # Extract from each endpoint
        for endpoint in ENDPOINTS:
            # Pass page_size params here
            result = extractor.extract_endpoint(
                endpoint, 
                force=False,
                params={'page_size': PAGE_SIZE}
            )
            print(result)
            results['endpoints'][endpoint] = result
            
            # Update summary
            status = result['status']
            results['summary'][status] = results['summary'].get(status, 0) + 1
        
        results['end_time'] = datetime.now(timezone.utc).isoformat()

        print(results)
        
        # Save summary
        summary_file = f"data/raw/extraction_summary_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
        save_json_file(summary_file, results)
        
        # Print summary
        print_summary(results)
        
        # Save and print error log
        client.save_error_log('data/raw/error_log.json')
        error_summary = client.get_error_summary()
        
        if error_summary['total_errors'] > 0:
            logger.warning(f"\nTotal Errors Logged: {error_summary['total_errors']}")
            logger.warning(f"Error Breakdown: {error_summary['error_breakdown']}")
        
    except Exception as e:
        logger.critical(f"Critical Error: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    main()