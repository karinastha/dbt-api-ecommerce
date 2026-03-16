"""
Custom exceptions for the ETL pipeline.
Provides clear error categorization and handling.
"""


class ETLError(Exception):
    """Base exception for ETL pipeline errors."""
    pass


class AuthenticationError(ETLError):
    """Raised when authentication fails."""
    pass


class TokenRefreshError(ETLError):
    """Raised when token refresh fails."""
    pass


class APIResponseError(ETLError):
    """Raised when API returns error response."""
    pass


class SchemaValidationError(ETLError):
    """Raised when schema validation fails."""
    pass


class ExtractionError(ETLError):
    """Raised when data extraction fails."""
    pass
