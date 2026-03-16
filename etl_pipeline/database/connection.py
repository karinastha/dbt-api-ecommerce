"""
Database connection management with connection pooling.
Reuses existing connection logic from main database module.
"""
from typing import Generator
from contextlib import contextmanager
from sqlalchemy import create_engine, text, event
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import QueuePool
import os
from dotenv import load_dotenv
import logging

load_dotenv()
logger = logging.getLogger(__name__)


class DatabaseConnection:
    """Database connection manager with connection pooling."""
    
    def __init__(self):
        self.database_url = self._get_database_url()
        self._engine = None
        self._session_factory = None
        logger.info("DatabaseConnection initialized")
    
    def _get_database_url(self) -> str:
        """Construct database URL from environment variables."""
        db_user = os.getenv("DB_USER", "postgres")
        db_password = os.getenv("DB_PASSWORD")
        db_host = os.getenv("DB_HOST", "localhost")
        db_port = os.getenv("DB_PORT", "5432")
        db_name = os.getenv("DB_NAME", "ecom_db")
        
        return f"postgresql://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"
    
    @property
    def engine(self):
        """Get or create SQLAlchemy engine."""
        if self._engine is None:
            self._create_engine()
        return self._engine
    
    def _create_engine(self):
        """Create SQLAlchemy engine with connection pooling."""
        logger.info("Creating database engine")
        
        self._engine = create_engine(
            self.database_url,
            poolclass=QueuePool,
            pool_size=5,
            max_overflow=10,
            pool_timeout=30,
            pool_recycle=3600,
            pool_pre_ping=True,
            echo=False
        )
        
        # Test connection
        with self._engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        
        logger.info("Database engine created successfully")
    
    @property
    def session_factory(self):
        """Get or create session factory."""
        if self._session_factory is None:
            self._session_factory = sessionmaker(
                bind=self.engine,
                autocommit=False,
                autoflush=False
            )
        return self._session_factory
    
    @contextmanager
    def get_session(self) -> Generator[Session, None, None]:
        """Context manager for database sessions."""
        session = self.session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
    
    def create_schemas(self):
        """Create database schemas if they don't exist."""
        schemas = ['raw', 'staging', 'marts', 'invalid']
        
        logger.info(f"Creating database schemas: {schemas}")
        
        with self.get_session() as session:
            for schema in schemas:
                session.execute(text(f"CREATE SCHEMA IF NOT EXISTS {schema}"))
        
        logger.info("Database schemas created successfully")


# Global instance
_db_connection = None


def get_db_connection() -> DatabaseConnection:
    """Get global database connection instance."""
    global _db_connection
    if _db_connection is None:
        _db_connection = DatabaseConnection()
    return _db_connection


def get_engine():
    """Get SQLAlchemy engine."""
    return get_db_connection().engine


def get_session():
    """Get database session context manager."""
    return get_db_connection().get_session()


def create_all_schemas():
    """Create all database schemas."""
    get_db_connection().create_schemas()
