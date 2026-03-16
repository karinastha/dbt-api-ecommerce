"""
Metadata management for tracking extraction history.
"""
import logging
from datetime import datetime, timezone
from typing import Dict, Any
from extraction.utils import get_safe_filename, save_json_file, load_json_file

logger = logging.getLogger(__name__)


class MetadataManager:
    """Manages extraction metadata for idempotency."""
    
    def __init__(self, directory: str = "data/raw"):
        self.directory = directory
    
    def _get_metadata_path(self, endpoint_name: str) -> str:
        """Get path to metadata file."""
        safe_name = get_safe_filename(endpoint_name)
        return f"{self.directory}/{safe_name}_metadata.json"
    
    def load(self, endpoint_name: str) -> Dict[str, Any]:
        """Load metadata for endpoint."""
        metadata_path = self._get_metadata_path(endpoint_name)
        metadata = load_json_file(metadata_path)
        
        if metadata:
            return metadata
        
        return {
            'endpoint': endpoint_name,
            'last_extraction': None,
            'last_hash': None,
            'last_record_count': 0,
            'extraction_history': []
        }
    
    def save(self, endpoint_name: str, metadata: Dict[str, Any]):
        """Save metadata for endpoint."""
        metadata_path = self._get_metadata_path(endpoint_name)
        save_json_file(metadata_path, metadata)
    
    def update(
        self,
        endpoint_name: str,
        record_count: int,
        invalid_count: int,
        data_hash: str,
        filepath: str
    ):
        """Update metadata after extraction."""
        metadata = self.load(endpoint_name)
        
        extraction_info = {
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'record_count': record_count,
            'invalid_count': invalid_count,
            'data_hash': data_hash,
            'file': filepath
        }
        
        metadata['last_extraction'] = datetime.now(timezone.utc).isoformat()
        metadata['last_hash'] = data_hash
        metadata['last_record_count'] = record_count
        metadata['extraction_history'].append(extraction_info)
        
        # Keep only last 10 extractions
        metadata['extraction_history'] = metadata['extraction_history'][-10:]
        
        self.save(endpoint_name, metadata)
    
    def should_skip(self, endpoint_name: str, force: bool = False) -> tuple[bool, str]:
        """
        Check if extraction should be skipped.
        
        Returns:
            Tuple of (should_skip, reason)
        """
        if force:
            return False, ""
        
        metadata = self.load(endpoint_name)
        
        if not metadata.get('last_extraction'):
            return False, ""
        
        # Parse the stored datetime and make it timezone-aware if needed
        last_extraction_str = metadata['last_extraction']
        last_extraction = datetime.fromisoformat(last_extraction_str)
        
        # If the stored datetime is naive, make it UTC-aware
        if last_extraction.tzinfo is None:
            last_extraction = last_extraction.replace(tzinfo=timezone.utc)
        
        time_since_last = datetime.now(timezone.utc) - last_extraction
        
        # Skip if extracted within last hour
        if time_since_last.total_seconds() < 3600:
            minutes_ago = int(time_since_last.total_seconds() / 60)
            return True, f"extracted {minutes_ago} minutes ago"
        
        return False, ""
    
    def data_unchanged(self, endpoint_name: str, data_hash: str) -> bool:
        """Check if data has changed since last extraction."""
        metadata = self.load(endpoint_name)
        return metadata.get('last_hash') == data_hash
