"""
Simplified Raw Data Loader: JSON files → PostgreSQL raw schema (JSONB-only).
Validates with Pydantic BEFORE loading, segregates invalid data.
"""
import json
import logging
from pathlib import Path
from typing import List, Dict, Any
from datetime import datetime, timezone
from sqlalchemy import text
from pydantic import ValidationError

from database.connection import get_engine
from validation.schemas import SCHEMA_MAP

logger = logging.getLogger(__name__)


class RawDataLoader:
    """Loads JSON files into PostgreSQL raw schema with JSONB-only storage."""
    
    def __init__(self):
        self.engine = get_engine()
        self.loaded_files_table = 'raw.loaded_files'
    
    def _is_file_loaded(self, file_path: str) -> bool:
        """Check if file has already been loaded."""
        query = text("SELECT COUNT(*) FROM raw.loaded_files WHERE file_path = :file_path")
        with self.engine.connect() as conn:
            result = conn.execute(query, {"file_path": file_path})
            count = result.scalar()
        return count > 0
    
    def _mark_file_loaded(self, file_path: str, endpoint: str, record_count: int):
        """Mark file as loaded."""
        query = text("""
            INSERT INTO raw.loaded_files (file_path, endpoint, record_count)
            VALUES (:file_path, :endpoint, :record_count)
            ON CONFLICT (file_path) DO NOTHING
        """)
        with self.engine.connect() as conn:
            conn.execute(query, {
                "file_path": file_path,
                "endpoint": endpoint,
                "record_count": record_count
            })
            conn.commit()
    
    def _validate_records(
        self,
        records: List[Dict],
        endpoint: str
    ) -> tuple[List[Dict], List[Dict]]:
        """
        Validate records using Pydantic schema BEFORE loading to PostgreSQL.
        
        Returns:
            Tuple of (valid_records, invalid_records)
        """
        schema_key = endpoint.replace('/', '_').strip('_')
        schema_class = SCHEMA_MAP.get(schema_key)
        
        if not schema_class:
            logger.warning(f"No schema for {endpoint}, skipping validation")
            return records, []
        
        valid_records = []
        invalid_records = []
        
        for idx, record in enumerate(records):
            try:
                schema_class(**record)
                valid_records.append(record)
            except ValidationError as e:
                logger.warning(f"Validation failed for {endpoint} record {idx}")
                invalid_records.append({
                    'record_index': idx,
                    'record_data': record,
                    'validation_errors': e.errors(),
                    'error_message': str(e)
                })
        
        return valid_records, invalid_records
    
    def _store_invalid_records(self, endpoint: str, invalid_records: List[Dict]):
        """Store invalid records in invalid schema for analysis."""
        if not invalid_records:
            return
        
        insert_query = text("""
            INSERT INTO invalid.validation_failures (
                source_table, source_endpoint, record_data,
                failure_reason, failed_rule, validation_errors, ingestion_timestamp
            ) VALUES (
                :source_table, :source_endpoint, :record_data::jsonb,
                :failure_reason, :failed_rule, :validation_errors::jsonb, :ingestion_timestamp
            )
        """)
        
        with self.engine.connect() as conn:
            for invalid in invalid_records:
                conn.execute(insert_query, {
                    "source_table": f"raw.{endpoint}",
                    "source_endpoint": endpoint,
                    "record_data": json.dumps(invalid['record_data'], default=str),
                    "failure_reason": invalid['error_message'],
                    "failed_rule": "pydantic_validation",
                    "validation_errors": json.dumps(invalid['validation_errors'], default=str),
                    "ingestion_timestamp": datetime.now(timezone.utc)
                })
            conn.commit()
        
        logger.info(f"[INVALID] Stored {len(invalid_records)} invalid records for {endpoint}")
    
    def _log_audit(self, layer: str, model_name: str, rows_valid: int, rows_invalid: int, status: str = 'success'):
        """Log ETL run to audit table."""
        insert_query = text("""
            INSERT INTO invalid.audit_log (
                layer, model_name, rows_processed, rows_valid, rows_invalid, status
            ) VALUES (
                :layer, :model_name, :rows_processed, :rows_valid, :rows_invalid, :status
            )
        """)
        
        with self.engine.connect() as conn:
            conn.execute(insert_query, {
                "layer": layer,
                "model_name": model_name,
                "rows_processed": rows_valid + rows_invalid,
                "rows_valid": rows_valid,
                "rows_invalid": rows_invalid,
                "status": status
            })
            conn.commit()
    
    def load_file(self, file_path: str, endpoint: str, force: bool = False) -> Dict[str, Any]:
        """
        Load a single JSON file into raw schema using JSONB-only storage.
        
        Args:
            file_path: Path to JSON file
            endpoint: Endpoint name (determines table name)
            force: Force reload even if already loaded
        
        Returns:
            Dictionary with load results
        """
        file_path_str = str(file_path)
        
        # Check if already loaded
        if not force and self._is_file_loaded(file_path_str):
            logger.info(f"[SKIP] File already loaded: {file_path_str}")
            return {'status': 'skipped', 'reason': 'already_loaded'}
        
        # Read JSON file
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                # Handle NaN, Infinity, -Infinity by converting to None
                # This prevents invalid JSON values from causing database errors
                def parse_constant(value):
                    if value in ('NaN', 'Infinity', '-Infinity'):
                        return None
                    return value
                
                file_data = json.load(f, parse_constant=parse_constant)
            
            records = file_data.get('data', [])
            if not records:
                logger.warning(f"No data found in {file_path_str}")
                return {'status': 'skipped', 'reason': 'no_data'}
            
        except Exception as e:
            logger.error(f"Failed to read {file_path_str}: {e}")
            return {'status': 'failed', 'error': str(e)}
        
        # Validate records with Pydantic (BEFORE loading to PostgreSQL)
        valid_records, invalid_records = self._validate_records(records, endpoint)
        
        # Store invalid records immediately
        if invalid_records:
            self._store_invalid_records(endpoint, invalid_records)
            logger.warning(f"[INVALID] {len(invalid_records)} records failed validation")
        
        # Determine table name
        table_name = endpoint.replace('/', '_').strip('_')
        
        # SIMPLIFIED JSONB INSERT - No column mapping needed!
        # Use consistent parameter binding style
        insert_query = text(f"""
            INSERT INTO raw.{table_name} (data, source_file)
            VALUES (:data, :source_file)
        """)
        
        # Track records that fail JSON serialization (NaN, Infinity, etc.)
        json_invalid_records = []
        successfully_loaded = 0
        
        try:
            with self.engine.connect() as conn:
                for idx, record in enumerate(valid_records):
                    try:
                        # Use allow_nan=False to catch NaN/Infinity values
                        json_data = json.dumps(record, allow_nan=False)
                        conn.execute(insert_query, {
                            "data": json_data,
                            "source_file": file_path_str
                        })
                        successfully_loaded += 1
                    except (ValueError, TypeError) as e:
                        # Handle NaN/Infinity values or other JSON serialization errors
                        logger.warning(f"Record {idx} contains invalid JSON values (NaN/Infinity): {e}")
                        json_invalid_records.append({
                            'record_index': idx,
                            'record_data': record,
                            'validation_errors': [],
                            'error_message': f"Invalid JSON value: {str(e)}"
                        })
                conn.commit()
            
            # Store records that failed JSON serialization
            if json_invalid_records:
                self._store_invalid_records(endpoint, json_invalid_records)
                invalid_records.extend(json_invalid_records)
            
            # Mark file as loaded
            self._mark_file_loaded(file_path_str, endpoint, successfully_loaded)
            
            # Log to audit
            self._log_audit('raw', table_name, successfully_loaded, len(invalid_records))
            
            logger.info(f"[OK] Loaded {successfully_loaded} records from {file_path_str}")
            if json_invalid_records:
                logger.warning(f"[INVALID] {len(json_invalid_records)} records had invalid JSON values (NaN/Infinity)")
            
            return {
                'status': 'success',
                'records_loaded': successfully_loaded,
                'records_invalid': len(invalid_records),
                'file_path': file_path_str
            }
            
        except Exception as e:
            logger.error(f"Failed to load {file_path_str}: {e}")
            self._log_audit('raw', table_name, 0, len(invalid_records), status='failed')
            return {'status': 'failed', 'error': str(e)}
    
    def load_all_files(self, data_dir: str = "data/raw", force: bool = False) -> Dict[str, Any]:
        """
        Load all JSON files from data directory.
        
        Args:
            data_dir: Directory containing JSON files
            force: Force reload
        
        Returns:
            Dictionary with load results
        """
        data_path = Path(data_dir)
        
        results = {
            'start_time': datetime.now(timezone.utc).isoformat(),
            'files': {},
            'summary': {
                'total': 0,
                'loaded': 0,
                'skipped': 0,
                'failed': 0
            }
        }
        
        # Find all JSON files (excluding metadata and summary files)
        json_files = [
            f for f in data_path.rglob("*.json")
            if not f.name.startswith("_") 
            and not f.name.startswith("extraction_summary")
            and "metadata" not in f.name
            and "invalid" not in str(f)
        ]
        
        results['summary']['total'] = len(json_files)
        
        for json_file in json_files:
            # Determine endpoint from filename
            filename = json_file.stem
            # Remove timestamp suffix (format: name_YYYYMMDD_HHMMSS)
            parts = filename.split('_')
            if len(parts) >= 3 and parts[-2].isdigit() and parts[-1].isdigit():
                endpoint = '_'.join(parts[:-2])
            else:
                endpoint = filename
            
            result = self.load_file(json_file, endpoint, force)
            results['files'][str(json_file)] = result
            
            # Update summary
            status = result['status']
            if status == 'success':
                results['summary']['loaded'] += 1
            elif status == 'skipped':
                results['summary']['skipped'] += 1
            else:
                results['summary']['failed'] += 1
        
        results['end_time'] = datetime.now(timezone.utc).isoformat()
        
        logger.info(f"Load complete: {results['summary']}")
        
        return results
    
    def create_tables(self):
        """
        Create all raw schema tables.
        Note: This is now handled by the migration file.
        """
        logger.info("Tables should be created via migration: 001_create_jsonb_raw_schema.sql")
        logger.info("Run: python etl_pipeline/database/run_migrations.py")
