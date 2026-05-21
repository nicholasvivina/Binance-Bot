# Binance Futures Testnet Trading Bot

A clean, production-grade Python CLI application for placing orders on [Binance Futures Testnet (USDT-M)](https://testnet.binancefuture.com). Built with a strict separation between the API client layer and the CLI layer, structured logging, and comprehensive input validation.

---

## Features

| Capability | Detail |
|---|---|
| Order types | MARKET, LIMIT, STOP_MARKET, STOP_LIMIT (bonus) |
| Sides | BUY / SELL |
| CLI | `argparse`-based with confirmation prompts and coloured output |
| Logging | Structured rotating log file (`logs/trading_bot.log`) |
| Validation | Typed input validation with clear error messages |
| Error handling | Typed exceptions for API errors, network failures, and invalid input |
| Security | Credentials via environment variables / `.env` file — never hardcoded |
| Retries | Automatic retry on 5xx HTTP errors (3 attempts, exponential backoff) |
| Connectivity | `ping` command to verify testnet reachability |
| Account info | `account` command to display balances and open positions |

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py          # Package metadata
│   ├── client.py            # Binance REST API client (signing, retries, HTTP)
│   ├── orders.py            # Order placement logic + OrderResult dataclass
│   ├── validators.py        # Input validation for all parameters
│   ├── logging_config.py    # Rotating file + console logging setup
│   └── cli.py               # CLI entry point (argparse sub-commands)
├── logs/
│   └── trading_bot.log      # Auto-created on first run
├── .env.example             # Credential template
├── requirements.txt
└── README.md
```

---

## Setup

### 1. Prerequisites

- Python 3.9 or higher
- A [Binance Futures Testnet](https://testnet.binancefuture.com) account with generated API credentials

### 2. Clone / download the project

```bash
git clone https://github.com/your-username/trading_bot.git
cd trading_bot
```

### 3. Create a virtual environment (recommended)

```bash
python -m venv .venv

# macOS / Linux
source .venv/bin/activate

# Windows
.venv\Scripts\activate
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Configure API credentials

Copy the example file and fill in your testnet credentials:

```bash
cp .env.example .env
```

Edit `.env`:

```dotenv
BINANCE_API_KEY=your_testnet_api_key_here
BINANCE_API_SECRET=your_testnet_api_secret_here
```

> **Security note:** `.env` is listed in `.gitignore`. Never commit real credentials.

Alternatively, export them as shell environment variables:

```bash
export BINANCE_API_KEY="your_key"
export BINANCE_API_SECRET="your_secret"
```

---

## Running the Bot

All commands are run from the project root as a module:

```bash
python -m bot.cli <COMMAND> [OPTIONS]
```

### Check connectivity

```bash
python -m bot.cli ping
```

```
  ✓  Testnet is reachable.
```

### View account balances

```bash
python -m bot.cli account
```

---

## Placing Orders

### MARKET BUY

```bash
python -m bot.cli place \
  --symbol BTCUSDT \
  --side BUY \
  --type MARKET \
  --quantity 0.001
```

### MARKET SELL

```bash
python -m bot.cli place \
  --symbol ETHUSDT \
  --side SELL \
  --type MARKET \
  --quantity 0.01
```

### LIMIT BUY

```bash
python -m bot.cli place \
  --symbol BTCUSDT \
  --side BUY \
  --type LIMIT \
  --quantity 0.001 \
  --price 40000
```

### LIMIT SELL

```bash
python -m bot.cli place \
  --symbol BTCUSDT \
  --side SELL \
  --type LIMIT \
  --quantity 0.001 \
  --price 70000
```

### STOP_MARKET SELL (stop-loss example)

```bash
python -m bot.cli place \
  --symbol BTCUSDT \
  --side SELL \
  --type STOP_MARKET \
  --quantity 0.001 \
  --stop-price 38000
```

### STOP_LIMIT BUY (bonus order type)

```bash
python -m bot.cli place \
  --symbol BTCUSDT \
  --side BUY \
  --type STOP_LIMIT \
  --quantity 0.001 \
  --stop-price 60000 \
  --price 60500
```

### Skip confirmation prompt (useful for scripting)

```bash
python -m bot.cli place \
  --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001 \
  --yes
```

### Set time-in-force for LIMIT orders

```bash
# IOC: fill immediately or cancel remainder
python -m bot.cli place \
  --symbol BTCUSDT --side BUY --type LIMIT --quantity 0.001 \
  --price 40000 --time-in-force IOC
```

---

## CLI Reference

```
usage: trading_bot COMMAND [options]

Commands:
  place     Place a new order
  ping      Test connectivity to the testnet
  account   Show account balances and open positions

place options:
  --symbol, -s   SYMBOL   Trading pair (e.g. BTCUSDT)          [required]
  --side         SIDE     BUY or SELL                           [required]
  --type, -t     TYPE     MARKET | LIMIT | STOP_MARKET |        [required]
                          STOP_LIMIT
  --quantity, -q QTY      Order quantity in base asset          [required]
  --price, -p    PRICE    Limit price (required for LIMIT,
                          STOP_LIMIT)
  --stop-price   PRICE    Stop trigger (required for STOP_MARKET,
                          STOP_LIMIT)
  --time-in-force TIF     GTC (default) | IOC | FOK
  --yes, -y               Skip confirmation prompt
  --log-level    LEVEL    DEBUG | INFO | WARNING | ERROR
```

---

## Output Example

```
────────────────────────────────────────────────────────
  ORDER REQUEST SUMMARY
────────────────────────────────────────────────────────
  Symbol                BTCUSDT
  Side                  BUY
  Order Type            LIMIT
  Quantity              0.001
  Limit Price           40000

  Confirm order? [y/N]: y

────────────────────────────────────────────────────────
  ORDER RESPONSE
────────────────────────────────────────────────────────
  Order ID              4751912844
  Client OID            x-Wd9KpLmQ7R2nVjFoYcB
  Status                NEW
  Executed Qty          0
  Avg Price             Pending
  Limit Price           40000.00
  Time In Force         GTC

  ✓  Order submitted successfully!
```

---

## Logging

Logs are written to `logs/trading_bot.log` (auto-created). The file rotates at 10 MB and keeps 5 backups.

| Level | What's logged |
|-------|--------------|
| DEBUG | Full request params (excluding signature) and full response bodies |
| INFO  | Order lifecycle events, connectivity checks, credential loading |
| WARNING | Shown on console; e.g., retried requests |
| ERROR | Validation failures, API errors (with Binance error codes), network failures |

Log format:
```
2025-01-15 09:14:05 | INFO     | trading_bot.orders      | MARKET order placed | orderId=4751839201 status=FILLED
```

Sample log files for a MARKET order and a LIMIT order are included in `logs/trading_bot.log`.

---

## Architecture

```
CLI Layer (cli.py)
    │  Parses args, validates input, prints results
    ▼
Validation (validators.py)
    │  Checks types, ranges, business rules; returns clean dict
    ▼
Order Layer (orders.py)
    │  Builds API payloads, routes to correct handler, returns OrderResult
    ▼
Client Layer (client.py)
    │  Signs requests, handles HTTP, parses responses, raises typed exceptions
    ▼
Binance Futures Testnet API
```

### Key design decisions

- **`BinanceFuturesClient`** only knows about HTTP. It signs requests and raises `BinanceAPIError` or `BinanceNetworkError` — it does not know about business logic.
- **`orders.py`** translates validated parameters into Binance API payloads. It catches client exceptions and wraps them in `OrderResult`, so the CLI never handles raw exceptions.
- **`validators.py`** is stateless and pure — all functions take primitives and return clean values or raise `ValueError`. Easy to unit test in isolation.
- **`logging_config.py`** is called once at startup. Child loggers are acquired by name, keeping all log lines under the `trading_bot.*` namespace.

---

## Error Handling

| Scenario | Behaviour |
|---|---|
| Missing API credentials | Exit with a descriptive message before any API call |
| Invalid symbol / side / type | `ValueError` caught in CLI, prints error, exits 1 |
| Missing required price/stop | Caught in validators, descriptive message |
| Binance API error (e.g. -1121) | `BinanceAPIError` → logged + printed, exits 1 |
| Network timeout / connection refused | `BinanceNetworkError` → logged + printed, exits 1 |
| 5xx server errors | Auto-retried 3× before raising |

---

## Assumptions

1. **Testnet only.** The base URL is hardcoded to `https://testnet.binancefuture.com`. To use mainnet, change `TESTNET_BASE_URL` in `client.py` — but be very careful.
2. **USDT-M Futures.** The `/fapi/` endpoints are used throughout. This bot does not support COIN-M futures (`/dapi/`).
3. **One-way position mode.** Orders are placed with `positionSide=BOTH` implicitly (the default). Hedge mode is not supported.
4. **No bracket orders or OCO.** The bonus order type added is STOP_LIMIT. OCO is not supported in Futures (only in Spot).
5. **`python-dotenv` is optional.** If not installed, credentials must be set as shell environment variables.

---

## Dependencies

| Package | Version | Purpose |
|---|---|---|
| `requests` | ≥2.31.0 | HTTP client with retry adapter |
| `urllib3` | ≥2.0.0 | Connection pooling (requests dependency) |
| `python-dotenv` | ≥1.0.0 | Optional `.env` file loading |

All from the standard library: `hashlib`, `hmac`, `logging`, `argparse`, `decimal`, `dataclasses`.

---

## License

MIT
