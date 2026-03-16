"""
Token management for OAuth authentication.
Handles token generation, refresh, and expiry tracking.
"""
import time
import logging
import requests
from typing import Optional, Dict, Any
from datetime import datetime
from core.exceptions import AuthenticationError, TokenRefreshError

logger = logging.getLogger(__name__)


class TokenManager:
    """Manages OAuth tokens with automatic refresh."""
    
    def __init__(
        self,
        base_url: str,
        username: str,
        password: str,
        timeout: int = 30,
        refresh_buffer: int = 60
    ):
        self.base_url = base_url.rstrip('/')
        self.username = username
        self.password = password
        self.timeout = timeout
        self.refresh_buffer = refresh_buffer
        
        self.access_token: Optional[str] = None
        self.refresh_token: Optional[str] = None
        self.token_type: str = "Bearer"
        self.expires_at: float = 0
    
    def login(self):
        """Authenticate and get initial tokens."""
        logger.info(f"Authenticating user: {self.username}...")
        login_url = f"{self.base_url}/auth/login"
        
        try:
            response = requests.post(
                login_url,
                json={"username": self.username, "password": self.password},
                timeout=self.timeout
            )
            # breakpoint()
            if response.status_code == 401:
                raise AuthenticationError("Invalid credentials")
            if response.status_code == 403:
                raise AuthenticationError("Access forbidden")
            
            response.raise_for_status()
            self._update_tokens(response.json())
            logger.info("[OK] Login successful")
            
        except requests.exceptions.RequestException as e:
            raise AuthenticationError(f"Login failed: {e}")
    
    def _update_tokens(self, data: Dict[str, Any]):
        """Update token information from response."""
        self.access_token = data.get("access_token")
        self.refresh_token = data.get("refresh_token")
        self.token_type = data.get("token_type", "Bearer")
        
        expires_in = data.get("expires_in", 3600)
        self.expires_at = time.time() + expires_in - self.refresh_buffer
        
        logger.info(f"Token updated, expires in {expires_in}s")
    
    def refresh(self):
        """Refresh access token using refresh token."""
        if not self.refresh_token:
            logger.warning("No refresh token, re-authenticating")
            return self.login()
        
        logger.info("Refreshing access token...")
        refresh_url = f"{self.base_url}/auth/refresh"
        
        try:
            response = requests.post(
                refresh_url,
                json={"refresh_token": self.refresh_token, "grant_type": "refresh_token"},
                timeout=self.timeout
            )
            
            if response.status_code == 401:
                logger.warning("Refresh token expired, re-authenticating")
                return self.login()
            
            response.raise_for_status()
            self._update_tokens(response.json())
            logger.info("[OK] Token refreshed")
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Refresh failed: {e}, re-authenticating")
            self.login()
    
    def ensure_valid_token(self):
        """Ensure we have a valid token, refresh if needed."""
        if not self.access_token:
            self.login()
        elif time.time() > self.expires_at:
            self.refresh()
    
    def get_auth_header(self) -> Dict[str, str]:
        """Get authorization header with valid token."""
        self.ensure_valid_token()
        return {"Authorization": f"{self.token_type} {self.access_token}"}
