import time
import threading
import requests
import logging
from typing import Optional, Dict, Any, Generator, List
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)


class EcomAPIClient:
    """HTTP client with authentication, retry logic, and thread-safe token management."""
    
    def __init__(
        self,
        base_url: str,
        username: str,
        password: str,
        max_retries: int = 3,
        backoff_factor: float = 1.0,
        timeout: int = 30,
        pool_connections: int = 10,
        pool_maxsize: int = 20
    ):
        self.base_url = base_url.rstrip('/')
        self.username = username
        self.password = password
        self.timeout = timeout
        
        # Token state
        self.access_token: Optional[str] = None
        self.refresh_token: Optional[str] = None
        self.token_type: str = "Bearer"
        self.expires_at: float = 0
        
        # Thread safety for token operations
        self._token_lock = threading.Lock()
        
        # Connection Pooling & Retries
        self.session = requests.Session()
        retries = Retry(
            total=max_retries,
            backoff_factor=backoff_factor,
            status_forcelist=[429, 500, 502, 503, 504],  # Added 429 rate limiting
            allowed_methods=["GET", "POST"],
            raise_on_status=False
        )
        adapter = HTTPAdapter(
            max_retries=retries,
            pool_connections=pool_connections,
            pool_maxsize=pool_maxsize
        )
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)
        
        logger.info(f"EcomAPIClient initialized for {base_url}")

    def _get_url(self, endpoint):
        if endpoint.startswith("http"):
            return endpoint
        return f"{self.base_url}/{endpoint.lstrip('/')}"

    def login(self) -> None:
        """Authenticate and obtain initial tokens."""
        logger.info(f"Authenticating user: {self.username}...")
        url = self._get_url("auth/login")
        
        try:
            response = self.session.post(
                url,
                json={"username": self.username, "password": self.password},
                headers={"Content-Type": "application/json"},
                timeout=self.timeout
            )
            
            if response.status_code == 401:
                raise AuthenticationError("Invalid credentials")
            if response.status_code == 403:
                raise AuthenticationError("Access forbidden")
                
            response.raise_for_status()
            self._update_tokens(response.json())
            logger.info("Login successful.")
            
        except requests.exceptions.RequestException as e:
            logger.critical(f"Login failed: {e}")
            raise AuthenticationError(f"Login failed: {e}")

    def _update_tokens(self, data: Dict[str, Any]) -> None:
        """Update token state from API response."""
        self.access_token = data.get("access_token")
        self.refresh_token = data.get("refresh_token")
        self.token_type = data.get("token_type", "Bearer")
        expires_in = data.get("expires_in", 3600)
        # Refresh 60 seconds before actual expiry for safety margin
        self.expires_at = time.time() + expires_in - 60
        logger.debug(f"Token updated, expires in {expires_in}s")

    def refresh_access_token(self) -> None:
        """Refresh access token using refresh token."""
        if not self.refresh_token:
            logger.warning("No refresh token available, re-authenticating")
            return self.login()

        logger.info("Refreshing access token...")
        url = self._get_url("auth/refresh")
        
        try:
            response = self.session.post(
                url,
                json={"refresh_token": self.refresh_token, "grant_type": "refresh_token"},
                headers={"Content-Type": "application/json"},
                timeout=self.timeout
            )
            
            if response.status_code == 401:
                logger.warning("Refresh token expired, re-authenticating")
                return self.login()
                
            response.raise_for_status()
            self._update_tokens(response.json())
            logger.info("Token refreshed successfully.")
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Token refresh failed: {e}, re-authenticating")
            self.login()

    def _ensure_valid_token(self) -> None:
        """Thread-safe token validation and refresh."""
        with self._token_lock:
            if not self.access_token:
                self.login()
            elif time.time() > self.expires_at:
                self.refresh_access_token()

    def fetch_data(
        self,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None
    ) -> requests.Response:
        """
        Fetch data from API endpoint with automatic token refresh on 401.
        
        Args:
            endpoint: API endpoint path
            params: Optional query parameters
            
        Returns:
            Response object
            
        Raises:
            APIError: On request failure after retries
        """
        self._ensure_valid_token()
        url = self._get_url(endpoint)
        headers = {
            "Authorization": f"{self.token_type} {self.access_token}",
            "Content-Type": "application/json"
        }

        try:
            response = self.session.get(
                url, headers=headers, params=params, timeout=self.timeout
            )
            
            # Handle 401 with token refresh retry
            if response.status_code == 401:
                logger.warning(f"Received 401 for {endpoint}, refreshing token...")
                with self._token_lock:
                    self.refresh_access_token()
                    headers["Authorization"] = f"{self.token_type} {self.access_token}"
                response = self.session.get(
                    url, headers=headers, params=params, timeout=self.timeout
                )
            
            # Log non-success responses
            if response.status_code >= 400:
                logger.error(f"API error for {endpoint}: HTTP {response.status_code}")
            
            response.raise_for_status()
            return response
            
        except requests.exceptions.Timeout:
            logger.error(f"Request timeout for {endpoint}")
            raise APIError(f"Request timeout: {endpoint}")
        except requests.exceptions.ConnectionError as e:
            logger.error(f"Connection error for {endpoint}: {e}")
            raise APIError(f"Connection error: {e}")
        except requests.exceptions.RequestException as e:
            logger.error(f"Request error for {endpoint}: {e}")
            raise APIError(f"Request failed: {e}")

    def stream_paginated_data(
        self,
        endpoint: str,
        limit: int = 100,
        rate_limit_delay: float = 0.1
    ) -> Generator[List[Dict[str, Any]], None, None]:
        """
        Stream paginated data using offset-based pagination.
        
        Args:
            endpoint: API endpoint to fetch
            limit: Number of records per page
            rate_limit_delay: Delay between requests (seconds) to avoid rate limiting
            
        Yields:
            Batches of records as lists
        """
        offset = 0
        total_fetched = 0
        has_next = True
        
        while has_next:
            params = {"limit": limit, "offset": offset}
            
            try:
                response = self.fetch_data(endpoint, params=params)
                payload = response.json()
                
                # Validate response structure
                if not isinstance(payload, dict):
                    logger.error(
                        f"Unexpected response format for {endpoint}: "
                        f"expected dict, got {type(payload).__name__}"
                    )
                    break

                # Extract records
                items = payload.get("data", [])
                if not items:
                    logger.debug(f"No more data for {endpoint} at offset {offset}")
                    break
                
                total_fetched += len(items)
                yield items
                
                # Check pagination flag
                has_next = payload.get("has_next", False)
                offset += limit
                
                # Rate limiting - be polite to the API
                if has_next and rate_limit_delay > 0:
                    time.sleep(rate_limit_delay)
                
            except ValueError as e:
                logger.error(f"JSON decode error for {endpoint} at offset {offset}: {e}")
                break
            except APIError:
                # Already logged, re-raise for caller to handle
                raise
            except Exception as e:
                logger.error(f"Unexpected error streaming {endpoint}: {e}")
                raise APIError(f"Stream failed for {endpoint}: {e}")
        
        logger.info(f"Completed streaming {endpoint}: {total_fetched} total records")


# Custom exceptions
class AuthenticationError(Exception):
    """Raised when authentication fails."""
    pass


class APIError(Exception):
    """Raised when API request fails."""
    pass