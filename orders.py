"""
Order placement logic for Binance Futures Testnet.

This module converts validated user parameters into Binance API payloads,
dispatches the request via the client, and returns a normalised OrderResult.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Dict, Optional

from .client import BinanceFuturesClient, BinanceAPIError, BinanceNetworkError
from .logging_config import get_logger

logger = get_logger("orders")


# ── Result dataclass ──────────────────────────────────────────────────────────


@dataclass
class OrderResult:
    """Normalised representation of a completed order attempt."""

    success: bool
    order_id: Optional[int] = None
    client_order_id: Optional[str] = None
    symbol: Optional[str] = None
    side: Optional[str] = None
    order_type: Optional[str] = None
    status: Optional[str] = None
    quantity: Optional[str] = None
    executed_qty: Optional[str] = None
    avg_price: Optional[str] = None
    price: Optional[str] = None
    stop_price: Optional[str] = None
    time_in_force: Optional[str] = None
    raw_response: Dict[str, Any] = field(default_factory=dict)
    error_message: Optional[str] = None
    error_code: Optional[int] = None

    def is_filled(self) -> bool:
        return self.status in ("FILLED", "PARTIALLY_FILLED")

    def display_price(self) -> str:
        """Return the most relevant price for display purposes."""
        if self.avg_price and self.avg_price not in ("0", "0.00", "0.0000"):
            return self.avg_price
        if self.price and self.price not in ("0", "0.00", "0.0000"):
            return self.price
        return "Market"


# ── Internal helpers ──────────────────────────────────────────────────────────


def _build_order_params(
    symbol: str,
    side: str,
    order_type: str,
    quantity: Decimal,
    price: Optional[Decimal] = None,
    stop_price: Optional[Decimal] = None,
    time_in_force: str = "GTC",
) -> Dict[str, Any]:
    """
    Construct the raw Binance API parameter dictionary for a new order.

    Binance Futures quirks handled here:
    - MARKET orders must NOT include price or timeInForce.
    - LIMIT orders require timeInForce.
    - STOP_LIMIT orders require both stopPrice and price.
    - STOP_MARKET orders require stopPrice only.
    - Quantities are formatted to avoid scientific notation.
    """
    params: Dict[str, Any] = {
        "symbol": symbol,
        "side": side,
        "type": order_type,
        "quantity": format(quantity, "f"),  # avoids '1E-3' style notation
    }

    if order_type == "LIMIT":
        params["price"] = format(price, "f")  # type: ignore[arg-type]
        params["timeInForce"] = time_in_force

    elif order_type == "STOP_MARKET":
        params["stopPrice"] = format(stop_price, "f")  # type: ignore[arg-type]

    elif order_type == "STOP_LIMIT":
        params["stopPrice"] = format(stop_price, "f")  # type: ignore[arg-type]
        params["price"] = format(price, "f")  # type: ignore[arg-type]
        params["timeInForce"] = time_in_force

    return params


def _parse_response(response: Dict[str, Any]) -> OrderResult:
    """Map a raw Binance order response to an OrderResult."""
    return OrderResult(
        success=True,
        order_id=response.get("orderId"),
        client_order_id=response.get("clientOrderId"),
        symbol=response.get("symbol"),
        side=response.get("side"),
        order_type=response.get("type"),
        status=response.get("status"),
        quantity=response.get("origQty"),
        executed_qty=response.get("executedQty"),
        avg_price=response.get("avgPrice"),
        price=response.get("price"),
        stop_price=response.get("stopPrice"),
        time_in_force=response.get("timeInForce"),
        raw_response=response,
    )


# ── Public order functions ────────────────────────────────────────────────────


def place_market_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    quantity: Decimal,
) -> OrderResult:
    """
    Place a MARKET order on Binance Futures Testnet.

    Args:
        client:   Authenticated BinanceFuturesClient.
        symbol:   Trading pair, e.g. 'BTCUSDT'.
        side:     'BUY' or 'SELL'.
        quantity: Order size in base asset.

    Returns:
        OrderResult with success=True on success, or success=False with error info.
    """
    logger.info("MARKET order request | symbol=%s side=%s qty=%s", symbol, side, quantity)

    params = _build_order_params(
        symbol=symbol,
        side=side,
        order_type="MARKET",
        quantity=quantity,
    )

    try:
        response = client.place_order(params)
        result = _parse_response(response)
        logger.info(
            "MARKET order placed | orderId=%s status=%s executedQty=%s avgPrice=%s",
            result.order_id,
            result.status,
            result.executed_qty,
            result.avg_price,
        )
        return result

    except BinanceAPIError as exc:
        logger.error("MARKET order failed (API) | code=%s msg=%s", exc.code, exc.message)
        return OrderResult(
            success=False, error_message=exc.message, error_code=exc.code
        )
    except BinanceNetworkError as exc:
        logger.error("MARKET order failed (network) | %s", exc)
        return OrderResult(success=False, error_message=str(exc))


def place_limit_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    quantity: Decimal,
    price: Decimal,
    time_in_force: str = "GTC",
) -> OrderResult:
    """
    Place a LIMIT order on Binance Futures Testnet.

    Args:
        client:         Authenticated BinanceFuturesClient.
        symbol:         Trading pair, e.g. 'BTCUSDT'.
        side:           'BUY' or 'SELL'.
        quantity:       Order size in base asset.
        price:          Limit price.
        time_in_force:  'GTC' (default), 'IOC', or 'FOK'.

    Returns:
        OrderResult with success=True on success, or success=False with error info.
    """
    logger.info(
        "LIMIT order request | symbol=%s side=%s qty=%s price=%s tif=%s",
        symbol, side, quantity, price, time_in_force,
    )

    params = _build_order_params(
        symbol=symbol,
        side=side,
        order_type="LIMIT",
        quantity=quantity,
        price=price,
        time_in_force=time_in_force,
    )

    try:
        response = client.place_order(params)
        result = _parse_response(response)
        logger.info(
            "LIMIT order placed | orderId=%s status=%s price=%s qty=%s",
            result.order_id,
            result.status,
            result.price,
            result.quantity,
        )
        return result

    except BinanceAPIError as exc:
        logger.error("LIMIT order failed (API) | code=%s msg=%s", exc.code, exc.message)
        return OrderResult(
            success=False, error_message=exc.message, error_code=exc.code
        )
    except BinanceNetworkError as exc:
        logger.error("LIMIT order failed (network) | %s", exc)
        return OrderResult(success=False, error_message=str(exc))


def place_stop_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    quantity: Decimal,
    stop_price: Decimal,
    price: Optional[Decimal] = None,
) -> OrderResult:
    """
    Place a STOP_MARKET or STOP_LIMIT order on Binance Futures Testnet.

    If `price` is provided, places a STOP_LIMIT; otherwise STOP_MARKET.

    Args:
        client:     Authenticated BinanceFuturesClient.
        symbol:     Trading pair, e.g. 'BTCUSDT'.
        side:       'BUY' or 'SELL'.
        quantity:   Order size in base asset.
        stop_price: Trigger price.
        price:      Limit price (required for STOP_LIMIT, omit for STOP_MARKET).

    Returns:
        OrderResult with success=True on success, or success=False with error info.
    """
    order_type = "STOP_LIMIT" if price is not None else "STOP_MARKET"
    logger.info(
        "%s order request | symbol=%s side=%s qty=%s stop=%s price=%s",
        order_type, symbol, side, quantity, stop_price, price,
    )

    params = _build_order_params(
        symbol=symbol,
        side=side,
        order_type=order_type,
        quantity=quantity,
        price=price,
        stop_price=stop_price,
    )

    try:
        response = client.place_order(params)
        result = _parse_response(response)
        logger.info(
            "%s order placed | orderId=%s status=%s stopPrice=%s",
            order_type, result.order_id, result.status, result.stop_price,
        )
        return result

    except BinanceAPIError as exc:
        logger.error("%s order failed (API) | code=%s msg=%s", order_type, exc.code, exc.message)
        return OrderResult(
            success=False, error_message=exc.message, error_code=exc.code
        )
    except BinanceNetworkError as exc:
        logger.error("%s order failed (network) | %s", order_type, exc)
        return OrderResult(success=False, error_message=str(exc))


def dispatch_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    order_type: str,
    quantity: Decimal,
    price: Optional[Decimal] = None,
    stop_price: Optional[Decimal] = None,
    time_in_force: str = "GTC",
) -> OrderResult:
    """
    Route to the correct order function based on order_type.

    This is the single entry-point used by the CLI layer.

    Args:
        client:         Authenticated BinanceFuturesClient.
        symbol:         Trading pair.
        side:           BUY or SELL.
        order_type:     MARKET | LIMIT | STOP_MARKET | STOP_LIMIT.
        quantity:       Order size.
        price:          Limit price (LIMIT / STOP_LIMIT).
        stop_price:     Stop trigger (STOP_MARKET / STOP_LIMIT).
        time_in_force:  GTC (default), IOC, or FOK (LIMIT orders).

    Returns:
        OrderResult.
    """
    if order_type == "MARKET":
        return place_market_order(client, symbol, side, quantity)

    elif order_type == "LIMIT":
        return place_limit_order(client, symbol, side, quantity, price, time_in_force)  # type: ignore[arg-type]

    elif order_type in ("STOP_MARKET", "STOP_LIMIT"):
        return place_stop_order(client, symbol, side, quantity, stop_price, price)  # type: ignore[arg-type]

    else:
        logger.error("Unsupported order type: %s", order_type)
        return OrderResult(
            success=False, error_message=f"Unsupported order type: {order_type}"
        )
