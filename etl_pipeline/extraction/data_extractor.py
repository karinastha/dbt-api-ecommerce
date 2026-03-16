"""
Data extractor with idempotency, validation, pagination, and retry logic.
"""
import time
import logging
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
from core.client import APIClient
from extraction.metadata_manager import MetadataManager
from extraction.utils import (
    compute_data_hash,
    validate_schema,
    save_extraction_data,
    save_invalid_records
)
from core.exceptions import APIResponseError

logger = logging.getLogger(__name__)


class DataExtractor:
    """Extracts data from API with validation, pagination, and retry logic."""
    
    def __init__(self, client: APIClient, max_retries: int = 3):
        self.client = client
        self.max_retries = max_retries
        self.metadata_manager = MetadataManager()

        logger.info("DATA EXTRACTOR INITIALIZED")
    
    def extract_endpoint(
        self,
        endpoint: str,
        force: bool = False,
        params: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Extract data from a single endpoint (handling pagination).
        
        Args:
            endpoint: Endpoint to extract
            force: Force extraction even if recently extracted
            params: Optional query parameters (e.g., page_size)
        
        Returns:
            Dictionary with extraction results
        """
        logger.info(f"\n[+] Extracting: {endpoint}...")

        # return {'status': 'skipped'}
        
        # Check if we should skip
        breakpoint()
        should_skip, reason = self.metadata_manager.should_skip(endpoint, force)
        if should_skip:
            logger.info(f"   [SKIP] Skipping: {reason}")
            return {'endpoint': endpoint, 'status': 'skipped', 'reason': reason}
        
        # Retry logic for the entire extraction process
        for attempt in range(1, self.max_retries + 1):
            try:
                result = self._attempt_extraction(endpoint, force, params)
                if result['status'] in ['success', 'unchanged']:
                    return result
                
                # Retry on failure
                if attempt < self.max_retries:
                    wait_time = 2 ** attempt
                    logger.info(f"   [RETRY] Retrying in {wait_time}s (attempt {attempt}/{self.max_retries})...")
                    time.sleep(wait_time)
                    
            except APIResponseError as e:
                logger.error(f"   [ERROR] API Error: {e}")
                if attempt < self.max_retries:
                    wait_time = 2 ** attempt
                    logger.info(f"   [RETRY] Retrying in {wait_time}s...")
                    time.sleep(wait_time)
                else:
                    return {'endpoint': endpoint, 'status': 'failed', 'error': str(e)}
            except Exception as e:
                logger.error(f"   [ERROR] Unexpected error: {e}")
                return {'endpoint': endpoint, 'status': 'failed', 'error': str(e)}
        
        return {'endpoint': endpoint, 'status': 'failed', 'error': 'Max retries exceeded'}
    
    def _attempt_extraction(self, endpoint: str, force: bool, params: Optional[Dict] = None) -> Dict[str, Any]:
        """Single extraction attempt with pagination."""
        
        # Fetch all pages
        data = self._fetch_all_pages(endpoint, params)
        
        if not data and not force:
            logger.warning("   [WARN] No data retrieved.")
        
        # Check if data changed
        data_hash = compute_data_hash(data)
        if not force and self.metadata_manager.data_unchanged(endpoint, data_hash):
            logger.info(f"   [SAME] Data unchanged ({len(data)} records)")
            return {'endpoint': endpoint, 'status': 'unchanged', 'record_count': len(data)}
        
        # Validate schema
        valid_records, invalid_records = validate_schema(data, endpoint)
        
        # Save data
        timestamp = datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
        filepath = save_extraction_data(endpoint, valid_records, timestamp=timestamp)
        
        if invalid_records:
            save_invalid_records(endpoint, invalid_records)
        
        # Update metadata
        self.metadata_manager.update(
            endpoint,
            len(valid_records),
            len(invalid_records),
            data_hash,
            filepath
        )
        
        logger.info(f"   [OK] Success: {len(valid_records)} valid, {len(invalid_records)} invalid")
        
        return {
            'endpoint': endpoint,
            'status': 'success',
            'record_count': len(valid_records),
            'invalid_count': len(invalid_records),
            'filepath': filepath
        }

    def _fetch_all_pages(self, endpoint: str, base_params: Optional[Dict] = None) -> List[Dict]:
        """
        Iterates through API pages and aggregates results.
        """
        all_records = []
        page = 1
        params = base_params.copy() if base_params else {}
        
        while True:
            params['page'] = page
            
            # Request data
            response = self.client.fetch_data(endpoint, params=params)
            
            if response.status_code != 200:
                raise APIResponseError(f"HTTP {response.status_code} at page {page}")
            
            json_data = response.json()
            records = self._extract_data_array(json_data)
            
            if not records:
                break
                
            all_records.extend(records)
            logger.debug(f"   ...fetched page {page} ({len(records)} records)")
            
            # Pagination Logic:
            # 1. Check for explicit 'next' link (Django REST / generic HATEOAS)
            # 2. Or check if we received fewer records than requested (end of list)
            
            has_next_link = isinstance(json_data, dict) and json_data.get('next')
            page_size = params.get('page_size', 50) # Default expectation
            
            if not has_next_link and len(records) < page_size:
                # Likely the last page if we got fewer records than the limit
                break
            
            # Prepare next iteration
            page += 1
            # Small sleep to be polite to the API
            time.sleep(0.1)

        logger.info(f"   [FETCH] Retrieved {len(all_records)} total records across {page} pages")
        return all_records
    
    def _extract_data_array(self, json_data: Any) -> list:
        """Extract data array from response."""
        if isinstance(json_data, dict):
            # Handle standard 'results' or 'data' keys common in paginated APIs
            if 'results' in json_data:
                return json_data['results']
            elif 'data' in json_data:
                return json_data['data']
            return [json_data]
        elif isinstance(json_data, list):
            return json_data
        else:
            return [json_data]