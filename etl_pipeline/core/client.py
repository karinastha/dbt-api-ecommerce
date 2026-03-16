"""
Streamlined API client with retry logic and error handling.
"""
import logging
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from typing import Optional, Dict, Any
from core.token_manager import TokenManager
from core.error_logger import ErrorLogger
from core.exceptions import APIResponseError

logger = logging.getLogger(__name__)


class APIClient:
    """HTTP client with authentication, retry logic, and error handling."""
    
    def __init__(
        self,
        base_url: str,
        username: str,
        password: str,
        max_retries: int = 3,
        backoff_factor: float = 1.0,
        timeout: int = 30
    ):
        self.base_url = base_url.rstrip('/')
        self.timeout = timeout
        
        # Initialize components
        self.token_manager = TokenManager(base_url, username, password, timeout)
        self.error_logger = ErrorLogger()
        self.session = self._create_session(max_retries, backoff_factor)
        
        logger.info(f"APIClient initialized for {base_url}")
    
    def _create_session(self, max_retries: int, backoff_factor: float) -> requests.Session:
        """Create session with retry strategy."""
        session = requests.Session()
        
        retry_strategy = Retry(
            total=max_retries,
            backoff_factor=backoff_factor,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET", "POST"],
            raise_on_status=False
        )
        
        adapter = HTTPAdapter(
            max_retries=retry_strategy,
            pool_connections=10,
            pool_maxsize=20
        )
        
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        return session
    
    def _get_url(self, endpoint: str) -> str:
        """Construct full URL from endpoint."""
        if endpoint.startswith("http"):
            return endpoint
        return f"{self.base_url}/{endpoint.lstrip('/')}"
    
    def _handle_response_errors(self, response: requests.Response, endpoint: str):
        """Log API errors based on status code."""
        status = response.status_code
        
        if 400 <= status < 500:
            self.error_logger.log_error(
                'api_4xx',
                f'Client error for {endpoint}',
                {'endpoint': endpoint, 'status_code': status, 'response': response.text[:500]}
            )
        elif status >= 500:
            self.error_logger.log_error(
                'api_5xx',
                f'Server error for {endpoint}',
                {'endpoint': endpoint, 'status_code': status, 'response': response.text[:500]}
            )
    
    def fetch_data(self, endpoint: str, params: Optional[Dict] = None) -> requests.Response:
        """
        Fetch data from API endpoint.
        
        Args:
            endpoint: API endpoint
            params: Query parameters
        
        Returns:
            Response object
        """
        url = self._get_url(endpoint)
        headers = {
            **self.token_manager.get_auth_header(),
            "Content-Type": "application/json"
        }
        
        try:
            response = self.session.get(url, headers=headers, params=params, timeout=self.timeout)
            
            # Handle 401 with token refresh
            if response.status_code == 401:
                logger.warning("Received 401, refreshing token and retrying")
                self.error_logger.log_error(
                    'token_expiration',
                    'Token expired mid-request',
                    {'endpoint': endpoint}
                )
                
                self.token_manager.refresh()
                headers = {
                    **self.token_manager.get_auth_header(),
                    "Content-Type": "application/json"
                }
                response = self.session.get(url, headers=headers, params=params, timeout=self.timeout)
            
            # Log errors
            self._handle_response_errors(response, endpoint)
            
            return response
            
        except requests.exceptions.Timeout:
            self.error_logger.log_error('api_timeout', f'Timeout for {endpoint}', {'endpoint': endpoint})
            raise APIResponseError(f"Request timeout: {endpoint}")
        except requests.exceptions.ConnectionError as e:
            self.error_logger.log_error('api_connection_error', f'Connection error for {endpoint}', {'error': str(e)})
            raise APIResponseError(f"Connection error: {e}")
        except requests.exceptions.RequestException as e:
            self.error_logger.log_error('api_request_error', f'Request failed for {endpoint}', {'error': str(e)})
            raise APIResponseError(f"Request error: {e}")
    
    def get_error_summary(self) -> Dict[str, Any]:
        """Get error summary from error logger."""
        return self.error_logger.get_summary()
    
    def save_error_log(self, filepath: str = 'data/raw/error_log.json'):
        """Save error log to file."""
        self.error_logger.save_to_file(filepath)