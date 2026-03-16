"""
Centralized error logging for the ETL pipeline.
Tracks and categorizes all errors with detailed context.
"""
import json
import logging
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
from pathlib import Path

logger = logging.getLogger(__name__)


class ErrorLogger:
    """Centralized error logging with categorization and export."""
    
    def __init__(self):
        self.error_log: List[Dict[str, Any]] = []
    
    def log_error(
        self,
        error_type: str,
        message: str,
        details: Optional[Dict] = None
    ):
        """
        Log an error with categorization.
        
        Args:
            error_type: Type of error (auth_failure, api_4xx, etc.)
            message: Error message
            details: Additional error details
        """
        error_entry = {
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'error_type': error_type,
            'message': message,
            'details': details or {}
        }
        
        self.error_log.append(error_entry)
        
        # Log to file with appropriate level
        if error_type in ['auth_failure', 'token_refresh_failure', 'api_5xx']:
            logger.error(f"[{error_type.upper()}] {message} | {json.dumps(details)}")
        elif error_type == 'api_4xx':
            logger.warning(f"[{error_type.upper()}] {message} | {json.dumps(details)}")
        else:
            logger.info(f"[{error_type.upper()}] {message}")
    
    def get_summary(self) -> Dict[str, Any]:
        """Get error summary with breakdown by type."""
        error_types = {}
        for error in self.error_log:
            error_type = error['error_type']
            error_types[error_type] = error_types.get(error_type, 0) + 1
        
        return {
            'total_errors': len(self.error_log),
            'error_breakdown': error_types,
            'recent_errors': self.error_log[-10:]
        }
    
    def save_to_file(self, filepath: str = 'data/raw/error_log.json'):
        """Save error log to JSON file."""
        try:
            Path(filepath).parent.mkdir(parents=True, exist_ok=True)
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump({
                    'summary': self.get_summary(),
                    'all_errors': self.error_log
                }, f, indent=2)
            logger.info(f"Error log saved to {filepath}")
        except Exception as e:
            logger.error(f"Failed to save error log: {e}")
