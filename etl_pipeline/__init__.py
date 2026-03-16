"""
ETL Pipeline Package
Clean, modular, production-ready data extraction.
"""

__version__ = '1.0.0'

from .client import APIClient
from .extractor import DataExtractor
from .exceptions import (
    ETLError,
    AuthenticationError,
    TokenRefreshError,
    APIResponseError,
    SchemaValidationError,
    ExtractionError
)

__all__ = [
    'APIClient',
    'DataExtractor',
    'ETLError',
    'AuthenticationError',
    'TokenRefreshError',
    'APIResponseError',
    'SchemaValidationError',
    'ExtractionError',
]
