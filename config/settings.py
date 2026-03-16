"""
Centralized configuration management using Pydantic Settings.
Validates environment variables and provides typed configuration access.
"""
from typing import Optional
from pydantic_settings import BaseSettings
from pydantic import Field, validator
import os
from pathlib import Path


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # API Configuration
    api_base_url: str = Field(..., description="Base URL for the 7diff API")
    api_client_id: Optional[str] = Field(None, description="OAuth client ID")
    api_client_secret: Optional[str] = Field(None, description="OAuth client secret")
    username: Optional[str] = Field(None, description="API username (if using basic auth)")
    password: Optional[str] = Field(None, description="API password (if using basic auth)")
    
    # API Behavior
    max_retries: int = Field(default=3, description="Maximum number of retry attempts")
    retry_backoff: float = Field(default=1.0, description="Exponential backoff factor")
    request_timeout: int = Field(default=30, description="Request timeout in seconds")
    default_page_limit: int = Field(default=100, description="Default pagination limit")
    
    # Database Configuration
    db_user: str = Field(..., description="PostgreSQL username")
    db_password: str = Field(..., description="PostgreSQL password")
    db_host: str = Field(default="localhost", description="PostgreSQL host")
    db_port: int = Field(default=5432, description="PostgreSQL port")
    db_name: str = Field(..., description="PostgreSQL database name")
    
    # Database Schemas
    raw_schema: str = Field(default="raw", description="Raw data schema name")
    staging_schema: str = Field(default="staging", description="Staging data schema name")
    marts_schema: str = Field(default="marts", description="Marts data schema name")
    invalid_schema: str = Field(default="invalid", description="Invalid data schema name")
    
    # File Paths
    raw_data_path: Path = Field(default=Path("data/raw"), description="Local folder for raw API responses")
    log_path: Path = Field(default=Path("logs"), description="Log file directory")
    
    # Logging Configuration
    log_level: str = Field(default="INFO", description="Logging level")
    log_format: str = Field(default="json", description="Log format: json or text")
    
    # Token Management
    token_refresh_buffer: int = Field(default=60, description="Seconds before expiry to refresh token")
    
    @validator('raw_data_path', 'log_path', pre=True)
    def ensure_path(cls, v):
        """Convert string to Path object."""
        if isinstance(v, str):
            return Path(v)
        return v
    
    @property
    def database_url(self) -> str:
        """Construct PostgreSQL connection URL."""
        return f"postgresql://{self.db_user}:{self.db_password}@{self.db_host}:{self.db_port}/{self.db_name}"
    
    @property
    def database_url_async(self) -> str:
        """Construct async PostgreSQL connection URL."""
        return f"postgresql+asyncpg://{self.db_user}:{self.db_password}@{self.db_host}:{self.db_port}/{self.db_name}"
    
    def ensure_directories(self):
        """Create necessary directories if they don't exist."""
        self.raw_data_path.mkdir(parents=True, exist_ok=True)
        self.log_path.mkdir(parents=True, exist_ok=True)
        
        # Create subdirectories for each endpoint (will be populated dynamically)
        for i in range(1, 8):
            endpoint_dir = self.raw_data_path / f"endpoint{i}"
            endpoint_dir.mkdir(exist_ok=True)
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False
        # Map environment variable names
        fields = {
            'api_base_url': {'env': 'API_BASE_URL'},
            'api_client_id': {'env': 'API_CLIENT_ID'},
            'api_client_secret': {'env': 'API_CLIENT_SECRET'},
            'username': {'env': 'USER_NAME'},
            'password': {'env': 'PASSWORD'},
            'max_retries': {'env': 'MAX_RETRIES'},
            'retry_backoff': {'env': 'RETRY_BACKOFF'},
            'request_timeout': {'env': 'REQUEST_TIMEOUT'},
            'default_page_limit': {'env': 'DEFAULT_PAGE_LIMIT'},
            'db_user': {'env': 'DB_USER'},
            'db_password': {'env': 'DB_PASSWORD'},
            'db_host': {'env': 'DB_HOST'},
            'db_port': {'env': 'DB_PORT'},
            'db_name': {'env': 'DB_NAME'},
            'raw_schema': {'env': 'RAW_SCHEMA'},
            'staging_schema': {'env': 'STAGING_SCHEMA'},
            'marts_schema': {'env': 'MARTS_SCHEMA'},
            'invalid_schema': {'env': 'INVALID_SCHEMA'},
            'raw_data_path': {'env': 'RAW_DATA_PATH'},
            'log_path': {'env': 'LOG_PATH'},
            'log_level': {'env': 'LOG_LEVEL'},
            'log_format': {'env': 'LOG_FORMAT'},
            'token_refresh_buffer': {'env': 'TOKEN_REFRESH_BUFFER'},
        }


# Global settings instance
settings = Settings()

# Ensure directories exist on import
settings.ensure_directories()
