"""
Utilities for data extraction: validation, metadata, file operations.
"""
import json
import hashlib
from pathlib import Path
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional, Tuple
import logging
from pydantic import ValidationError
from validation.schemas import SCHEMA_MAP

logger = logging.getLogger(__name__)


def get_safe_filename(endpoint_name: str) -> str:
    """Convert endpoint name to safe filename."""
    return endpoint_name.strip("/").replace("/", "_")


def compute_data_hash(data: List[Dict]) -> str:
    """Compute MD5 hash of data for change detection."""
    data_str = json.dumps(data, sort_keys=True)
    return hashlib.md5(data_str.encode()).hexdigest()


def validate_schema(data: List[Dict], endpoint_name: str) -> Tuple[List[Dict], List[Dict]]:
    """
    Validate data against Pydantic schema.
    
    Returns:
        Tuple of (valid_records, invalid_records)
    """
    schema_key = get_safe_filename(endpoint_name)
    schema_class = SCHEMA_MAP.get(schema_key)
    
    if not schema_class:
        logger.warning(f"No schema for {endpoint_name}, skipping validation")
        return data, []
    
    valid_records = []
    invalid_records = []
    
    for idx, record in enumerate(data):
        try:
            schema_class(**record)
            valid_records.append(record)
        except ValidationError as e:
            logger.error(f"Validation failed for {endpoint_name} record {idx}")
            invalid_records.append({
                'record_index': idx,
                'record_data': record,
                'validation_errors': e.errors(),
                'error_message': str(e)
            })
    
    if invalid_records:
        logger.warning(f"{len(invalid_records)} invalid records out of {len(data)}")
    
    return valid_records, invalid_records


def save_json_file(filepath: str, data: Any):
    """Save data to JSON file."""
    Path(filepath).parent.mkdir(parents=True, exist_ok=True)
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False, default=str)


def load_json_file(filepath: str) -> Optional[Dict]:
    """Load data from JSON file."""
    path = Path(filepath)
    if not path.exists():
        return None
    
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        logger.warning(f"Failed to load {filepath}: {e}")
        return None


def save_extraction_data(
    endpoint_name: str,
    data: List[Dict],
    directory: str = "data/raw",
    timestamp: Optional[str] = None
) -> str:
    """Save extracted data with metadata."""
    safe_filename = get_safe_filename(endpoint_name)
    
    if timestamp is None:
        timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
    
    filepath = f"{directory}/{safe_filename}_{timestamp}.json"
    
    output_data = {
        'endpoint': endpoint_name,
        'extraction_timestamp': datetime.now(timezone.utc).isoformat(),
        'record_count': len(data),
        'data': data
    }
    
    save_json_file(filepath, output_data)
    logger.info(f"   [SAVED] {len(data)} records to {filepath}")
    return filepath


def save_invalid_records(
    endpoint_name: str,
    invalid_records: List[Dict],
    directory: str = "data/raw/invalid"
):
    """Save invalid records for analysis."""
    if not invalid_records:
        return
    
    safe_filename = get_safe_filename(endpoint_name)
    timestamp = datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
    filepath = f"{directory}/{safe_filename}_invalid_{timestamp}.json"
    
    save_json_file(filepath, {
        'endpoint': endpoint_name,
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'invalid_count': len(invalid_records),
        'invalid_records': invalid_records
    })
    
    logger.warning(f"   [INVALID] Saved {len(invalid_records)} invalid records to {filepath}")
