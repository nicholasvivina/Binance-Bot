"""
CLI entry point for the Binance Futures Trading Bot.

Supports placing MARKET, LIMIT, and STOP orders via command-line arguments.
API credentials are read from environment variables or a .env file.

Usage examples:
    # Market BUY
    python -m bot.cli place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

    # Limit SELL
    python -m bot.cli place --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 70000

    # Stop-Limit BUY (bonus order type)
    python -m bot.cli place --symbol BTCUSDT --side BUY --type STOP_LIMIT \\
        --quantity 0.001 --stop-price 60000 --price 60500

    # Check connectivity
    python -m bot.cli ping

    # Account info
    python -m bot.cli account
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

# ── Optional .env support (graceful if python-dotenv not installed) ───────────
try:
    from dotenv import load_dotenv
    _env_path = Path(__file__).parent.parent / ".env"
    if _env_path.exists():
        load_dotenv(_env_path)
except ImportError:
    pass  # python-dotenv is optional

from .client import BinanceFuturesClient, BinanceAPIError, BinanceNetworkError
from .logging_config import setup_logging, get_logger
from .orders import dispatch_order, OrderResult
from .validators import validate_all

# ── Logging is set up before anything else ────────────────────────────────────
logger = setup_logging()
log = get_logger("cli")


# ── Pretty print helpers ──────────────────────────────────────────────────────

RESET  = "\033[0m"
BOLD   = "\033[1m"
GREEN  = "\033[92m"
RED    = "\033[91m"
YELLOW = "\033[93m"
CYAN   = "\033[96m"
DIM    = "\033[2m"


def _header(text: str) -> None:
    print(f"\n{BOLD}{CYAN}{'─' * 56}{RESET}")
    print(f"{BOLD}{CYAN}  {text}{RESET}")
    print(f"{BOLD}{CYAN}{'─' * 56}{RESET}")


def _row(label: str, value: str, colour: str = RESET) -> None:
    print(f"  {DIM}{label:<22}{RESET}{colour}{value}{RESET}")


def _print_order_request(params: dict) -> None:
    _header("ORDER REQUEST SUMMARY")
    _row("Symbol",     params["symbol"])
    _row("Side",       params["side"],       GREEN if params["side"] == "BUY" else RED)
    _row("Order Type", params["order_type"])
    _row("Quantity",   str(params["quantity"]))
    if params.get("price"):
        _row("Limit Price", str(params["price"]))
    if params.get("stop_price"):
        _row("Stop Price",  str(params["stop_price"]))


def _print_order_result(result: OrderResult) -> None:
    if result.success:
        _header("ORDER RESPONSE")
        _row("Order ID",      str(result.order_id))
        _row("Client OID",    result.client_order_id or "N/A")
        _row("Status",        result.status or "N/A",
             GREEN if result.is_filled() else YELLOW)
        _row("Executed Qty",  result.executed_qty or "0")
        _row("Avg Price",     result.avg_price if result.avg_price and result.avg_price not in ("0", "0.00", "0.0000") else "Pending")
        if result.price and result.price not in ("0", "0.00", "0.0000"):
            _row("Limit Price",  result.price)
        if result.stop_price and result.stop_price not in ("0", "0.00", "0.0000"):
            _row("Stop Price",   result.stop_price)
        if result.time_in_force:
            _row("Time In Force", result.time_in_force)
        print(f"\n  {GREEN}{BOLD}✓  Order submitted successfully!{RESET}\n")
    else:
        _header("ORDER FAILED")
        msg = result.error_message or "Unknown error"
        code = f" (code: {result.error_code})" if result.error_code else ""
        _row("Error", f"{msg}{code}", RED)
        print(f"\n  {RED}{BOLD}✗  Order was NOT placed.{RESET}\n")


# ── Credential loader ─────────────────────────────────────────────────────────


def _load_credentials() -> tuple[str, str]:
    """
    Load API credentials from environment variables.

    Reads BINANCE_API_KEY and BINANCE_API_SECRET.
    Raises SystemExit if either is missing.
    """
    api_key = os.getenv("BINANCE_API_KEY", "").strip()
    api_secret = os.getenv("BINANCE_API_SECRET", "").strip()

    if not api_key or not api_secret:
        print(
            f"\n{RED}{BOLD}ERROR:{RESET} API credentials not found.\n"
            "  Set the following environment variables (or add them to a .env file):\n"
            f"  {YELLOW}  BINANCE_API_KEY=<your_key>\n"
            f"  BINANCE_API_SECRET=<your_secret>{RESET}\n"
        )
        log.error("Missing BINANCE_API_KEY or BINANCE_API_SECRET environment variables.")
        sys.exit(1)

    return api_key, api_secret


# ── Sub-command handlers ───────────────────────────────────────────────────────


def cmd_place(args: argparse.Namespace) -> None:
    """Handle the 'place' sub-command."""
    log.info(
        "CLI: place command | symbol=%s side=%s type=%s qty=%s",
        args.symbol, args.side, args.type, args.quantity,
    )

    # ── Validate inputs ───────────────────────────────────────────────────
    try:
        validated = validate_all(
            symbol=args.symbol,
            side=args.side,
            order_type=args.type,
            quantity=args.quantity,
            price=args.price,
            stop_price=args.stop_price,
        )
    except ValueError as exc:
        print(f"\n{RED}{BOLD}Validation Error:{RESET} {exc}\n")
        log.error("Input validation failed: %s", exc)
        sys.exit(1)

    _print_order_request(validated)

    # ── Confirm prompt (skippable with --yes) ─────────────────────────────
    if not args.yes:
        try:
            confirm = input(f"\n  {YELLOW}Confirm order? [y/N]: {RESET}").strip().lower()
        except (KeyboardInterrupt, EOFError):
            print(f"\n{YELLOW}Cancelled.{RESET}\n")
            sys.exit(0)

        if confirm not in ("y", "yes"):
            print(f"\n{YELLOW}Order cancelled by user.{RESET}\n")
            log.info("Order cancelled by user at confirmation prompt.")
            sys.exit(0)

    # ── Build client and dispatch order ───────────────────────────────────
    api_key, api_secret = _load_credentials()

    try:
        client = BinanceFuturesClient(api_key=api_key, api_secret=api_secret)
    except ValueError as exc:
        print(f"\n{RED}{BOLD}Client Error:{RESET} {exc}\n")
        sys.exit(1)

    result = dispatch_order(
        client=client,
        symbol=validated["symbol"],
        side=validated["side"],
        order_type=validated["order_type"],
        quantity=validated["quantity"],
        price=validated["price"],
        stop_price=validated["stop_price"],
        time_in_force=args.time_in_force,
    )

    _print_order_result(result)
    sys.exit(0 if result.success else 1)


def cmd_ping(args: argparse.Namespace) -> None:
    """Handle the 'ping' sub-command."""
    api_key, api_secret = _load_credentials()
    client = BinanceFuturesClient(api_key=api_key, api_secret=api_secret)
    ok = client.test_connectivity()
    if ok:
        print(f"\n  {GREEN}{BOLD}✓  Testnet is reachable.{RESET}\n")
    else:
        print(f"\n  {RED}{BOLD}✗  Cannot reach testnet.{RESET}\n")
        sys.exit(1)


def cmd_account(args: argparse.Namespace) -> None:
    """Handle the 'account' sub-command — print USDT balance and open positions."""
    api_key, api_secret = _load_credentials()
    client = BinanceFuturesClient(api_key=api_key, api_secret=api_secret)

    try:
        info = client.get_account_info()
    except (BinanceAPIError, BinanceNetworkError) as exc:
        print(f"\n{RED}{BOLD}Error:{RESET} {exc}\n")
        sys.exit(1)

    _header("ACCOUNT INFO")

    # ── Wallet balances ───────────────────────────────────────────────────
    assets = info.get("assets", [])
    printed_any = False
    for asset in assets:
        wallet = float(asset.get("walletBalance", 0))
        if wallet > 0:
            _row(
                asset.get("asset", "?"),
                f"{wallet:.4f}  (unrealised PnL: {float(asset.get('unrealizedProfit', 0)):+.4f})",
            )
            printed_any = True
    if not printed_any:
        _row("Balance", "No funded assets found.")

    # ── Open positions ────────────────────────────────────────────────────
    positions = [p for p in info.get("positions", []) if float(p.get("positionAmt", 0)) != 0]
    if positions:
        print(f"\n  {BOLD}Open Positions:{RESET}")
        for pos in positions:
            _row(
                pos.get("symbol", "?"),
                f"amt={pos.get('positionAmt')}  entryPrice={pos.get('entryPrice')}  "
                f"pnl={float(pos.get('unrealizedProfit', 0)):+.4f}",
            )

    print()


# ── Argument parser ───────────────────────────────────────────────────────────


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description="Binance Futures Testnet Trading Bot",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  Place a MARKET BUY:
    python -m bot.cli place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

  Place a LIMIT SELL:
    python -m bot.cli place --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 70000

  Place a STOP_LIMIT BUY:
    python -m bot.cli place --symbol BTCUSDT --side BUY --type STOP_LIMIT \\
        --quantity 0.001 --stop-price 60000 --price 60500

  Check connectivity:
    python -m bot.cli ping

  View account balances:
    python -m bot.cli account
""",
    )

    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND")
    subparsers.required = True

    # ── place ──────────────────────────────────────────────────────────────
    place_parser = subparsers.add_parser(
        "place",
        help="Place a new order",
        description="Place a MARKET, LIMIT, or STOP order on Binance Futures Testnet.",
    )
    place_parser.add_argument(
        "--symbol", "-s",
        required=True,
        metavar="SYMBOL",
        help="Trading pair, e.g. BTCUSDT",
    )
    place_parser.add_argument(
        "--side",
        required=True,
        choices=["BUY", "SELL"],
        metavar="SIDE",
        help="Order side: BUY or SELL",
    )
    place_parser.add_argument(
        "--type", "-t",
        required=True,
        dest="type",
        choices=["MARKET", "LIMIT", "STOP_MARKET", "STOP_LIMIT"],
        metavar="TYPE",
        help="Order type: MARKET | LIMIT | STOP_MARKET | STOP_LIMIT",
    )
    place_parser.add_argument(
        "--quantity", "-q",
        required=True,
        metavar="QTY",
        help="Order quantity in base asset",
    )
    place_parser.add_argument(
        "--price", "-p",
        default=None,
        metavar="PRICE",
        help="Limit price (required for LIMIT and STOP_LIMIT orders)",
    )
    place_parser.add_argument(
        "--stop-price",
        default=None,
        metavar="STOP_PRICE",
        dest="stop_price",
        help="Stop trigger price (required for STOP_MARKET and STOP_LIMIT orders)",
    )
    place_parser.add_argument(
        "--time-in-force",
        default="GTC",
        choices=["GTC", "IOC", "FOK"],
        dest="time_in_force",
        metavar="TIF",
        help="Time in force for LIMIT orders: GTC (default) | IOC | FOK",
    )
    place_parser.add_argument(
        "--yes", "-y",
        action="store_true",
        help="Skip confirmation prompt",
    )
    place_parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        dest="log_level",
        metavar="LEVEL",
        help="Log verbosity level (default: INFO)",
    )
    place_parser.set_defaults(func=cmd_place)

    # ── ping ───────────────────────────────────────────────────────────────
    ping_parser = subparsers.add_parser("ping", help="Test connectivity to the testnet")
    ping_parser.set_defaults(func=cmd_ping)

    # ── account ────────────────────────────────────────────────────────────
    account_parser = subparsers.add_parser("account", help="Show account balances and positions")
    account_parser.set_defaults(func=cmd_account)

    return parser


# ── Main ──────────────────────────────────────────────────────────────────────


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    # Re-configure log level if specified
    if hasattr(args, "log_level"):
        setup_logging(args.log_level)

    args.func(args)


if __name__ == "__main__":
    main()
