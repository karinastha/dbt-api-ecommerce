"""
Staging layer loader with Pydantic validation.
Transforms and validates data from raw JSONB to typed staging tables.
"""
import logging
import json
from typing import Dict, List, Any, Type, Tuple
from datetime import datetime, timezone
from sqlalchemy import text
from pydantic import BaseModel, ValidationError
from database.connection import get_engine
from database.models.staging_models import (
    ProductStaging,
    CustomerStaging,
    SellerStaging,
    OrderStaging,
    OrderReviewStaging,
    OrderPaymentStaging,
    OrderItemStaging
)

logger = logging.getLogger(__name__)


class StagingLoader:
    """Load and validate data from raw to staging layer."""
    
    # Map endpoint names to Pydantic models
    MODEL_MAP = {
        'products': ProductStaging,
        'customers': CustomerStaging,
        'sellers': SellerStaging,
        'orders': OrderStaging,
        'orders_reviews': OrderReviewStaging,
        'orders_payments': OrderPaymentStaging,
        'orders_items': OrderItemStaging,
    }
    
    def __init__(self):
        self.engine = get_engine()
    
    def load_endpoint(self, endpoint: str) -> Dict[str, Any]:
        """
        Load data from raw table to staging table with validation.
        
        Args:
            endpoint: Name of the endpoint (e.g., 'products')
        
        Returns:
            Dictionary with load statistics
        """
        model_class = self.MODEL_MAP.get(endpoint)
        if not model_class:
            raise ValueError(f"No Pydantic model defined for endpoint: {endpoint}")
        
        logger.info(f"Loading {endpoint} from raw to staging...")
        
        # Fetch raw data
        raw_records = self._fetch_raw_data(endpoint)
        logger.info(f"Fetched {len(raw_records)} records from raw.{endpoint}")
        
        if not raw_records:
            logger.warning(f"No records found in raw.{endpoint}")
            return {
                'endpoint': endpoint,
                'total': 0,
                'valid': 0,
                'invalid': 0
            }
        
        # Validate and transform
        valid_records = []
        invalid_records = []
        
        for raw_id, data in raw_records:
            try:
                # Validate with Pydantic
                validated = model_class(**data)
                valid_records.append((raw_id, validated.model_dump()))
            except ValidationError as e:
                logger.warning(f"Validation failed for record {raw_id}: {e}")
                invalid_records.append({
                    'raw_id': raw_id,
                    'data': data,
                    'errors': e.errors()
                })
            except Exception as e:
                logger.error(f"Unexpected error validating record {raw_id}: {e}")
                invalid_records.append({
                    'raw_id': raw_id,
                    'data': data,
                    'errors': [{'msg': str(e), 'type': 'unexpected_error'}]
                })
        
        # Insert valid records to staging
        inserted = self._insert_to_staging(endpoint, valid_records)
        
        # Store invalid records
        if invalid_records:
            self._store_invalid_staging_records(endpoint, invalid_records)
        
        logger.info(f"[OK] Loaded {inserted} records to staging.{endpoint}")
        if invalid_records:
            logger.warning(f"[INVALID] {len(invalid_records)} records failed validation")
        
        return {
            'endpoint': endpoint,
            'total': len(raw_records),
            'valid': inserted,
            'invalid': len(invalid_records)
        }
    
    def load_all_endpoints(self) -> Dict[str, Any]:
        """
        Load all endpoints from raw to staging.
        
        Returns:
            Dictionary with overall statistics
        """
        logger.info("=" * 70)
        logger.info("Starting Staging Layer Load")
        logger.info("=" * 70)
        
        results = []
        total_valid = 0
        total_invalid = 0
        total_records = 0
        
        for endpoint in self.MODEL_MAP.keys():
            try:
                result = self.load_endpoint(endpoint)
                results.append(result)
                total_valid += result['valid']
                total_invalid += result['invalid']
                total_records += result['total']
            except Exception as e:
                logger.error(f"Failed to load {endpoint}: {e}")
                results.append({
                    'endpoint': endpoint,
                    'total': 0,
                    'valid': 0,
                    'invalid': 0,
                    'error': str(e)
                })
        
        logger.info("=" * 70)
        logger.info("Staging Load Summary:")
        logger.info(f"  Total Records: {total_records}")
        logger.info(f"  [OK] Valid: {total_valid}")
        logger.info(f"  [INVALID] Invalid: {total_invalid}")
        logger.info("=" * 70)
        
        return {
            'total_records': total_records,
            'total_valid': total_valid,
            'total_invalid': total_invalid,
            'endpoints': results
        }
    
    def _fetch_raw_data(self, endpoint: str) -> List[Tuple[int, dict]]:
        """Fetch data from raw table."""
        query = text(f"SELECT id, data FROM raw.{endpoint}")
        with self.engine.connect() as conn:
            result = conn.execute(query)
            return [(row[0], row[1]) for row in result]
    
    def _insert_to_staging(self, endpoint: str, records: List[Tuple[int, dict]]) -> int:
        """Insert validated records to staging table."""
        if not records:
            return 0
        
        # Build insert query dynamically based on first record
        sample_data = records[0][1]
        columns = list(sample_data.keys())
        columns.append('raw_record_id')
        
        placeholders = ', '.join([f':{col}' for col in columns])
        columns_str = ', '.join(columns)
        
        # Use ON CONFLICT to handle duplicates (upsert)
        insert_query = text(f"""
            INSERT INTO staging.{endpoint} ({columns_str})
            VALUES ({placeholders})
            ON CONFLICT DO NOTHING
        """)
        
        inserted_count = 0
        
        try:
            with self.engine.connect() as conn:
                for raw_id, data in records:
                    data['raw_record_id'] = raw_id
                    try:
                        result = conn.execute(insert_query, data)
                        inserted_count += result.rowcount
                    except Exception as e:
                        logger.error(f"Failed to insert record {raw_id}: {e}")
                        continue
                conn.commit()
        except Exception as e:
            logger.error(f"Failed to insert records to staging.{endpoint}: {e}")
            raise
        
        return inserted_count
    
    def _store_invalid_staging_records(self, endpoint: str, invalid_records: List[Dict]):
        """Store records that failed staging validation."""
        insert_query = text("""
            INSERT INTO invalid.validation_failures (
                source_table, source_endpoint, record_data,
                failure_reason, failed_rule, validation_errors, ingestion_timestamp
            ) VALUES (
                :source_table, :source_endpoint, :record_data::jsonb,
                :failure_reason, :failed_rule, :validation_errors::jsonb, :ingestion_timestamp
            )
        """)
        
        try:
            with self.engine.connect() as conn:
                for invalid in invalid_records:
                    conn.execute(insert_query, {
                        'source_table': f'staging.{endpoint}',
                        'source_endpoint': endpoint,
                        'record_data': json.dumps(invalid['data'], default=str),
                        'failure_reason': 'Pydantic validation failed',
                        'failed_rule': 'staging_validation',
                        'validation_errors': json.dumps(invalid['errors'], default=str),
                        'ingestion_timestamp': datetime.now(timezone.utc)
                    })
                conn.commit()
        except Exception as e:
            logger.error(f"Failed to store invalid records for {endpoint}: {e}")
            raise


if __name__ == "__main__":
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Load all endpoints
    loader = StagingLoader()
    results = loader.load_all_endpoints()
    
    print("\nDetailed Results:")
    for endpoint_result in results['endpoints']:
        print(f"  {endpoint_result['endpoint']}: {endpoint_result['valid']}/{endpoint_result['total']} valid")
