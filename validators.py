"""
Input validation for trading bot order parameters.
All validation functions raise ValueError with descriptive messages on failure.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Optional

# ── Constants ────────────────────────────────────────────────────────────────

VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_MARKET", "STOP_LIMIT"}

# Minimum notional / quantity guard-rails (conservative testnet defaults)
MIN_QUANTITY = Decimal("0.001")
MAX_QUANTITY = Decimal("1_000_000")
MIN_PRICE = Decimal("0.01")
MAX_PRICE = Decimal("10_000_000")


# ── Public validators ────────────────────────────────────────────────────────


def validate_symbol(symbol: str) -> str:
    """
    Normalise and validate a trading symbol.

    Rules:
    - Must be a non-empty string.
    - Converted to uppercase.
    - Must end with a recognised quote currency (USDT, BUSD, USD, BTC, ETH, BNB).

    Returns:
        Uppercased symbol string.

    Raises:
        ValueError: If the symbol is empty or has an unrecognised format.
    """
    if not symbol or not symbol.strip():
        raise ValueError("Symbol cannot be empty.")

    symbol = symbol.strip().upper()

    valid_quotes = ("USDT", "BUSD", "USD", "BTC", "ETH", "BNB", "USDC")
    if not any(symbol.endswith(q) for q in valid_quotes):
        raise ValueError(
            f"Symbol '{symbol}' does not end with a recognised quote currency "
            f"({', '.join(valid_quotes)}). Example: BTCUSDT"
        )

    if len(symbol) < 5:
        raise ValueError(f"Symbol '{symbol}' is too short to be valid.")

    return symbol


def validate_side(side: str) -> str:
    """
    Validate order side.

    Returns:
        Uppercased side string ('BUY' or 'SELL').

    Raises:
        ValueError: If side is not BUY or SELL.
    """
    side = side.strip().upper()
    if side not in VALID_SIDES:
        raise ValueError(
            f"Invalid side '{side}'. Must be one of: {', '.join(sorted(VALID_SIDES))}."
        )
    return side


def validate_order_type(order_type: str) -> str:
    """
    Validate order type.

    Returns:
        Uppercased order type string.

    Raises:
        ValueError: If order type is not supported.
    """
    order_type = order_type.strip().upper()
    if order_type not in VALID_ORDER_TYPES:
        raise ValueError(
            f"Invalid order type '{order_type}'. "
            f"Must be one of: {', '.join(sorted(VALID_ORDER_TYPES))}."
        )
    return order_type


def validate_quantity(quantity: str | float | Decimal) -> Decimal:
    """
    Validate and convert order quantity to Decimal.

    Returns:
        Positive Decimal quantity.

    Raises:
        ValueError: If quantity is non-numeric, zero, or out of range.
    """
    try:
        qty = Decimal(str(quantity))
    except InvalidOperation:
        raise ValueError(f"Quantity '{quantity}' is not a valid number.")

    if qty <= 0:
        raise ValueError(f"Quantity must be greater than zero, got {qty}.")
    if qty < MIN_QUANTITY:
        raise ValueError(f"Quantity {qty} is below the minimum allowed ({MIN_QUANTITY}).")
    if qty > MAX_QUANTITY:
        raise ValueError(f"Quantity {qty} exceeds the maximum allowed ({MAX_QUANTITY}).")

    return qty


def validate_price(price: str | float | Decimal | None, order_type: str) -> Optional[Decimal]:
    """
    Validate and convert price to Decimal.

    - For MARKET orders: price must be None (ignored).
    - For LIMIT / STOP_LIMIT orders: price is required and must be positive.

    Returns:
        Positive Decimal price, or None for MARKET orders.

    Raises:
        ValueError: If price requirements are not met.
    """
    order_type = order_type.strip().upper()

    if order_type == "MARKET":
        if price is not None:
            # Silently ignore price for market orders rather than error
            return None
        return None

    # LIMIT, STOP_LIMIT, STOP_MARKET (stop_price handled separately)
    if order_type in ("LIMIT", "STOP_LIMIT"):
        if price is None:
            raise ValueError(f"Price is required for {order_type} orders.")

        try:
            p = Decimal(str(price))
        except InvalidOperation:
            raise ValueError(f"Price '{price}' is not a valid number.")

        if p <= 0:
            raise ValueError(f"Price must be greater than zero, got {p}.")
        if p < MIN_PRICE:
            raise ValueError(f"Price {p} is below the minimum allowed ({MIN_PRICE}).")
        if p > MAX_PRICE:
            raise ValueError(f"Price {p} exceeds the maximum allowed ({MAX_PRICE}).")

        return p

    return None


def validate_stop_price(
    stop_price: str | float | Decimal | None, order_type: str
) -> Optional[Decimal]:
    """
    Validate stop price for STOP_MARKET and STOP_LIMIT orders.

    Returns:
        Positive Decimal stop price, or None if not applicable.

    Raises:
        ValueError: If stop price is required but missing/invalid.
    """
    order_type = order_type.strip().upper()

    if order_type not in ("STOP_MARKET", "STOP_LIMIT"):
        return None

    if stop_price is None:
        raise ValueError(f"Stop price is required for {order_type} orders.")

    try:
        sp = Decimal(str(stop_price))
    except InvalidOperation:
        raise ValueError(f"Stop price '{stop_price}' is not a valid number.")

    if sp <= 0:
        raise ValueError(f"Stop price must be greater than zero, got {sp}.")

    return sp


def validate_all(
    symbol: str,
    side: str,
    order_type: str,
    quantity: str | float | Decimal,
    price: Optional[str | float | Decimal] = None,
    stop_price: Optional[str | float | Decimal] = None,
) -> dict:
    """
    Run all validators and return a clean, validated parameter dictionary.

    Returns:
        dict with keys: symbol, side, order_type, quantity, price, stop_price.

    Raises:
        ValueError: On any validation failure (first failure encountered).
    """
    validated_symbol = validate_symbol(symbol)
    validated_side = validate_side(side)
    validated_type = validate_order_type(order_type)
    validated_qty = validate_quantity(quantity)
    validated_price = validate_price(price, validated_type)
    validated_stop = validate_stop_price(stop_price, validated_type)

    return {
        "symbol": validated_symbol,
        "side": validated_side,
        "order_type": validated_type,
        "quantity": validated_qty,
        "price": validated_price,
        "stop_price": validated_stop,
    }
