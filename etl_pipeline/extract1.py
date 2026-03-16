"""
Data extraction script with atomic writes, progress tracking, and error resilience.
"""
import os
import sys
import json
import logging
import tempfile
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field, asdict
from dotenv import load_dotenv
from client1 import EcomAPIClient, APIError, AuthenticationError

# Configuration - can be overridden via environment variables
BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000/api/v1")
OUTPUT_DIR = Path(os.getenv("RAW_DATA_PATH", "data/raw"))
PAGE_LIMIT = int(os.getenv("PAGE_LIMIT", "100"))

ENDPOINTS = [
    "products", "customers", "sellers",
    "orders", "orders/reviews/", "orders/payments/", "orders/items/"
]

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(name)s - %(message)s'
)
logger = logging.getLogger(__name__)


@dataclass
class ExtractionResult:
    """Result of a single endpoint extraction."""
    endpoint: str
    status: str  # success, failed, skipped
    record_count: int = 0
    filepath: Optional[str] = None
    error: Optional[str] = None
    duration_seconds: float = 0.0
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


def get_output_filename(endpoint: str) -> Path:
    """Generate output filename for an endpoint."""
    safe_name = endpoint.strip('/').replace('/', '_')
    return OUTPUT_DIR / f"{safe_name}.json"


def atomic_write_json(filepath: Path, data: Dict[str, Any]) -> None:
    """
    Write JSON atomically using temp file + rename.
    Prevents corrupted files on crash/interrupt.
    """
    filepath.parent.mkdir(parents=True, exist_ok=True)
    
    # Write to temp file first
    temp_fd, temp_path = tempfile.mkstemp(
        suffix='.json',
        prefix=filepath.stem + '_',
        dir=filepath.parent
    )
    
    try:
        with os.fdopen(temp_fd, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        # Atomic rename
        shutil.move(temp_path, filepath)
        
    except Exception:
        # Clean up temp file on error
        if os.path.exists(temp_path):
            os.unlink(temp_path)
        raise


def stream_to_file(
    client: EcomAPIClient,
    endpoint: str,
    limit: int = PAGE_LIMIT
) -> ExtractionResult:
    """
    Extract data from endpoint and write to file atomically.
    
    Features:
    - Atomic writes (no corrupted files on failure)
    - Progress tracking
    - Metadata included in output
    """
    import time
    start_time = time.time()
    filepath = get_output_filename(endpoint)
    
    logger.info(f"Extracting {endpoint} -> {filepath}")
    
    all_records: List[Dict[str, Any]] = []
    
    try:
        for batch in client.stream_paginated_data(endpoint, limit=limit):
            if not batch:
                continue
            
            all_records.extend(batch)
            print(f"   -> Fetched {len(all_records)} records...", end='\r', flush=True)
        
        print()  # New line after progress
        
        # Prepare output with metadata
        output_data = {
            "data": all_records,
            "metadata": {
                "endpoint": endpoint,
                "count": len(all_records),
                "extracted_at": datetime.now(timezone.utc).isoformat(),
                "source": BASE_URL
            }
        }
        
        # Atomic write
        atomic_write_json(filepath, output_data)
        
        duration = time.time() - start_time
        logger.info(f"   -> Done: {len(all_records)} records in {duration:.2f}s")
        
        return ExtractionResult(
            endpoint=endpoint,
            status="success",
            record_count=len(all_records),
            filepath=str(filepath),
            duration_seconds=duration
        )
        
    except AuthenticationError as e:
        logger.error(f"Authentication failed for {endpoint}: {e}")
        return ExtractionResult(
            endpoint=endpoint,
            status="failed",
            error=f"Authentication error: {e}",
            duration_seconds=time.time() - start_time
        )
        
    except APIError as e:
        logger.error(f"API error for {endpoint}: {e}")
        return ExtractionResult(
            endpoint=endpoint,
            status="failed",
            error=str(e),
            duration_seconds=time.time() - start_time
        )
        
    except Exception as e:
        logger.exception(f"Unexpected error extracting {endpoint}")
        return ExtractionResult(
            endpoint=endpoint,
            status="failed",
            error=f"Unexpected error: {e}",
            duration_seconds=time.time() - start_time
        )


def save_extraction_summary(results: List[ExtractionResult]) -> None:
    """Save extraction run summary for auditing."""
    summary_path = OUTPUT_DIR / "extraction_summary.json"
    
    summary = {
        "run_timestamp": datetime.now(timezone.utc).isoformat(),
        "total_endpoints": len(results),
        "successful": sum(1 for r in results if r.status == "success"),
        "failed": sum(1 for r in results if r.status == "failed"),
        "total_records": sum(r.record_count for r in results),
        "results": [asdict(r) for r in results]
    }
    
    atomic_write_json(summary_path, summary)
    logger.info(f"Extraction summary saved to {summary_path}")


def main() -> int:
    """Main extraction entry point. Returns exit code."""
    load_dotenv()
    
    username = os.getenv("USER_NAME")
    password = os.getenv("PASSWORD")
    
    if not username or not password:
        logger.error("Missing USER_NAME or PASSWORD in environment/.env file")
        return 1
    
    # Create output directory
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    
    # Initialize client with configurable settings
    try:
        client = EcomAPIClient(
            base_url=BASE_URL,
            username=username,
            password=password,
            max_retries=3,
            backoff_factor=1.0,
            timeout=30
        )
    except AuthenticationError as e:
        logger.critical(f"Failed to initialize client: {e}")
        return 1
    
    # Extract all endpoints and collect results
    results: List[ExtractionResult] = []
    
    for endpoint in ENDPOINTS:
        result = stream_to_file(client, endpoint, limit=PAGE_LIMIT)
        results.append(result)
    
    # Save summary
    save_extraction_summary(results)
    
    # Report final status
    success_count = sum(1 for r in results if r.status == "success")
    failed_count = sum(1 for r in results if r.status == "failed")
    
    logger.info(f"\n{'='*50}")
    logger.info(f"Extraction complete: {success_count} success, {failed_count} failed")
    logger.info(f"{'='*50}")
    
    # Return non-zero exit code if any failures
    return 1 if failed_count > 0 else 0


if __name__ == "__main__":
    sys.exit(main())