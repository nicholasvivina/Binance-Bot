"""
Binance Futures Testnet REST API client.

Handles request signing (HMAC-SHA256), timestamp synchronisation, and all
low-level HTTP communication with the testnet endpoint.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
import urllib.parse
from typing import Any, Dict, Optional

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .logging_config import get_logger

logger = get_logger("client")

# ── Defaults ──────────────────────────────────────────────────────────────────

TESTNET_BASE_URL = "https://testnet.binancefuture.com"
DEFAULT_TIMEOUT = 10  # seconds
DEFAULT_RECV_WINDOW = 5000  # milliseconds


class BinanceAPIError(Exception):
    """Raised when Binance returns a non-2xx response or an error payload."""

    def __init__(self, code: int, message: str, http_status: int = 400):
        self.code = code
        self.message = message
        self.http_status = http_status
        super().__init__(f"Binance API Error {code}: {message} (HTTP {http_status})")


class BinanceNetworkError(Exception):
    """Raised on network-level failures (timeout, connection refused, etc.)."""


class BinanceFuturesClient:
    """
    Thin wrapper around the Binance USDT-M Futures Testnet REST API.

    Responsibilities:
    - Sign every private request with HMAC-SHA256.
    - Attach common headers (API-Key, Content-Type).
    - Retry transient failures (500/502/503/504) up to 3 times.
    - Log every outgoing request and incoming response at DEBUG level.
    - Raise typed exceptions for API and network errors.
    """

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        base_url: str = TESTNET_BASE_URL,
        timeout: int = DEFAULT_TIMEOUT,
        recv_window: int = DEFAULT_RECV_WINDOW,
    ):
        if not api_key or not api_secret:
            raise ValueError("Both api_key and api_secret must be provided.")

        self.api_key = api_key
        self.api_secret = api_secret
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.recv_window = recv_window

        self._session = self._build_session()
        logger.info("BinanceFuturesClient initialised (base_url=%s)", self.base_url)

    # ── Session setup ──────────────────────────────────────────────────────

    def _build_session(self) -> requests.Session:
        session = requests.Session()
        session.headers.update(
            {
                "X-MBX-APIKEY": self.api_key,
                "Content-Type": "application/x-www-form-urlencoded",
            }
        )
        retry_strategy = Retry(
            total=3,
            backoff_factor=0.5,
            status_forcelist=[500, 502, 503, 504],
            allowed_methods=["GET", "POST", "DELETE"],
            raise_on_status=False,
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        return session

    # ── Signing helpers ────────────────────────────────────────────────────

    @staticmethod
    def _timestamp() -> int:
        """Return current UTC time in milliseconds."""
        return int(time.time() * 1000)

    def _sign(self, params: Dict[str, Any]) -> str:
        """Generate HMAC-SHA256 signature over the URL-encoded parameter string."""
        query_string = urllib.parse.urlencode(params)
        signature = hmac.new(
            self.api_secret.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return signature

    def _signed_params(self, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Merge caller params with timestamp + recvWindow, then append signature."""
        merged: Dict[str, Any] = {
            "timestamp": self._timestamp(),
            "recvWindow": self.recv_window,
        }
        if params:
            merged.update(params)
        merged["signature"] = self._sign(merged)
        return merged

    # ── HTTP helpers ───────────────────────────────────────────────────────

    def _handle_response(self, response: requests.Response) -> Dict[str, Any]:
        """
        Parse the HTTP response, raise on errors.

        Returns:
            Parsed JSON dictionary.

        Raises:
            BinanceAPIError: For API-level errors (Binance error codes).
            BinanceNetworkError: For non-JSON or unexpected HTTP errors.
        """
        logger.debug(
            "Response | status=%s | body=%s",
            response.status_code,
            response.text[:2000],  # truncate huge responses in logs
        )

        try:
            data = response.json()
        except json.JSONDecodeError:
            raise BinanceNetworkError(
                f"Non-JSON response (HTTP {response.status_code}): {response.text[:500]}"
            )

        if not response.ok:
            code = data.get("code", response.status_code)
            msg = data.get("msg", response.reason or "Unknown error")
            raise BinanceAPIError(code=code, message=msg, http_status=response.status_code)

        return data

    def _get(self, path: str, params: Optional[Dict[str, Any]] = None, signed: bool = True) -> Dict:
        url = f"{self.base_url}{path}"
        request_params = self._signed_params(params) if signed else (params or {})
        logger.debug("GET %s | params=%s", url, {k: v for k, v in request_params.items() if k != "signature"})
        try:
            response = self._session.get(url, params=request_params, timeout=self.timeout)
        except requests.exceptions.Timeout:
            raise BinanceNetworkError(f"Request timed out after {self.timeout}s: GET {url}")
        except requests.exceptions.ConnectionError as exc:
            raise BinanceNetworkError(f"Connection error: {exc}")
        return self._handle_response(response)

    def _post(self, path: str, params: Optional[Dict[str, Any]] = None) -> Dict:
        url = f"{self.base_url}{path}"
        request_params = self._signed_params(params)
        logger.debug(
            "POST %s | params=%s",
            url,
            {k: v for k, v in request_params.items() if k != "signature"},
        )
        try:
            response = self._session.post(url, data=request_params, timeout=self.timeout)
        except requests.exceptions.Timeout:
            raise BinanceNetworkError(f"Request timed out after {self.timeout}s: POST {url}")
        except requests.exceptions.ConnectionError as exc:
            raise BinanceNetworkError(f"Connection error: {exc}")
        return self._handle_response(response)

    # ── Public API methods ─────────────────────────────────────────────────

    def get_account_info(self) -> Dict:
        """Fetch futures account information (balance, positions, etc.)."""
        logger.info("Fetching account info")
        return self._get("/fapi/v2/account")

    def get_exchange_info(self) -> Dict:
        """Fetch exchange metadata including symbol rules and filters."""
        logger.info("Fetching exchange info")
        return self._get("/fapi/v1/exchangeInfo", signed=False)

    def get_ticker_price(self, symbol: str) -> Dict:
        """Fetch the latest mark/last price for a symbol."""
        logger.info("Fetching ticker price for %s", symbol)
        return self._get("/fapi/v1/ticker/price", params={"symbol": symbol}, signed=False)

    def place_order(self, params: Dict[str, Any]) -> Dict:
        """
        Submit a new order.

        Args:
            params: Dictionary of Binance order parameters
                    (symbol, side, type, quantity, price, etc.)

        Returns:
            Binance order response dictionary.
        """
        logger.info(
            "Placing order | symbol=%s side=%s type=%s qty=%s price=%s",
            params.get("symbol"),
            params.get("side"),
            params.get("type"),
            params.get("quantity"),
            params.get("price", "N/A"),
        )
        return self._post("/fapi/v1/order", params=params)

    def get_order(self, symbol: str, order_id: int) -> Dict:
        """Query an existing order by orderId."""
        logger.info("Querying order %s for %s", order_id, symbol)
        return self._get("/fapi/v1/order", params={"symbol": symbol, "orderId": order_id})

    def cancel_order(self, symbol: str, order_id: int) -> Dict:
        """Cancel an open order."""
        logger.info("Cancelling order %s for %s", order_id, symbol)
        url = f"{self.base_url}/fapi/v1/order"
        params = self._signed_params({"symbol": symbol, "orderId": order_id})
        try:
            response = self._session.delete(url, params=params, timeout=self.timeout)
        except requests.exceptions.Timeout:
            raise BinanceNetworkError(f"Request timed out after {self.timeout}s")
        except requests.exceptions.ConnectionError as exc:
            raise BinanceNetworkError(f"Connection error: {exc}")
        return self._handle_response(response)

    def test_connectivity(self) -> bool:
        """Ping the API and return True if reachable."""
        try:
            self._get("/fapi/v1/ping", signed=False)
            logger.info("API connectivity check: OK")
            return True
        except (BinanceAPIError, BinanceNetworkError) as exc:
            logger.error("API connectivity check failed: %s", exc)
            return False
