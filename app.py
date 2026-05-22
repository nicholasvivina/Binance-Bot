"""
Binance Futures Testnet — Streamlit Trading Dashboard
======================================================
A full-featured web UI for placing and monitoring orders on Binance Futures Testnet.

Run with:
    streamlit run app.py
"""

import streamlit as st
import os
import time
import json
from decimal import Decimal
from datetime import datetime
from pathlib import Path

# ── Page config (must be first Streamlit call) ────────────────────────────────
st.set_page_config(
    page_title="Futures Testnet Trader",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Local imports ─────────────────────────────────────────────────────────────
from client import BinanceFuturesClient, BinanceAPIError, BinanceNetworkError
from orders import dispatch_order, OrderResult
from validators import validate_all
from logging_config import setup_logging

setup_logging()

# ── Global CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Mono:wght@400;700&family=DM+Sans:wght@300;400;500;600&display=swap');

:root {
    --bg:        #0d0f14;
    --surface:   #151820;
    --card:      #1a1e2a;
    --border:    #252a38;
    --accent:    #f0b90b;
    --green:     #0ecb81;
    --red:       #f6465d;
    --blue:      #1890ff;
    --muted:     #5a6178;
    --text:      #e8ecf4;
    --subtext:   #8b92a8;
}

html, body, [class*="css"] {
    font-family: 'DM Sans', sans-serif;
    background-color: var(--bg) !important;
    color: var(--text) !important;
}

/* ── Sidebar ── */
[data-testid="stSidebar"] {
    background-color: var(--surface) !important;
    border-right: 1px solid var(--border);
}
[data-testid="stSidebar"] .stMarkdown h1,
[data-testid="stSidebar"] .stMarkdown h2,
[data-testid="stSidebar"] .stMarkdown h3 {
    color: var(--accent) !important;
    font-family: 'Space Mono', monospace;
    font-size: 0.75rem;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    border-bottom: 1px solid var(--border);
    padding-bottom: 0.4rem;
    margin-top: 1.2rem;
}

/* ── Main area ── */
.main .block-container {
    background-color: var(--bg) !important;
    padding-top: 1.5rem;
    max-width: 1400px;
}

/* ── Metric cards ── */
.metric-card {
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 18px 22px;
    margin-bottom: 12px;
    position: relative;
    overflow: hidden;
}
.metric-card::before {
    content: '';
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 2px;
    background: linear-gradient(90deg, var(--accent), transparent);
}
.metric-label {
    font-size: 0.7rem;
    color: var(--subtext);
    text-transform: uppercase;
    letter-spacing: 0.1em;
    font-family: 'Space Mono', monospace;
    margin-bottom: 6px;
}
.metric-value {
    font-size: 1.5rem;
    font-weight: 600;
    color: var(--text);
    font-family: 'Space Mono', monospace;
}
.metric-sub {
    font-size: 0.72rem;
    color: var(--subtext);
    margin-top: 4px;
}
.metric-green { color: var(--green) !important; }
.metric-red   { color: var(--red) !important; }
.metric-amber { color: var(--accent) !important; }

/* ── Section headers ── */
.section-header {
    font-family: 'Space Mono', monospace;
    font-size: 0.68rem;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--subtext);
    border-bottom: 1px solid var(--border);
    padding-bottom: 8px;
    margin: 20px 0 14px;
}

/* ── Order card ── */
.order-card {
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 16px 20px;
    margin-bottom: 10px;
    transition: border-color 0.2s;
}
.order-card:hover { border-color: var(--accent); }
.order-badge {
    display: inline-block;
    padding: 2px 10px;
    border-radius: 20px;
    font-size: 0.68rem;
    font-family: 'Space Mono', monospace;
    font-weight: 700;
    letter-spacing: 0.06em;
}
.badge-buy    { background: rgba(14,203,129,0.15); color: var(--green); }
.badge-sell   { background: rgba(246,70,93,0.15);  color: var(--red); }
.badge-filled { background: rgba(14,203,129,0.15); color: var(--green); }
.badge-new    { background: rgba(24,144,255,0.15); color: var(--blue); }
.badge-cancel { background: rgba(90,97,120,0.15);  color: var(--muted); }

/* ── Order form ── */
.order-panel {
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 24px;
}

/* ── Price ticker ── */
.price-ticker {
    font-family: 'Space Mono', monospace;
    font-size: 2.2rem;
    font-weight: 700;
    line-height: 1;
}

/* ── Streamlit widget overrides ── */
.stTextInput > div > div > input,
.stNumberInput > div > div > input,
.stSelectbox > div > div > div {
    background-color: var(--surface) !important;
    border: 1px solid var(--border) !important;
    color: var(--text) !important;
    border-radius: 8px !important;
    font-family: 'DM Sans', sans-serif !important;
}
.stTextInput > div > div > input:focus,
.stNumberInput > div > div > input:focus {
    border-color: var(--accent) !important;
    box-shadow: 0 0 0 2px rgba(240,185,11,0.15) !important;
}

/* Button overrides */
.stButton > button {
    border-radius: 8px !important;
    font-family: 'DM Sans', sans-serif !important;
    font-weight: 600 !important;
    transition: all 0.2s !important;
    border: none !important;
}
.stButton > button:hover {
    transform: translateY(-1px) !important;
    box-shadow: 0 4px 16px rgba(0,0,0,0.3) !important;
}

/* Tabs */
.stTabs [data-baseweb="tab-list"] {
    background-color: var(--surface) !important;
    border-radius: 8px;
    padding: 4px;
    gap: 4px;
    border-bottom: none !important;
}
.stTabs [data-baseweb="tab"] {
    background: transparent !important;
    border-radius: 6px !important;
    color: var(--subtext) !important;
    font-family: 'DM Sans', sans-serif !important;
    font-weight: 500 !important;
    border: none !important;
}
.stTabs [aria-selected="true"] {
    background: var(--card) !important;
    color: var(--text) !important;
}
.stTabs [data-baseweb="tab-panel"] {
    padding-top: 16px !important;
}

/* Alerts */
.stAlert {
    border-radius: 10px !important;
    border: none !important;
}
div[data-testid="stStatusWidget"] { display: none; }

/* Divider */
hr { border-color: var(--border) !important; }

/* Log area */
.log-box {
    background: #0a0c10;
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 16px;
    font-family: 'Space Mono', monospace;
    font-size: 0.72rem;
    color: #7c9a6e;
    max-height: 360px;
    overflow-y: auto;
    white-space: pre-wrap;
    line-height: 1.7;
}

/* Connection badge */
.conn-dot {
    display: inline-block;
    width: 8px; height: 8px;
    border-radius: 50%;
    margin-right: 6px;
    animation: pulse 2s infinite;
}
.conn-dot.green { background: var(--green); box-shadow: 0 0 6px var(--green); }
.conn-dot.red   { background: var(--red);   box-shadow: 0 0 6px var(--red); }
@keyframes pulse {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.4; }
}

/* Hide streamlit branding */
#MainMenu, footer, header { visibility: hidden; }
</style>
""", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════════
# Session state init
# ═══════════════════════════════════════════════════════════════════════════════

def init_state():
    defaults = {
        "client":        None,
        "connected":     False,
        "order_history": [],   # list of OrderResult dicts
        "last_price":    None,
        "account_info":  None,
        "api_key":       "",
        "api_secret":    "",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

init_state()


# ═══════════════════════════════════════════════════════════════════════════════
# Helper utilities
# ═══════════════════════════════════════════════════════════════════════════════

def get_client() -> BinanceFuturesClient | None:
    return st.session_state.client


def fmt_num(val, decimals=4):
    try:
        return f"{float(val):,.{decimals}f}"
    except Exception:
        return str(val) if val else "—"


def side_badge(side: str) -> str:
    cls = "badge-buy" if side == "BUY" else "badge-sell"
    return f'<span class="order-badge {cls}">{side}</span>'


def status_badge(status: str) -> str:
    cls = {"FILLED": "badge-filled", "NEW": "badge-new", "CANCELED": "badge-cancel"}.get(status, "badge-new")
    return f'<span class="order-badge {cls}">{status}</span>'


def fetch_price(symbol: str) -> str | None:
    client = get_client()
    if not client:
        return None
    try:
        data = client.get_ticker_price(symbol)
        return data.get("price")
    except Exception:
        return None


def fetch_account() -> dict | None:
    client = get_client()
    if not client:
        return None
    try:
        return client.get_account_info()
    except Exception:
        return None


def read_log_tail(n=60) -> str:
    log_path = Path("logs/trading_bot.log")
    if not log_path.exists():
        return "No log file found yet."
    try:
        lines = log_path.read_text(encoding="utf-8").splitlines()
        return "\n".join(lines[-n:])
    except Exception as e:
        return f"Could not read log: {e}"


# ═══════════════════════════════════════════════════════════════════════════════
# Sidebar — Credentials & Connection
# ═══════════════════════════════════════════════════════════════════════════════

with st.sidebar:
    # Logo / title
    st.markdown("""
    <div style="padding: 8px 0 16px;">
        <div style="font-family:'Space Mono',monospace; font-size:1.05rem; font-weight:700;
                    color:#f0b90b; letter-spacing:0.04em;">
            ◈ FUTURES TRADER
        </div>
        <div style="font-size:0.7rem; color:#5a6178; margin-top:2px; font-family:'Space Mono',monospace;">
            TESTNET · USDT-M
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Connection status
    if st.session_state.connected:
        st.markdown('<div><span class="conn-dot green"></span><span style="font-size:0.8rem;color:#0ecb81;">Connected to Testnet</span></div>', unsafe_allow_html=True)
    else:
        st.markdown('<div><span class="conn-dot red"></span><span style="font-size:0.8rem;color:#5a6178;">Not Connected</span></div>', unsafe_allow_html=True)

    st.markdown("### API Credentials")

    api_key = st.text_input(
        "API Key",
        value=st.session_state.api_key,
        type="password",
        placeholder="Paste your testnet API key",
        help="From testnet.binancefuture.com → Profile → API Key",
    )
    api_secret = st.text_input(
        "API Secret",
        value=st.session_state.api_secret,
        type="password",
        placeholder="Paste your testnet API secret",
    )

    col1, col2 = st.columns(2)
    with col1:
        if st.button("🔌 Connect", use_container_width=True):
            if not api_key.strip() or not api_secret.strip():
                st.error("Both fields are required.")
            else:
                with st.spinner("Connecting…"):
                    try:
                        client = BinanceFuturesClient(
                            api_key=api_key.strip(),
                            api_secret=api_secret.strip(),
                        )
                        ok = client.test_connectivity()
                        if ok:
                            st.session_state.client = client
                            st.session_state.connected = True
                            st.session_state.api_key = api_key.strip()
                            st.session_state.api_secret = api_secret.strip()
                            st.session_state.account_info = fetch_account()
                            st.success("Connected!")
                            time.sleep(0.6)
                            st.rerun()
                        else:
                            st.error("Ping failed. Check URL / credentials.")
                    except Exception as e:
                        st.error(f"Error: {e}")
    with col2:
        if st.button("✕ Disconnect", use_container_width=True):
            st.session_state.client = None
            st.session_state.connected = False
            st.session_state.account_info = None
            st.rerun()

    # Account balances in sidebar
    if st.session_state.connected and st.session_state.account_info:
        st.markdown("### Account Balances")
        info = st.session_state.account_info
        assets = [a for a in info.get("assets", []) if float(a.get("walletBalance", 0)) > 0]
        if assets:
            for asset in assets[:5]:
                wallet = float(asset.get("walletBalance", 0))
                pnl    = float(asset.get("unrealizedProfit", 0))
                pnl_color = "#0ecb81" if pnl >= 0 else "#f6465d"
                st.markdown(f"""
                <div style="display:flex;justify-content:space-between;align-items:center;
                            padding:8px 10px;background:#1a1e2a;border-radius:7px;margin-bottom:6px;">
                    <span style="font-family:'Space Mono',monospace;font-size:0.78rem;color:#8b92a8;">
                        {asset.get('asset','?')}
                    </span>
                    <div style="text-align:right;">
                        <div style="font-family:'Space Mono',monospace;font-size:0.88rem;font-weight:600;">
                            {wallet:,.2f}
                        </div>
                        <div style="font-size:0.68rem;color:{pnl_color};">
                            PnL {pnl:+.4f}
                        </div>
                    </div>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.caption("No funded assets. Use the Faucet on testnet.")

        if st.button("↻ Refresh Account", use_container_width=True):
            st.session_state.account_info = fetch_account()
            st.rerun()

    st.markdown("---")
    st.markdown("""
    <div style="font-size:0.65rem;color:#5a6178;line-height:1.8;font-family:'Space Mono',monospace;">
    ⚠ TESTNET ONLY<br>
    No real funds involved.<br>
    <a href="https://testnet.binancefuture.com" target="_blank"
       style="color:#f0b90b;text-decoration:none;">
        testnet.binancefuture.com
    </a>
    </div>
    """, unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════════
# Main content
# ═══════════════════════════════════════════════════════════════════════════════

# ── Top bar ───────────────────────────────────────────────────────────────────
st.markdown("""
<div style="display:flex;align-items:baseline;gap:16px;margin-bottom:4px;">
    <span style="font-family:'Space Mono',monospace;font-size:1.4rem;font-weight:700;color:#e8ecf4;">
        Trading Dashboard
    </span>
    <span style="font-size:0.7rem;font-family:'Space Mono',monospace;color:#5a6178;
                 background:#151820;border:1px solid #252a38;border-radius:20px;padding:2px 10px;">
        USDT-M FUTURES · TESTNET
    </span>
</div>
<div style="font-size:0.8rem;color:#5a6178;margin-bottom:20px;">
    Place market and limit orders, track positions, and monitor your testnet account.
</div>
""", unsafe_allow_html=True)

if not st.session_state.connected:
    st.markdown("""
    <div style="background:#1a1e2a;border:1px solid #252a38;border-radius:12px;
                padding:40px;text-align:center;margin-top:20px;">
        <div style="font-size:2.5rem;margin-bottom:12px;">🔌</div>
        <div style="font-family:'Space Mono',monospace;font-size:1rem;color:#8b92a8;margin-bottom:8px;">
            Not connected to testnet
        </div>
        <div style="font-size:0.85rem;color:#5a6178;">
            Enter your API credentials in the sidebar and click Connect.
        </div>
    </div>
    """, unsafe_allow_html=True)
    st.stop()

# ═══════════════════════════════════════════════════════════════════════════════
# Tabs
# ═══════════════════════════════════════════════════════════════════════════════

tab_trade, tab_positions, tab_history, tab_logs = st.tabs([
    "⚡  Place Order",
    "📊  Positions",
    "📋  Order History",
    "📄  Logs",
])


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 1 — Place Order
# ═══════════════════════════════════════════════════════════════════════════════

with tab_trade:
    col_form, col_info = st.columns([1.1, 0.9], gap="large")

    # ── Left: order form ──────────────────────────────────────────────────────
    with col_form:
        st.markdown('<div class="section-header">New Order</div>', unsafe_allow_html=True)
        st.markdown('<div class="order-panel">', unsafe_allow_html=True)

        # Symbol + fetch price
        sym_col, price_col = st.columns([2, 1])
        with sym_col:
            symbol = st.text_input(
                "Symbol",
                value="BTCUSDT",
                placeholder="BTCUSDT",
                help="e.g. BTCUSDT, ETHUSDT, BNBUSDT",
            ).strip().upper()
        with price_col:
            st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
            if st.button("Get Price", use_container_width=True):
                price_val = fetch_price(symbol)
                if price_val:
                    st.session_state.last_price = (symbol, price_val)
                else:
                    st.session_state.last_price = (symbol, "N/A")

        # Live price display
        if st.session_state.last_price:
            lp_sym, lp_val = st.session_state.last_price
            if lp_sym == symbol and lp_val != "N/A":
                st.markdown(f"""
                <div style="background:#0d0f14;border:1px solid #252a38;border-radius:8px;
                            padding:12px 16px;margin-bottom:12px;">
                    <div class="metric-label">{lp_sym} Mark Price</div>
                    <div class="price-ticker metric-amber">${float(lp_val):,.2f}</div>
                </div>
                """, unsafe_allow_html=True)

        # Side selector
        st.markdown("<div style='height:4px'></div>", unsafe_allow_html=True)
        side = st.radio(
            "Side",
            ["BUY", "SELL"],
            horizontal=True,
            help="BUY to go long, SELL to go short",
        )

        # Order type
        order_type = st.selectbox(
            "Order Type",
            ["MARKET", "LIMIT", "STOP_MARKET", "STOP_LIMIT"],
            help="MARKET: fills immediately at best price | LIMIT: fills at your price | STOP_*: triggers at stop price",
        )

        # Quantity
        quantity = st.number_input(
            "Quantity (base asset)",
            min_value=0.001,
            value=0.001,
            step=0.001,
            format="%.3f",
            help="Amount of base asset (e.g. BTC for BTCUSDT)",
        )

        # Conditional price fields
        price_val_input = None
        stop_price_input = None

        if order_type in ("LIMIT", "STOP_LIMIT"):
            price_val_input = st.number_input(
                "Limit Price (USDT)",
                min_value=0.01,
                value=float(st.session_state.last_price[1])
                      if st.session_state.last_price and st.session_state.last_price[0] == symbol
                         and st.session_state.last_price[1] not in ("N/A", None)
                      else 40000.0,
                step=10.0,
                format="%.2f",
                help="Your desired fill price",
            )

        if order_type in ("STOP_MARKET", "STOP_LIMIT"):
            stop_price_input = st.number_input(
                "Stop Trigger Price (USDT)",
                min_value=0.01,
                value=38000.0,
                step=10.0,
                format="%.2f",
                help="Order activates when price crosses this level",
            )

        # Time in force (LIMIT only)
        tif = "GTC"
        if order_type in ("LIMIT", "STOP_LIMIT"):
            tif = st.selectbox(
                "Time In Force",
                ["GTC", "IOC", "FOK"],
                help="GTC: Good Till Cancel | IOC: Immediate or Cancel | FOK: Fill or Kill",
            )

        st.markdown("---")

        # Order summary preview
        st.markdown(f"""
        <div style="background:#0d0f14;border-radius:8px;padding:14px 16px;margin-bottom:16px;
                    border:1px dashed #252a38;">
            <div class="metric-label" style="margin-bottom:8px;">Order Preview</div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px;font-size:0.82rem;">
                <span style="color:#5a6178;">Symbol</span>
                <span style="font-family:'Space Mono',monospace;text-align:right;">{symbol}</span>
                <span style="color:#5a6178;">Side</span>
                <span style="font-family:'Space Mono',monospace;text-align:right;
                      color:{'#0ecb81' if side=='BUY' else '#f6465d'};">{side}</span>
                <span style="color:#5a6178;">Type</span>
                <span style="font-family:'Space Mono',monospace;text-align:right;">{order_type}</span>
                <span style="color:#5a6178;">Quantity</span>
                <span style="font-family:'Space Mono',monospace;text-align:right;">{quantity:.3f}</span>
                {f'<span style="color:#5a6178;">Limit Price</span><span style="font-family:Space Mono,monospace;text-align:right;">${price_val_input:,.2f}</span>' if price_val_input else ''}
                {f'<span style="color:#5a6178;">Stop Price</span><span style="font-family:Space Mono,monospace;text-align:right;">${stop_price_input:,.2f}</span>' if stop_price_input else ''}
            </div>
        </div>
        """, unsafe_allow_html=True)

        # Submit button
        btn_color = "#0ecb81" if side == "BUY" else "#f6465d"
        btn_label = f"{'▲' if side == 'BUY' else '▼'}  Place {side} {order_type}"

        if st.button(btn_label, use_container_width=True, type="primary"):
            with st.spinner("Submitting order…"):
                try:
                    validated = validate_all(
                        symbol=symbol,
                        side=side,
                        order_type=order_type,
                        quantity=str(quantity),
                        price=str(price_val_input) if price_val_input else None,
                        stop_price=str(stop_price_input) if stop_price_input else None,
                    )

                    result = dispatch_order(
                        client=get_client(),
                        symbol=validated["symbol"],
                        side=validated["side"],
                        order_type=validated["order_type"],
                        quantity=validated["quantity"],
                        price=validated["price"],
                        stop_price=validated["stop_price"],
                        time_in_force=tif,
                    )

                    # Store in history
                    st.session_state.order_history.insert(0, {
                        "timestamp":    datetime.now().strftime("%H:%M:%S"),
                        "symbol":       validated["symbol"],
                        "side":         validated["side"],
                        "type":         validated["order_type"],
                        "qty":          str(validated["quantity"]),
                        "price":        str(validated["price"]) if validated["price"] else None,
                        "stop_price":   str(validated["stop_price"]) if validated["stop_price"] else None,
                        "order_id":     result.order_id,
                        "status":       result.status,
                        "executed_qty": result.executed_qty,
                        "avg_price":    result.avg_price,
                        "success":      result.success,
                        "error":        result.error_message,
                        "error_code":   result.error_code,
                    })

                    # Refresh account after order
                    st.session_state.account_info = fetch_account()

                    if result.success:
                        st.success(f"✓ Order placed! ID: {result.order_id} · Status: {result.status}")
                    else:
                        err = result.error_message or "Unknown error"
                        code = f" (code {result.error_code})" if result.error_code else ""
                        st.error(f"✗ Order failed: {err}{code}")

                except ValueError as e:
                    st.error(f"Validation error: {e}")
                except Exception as e:
                    st.error(f"Unexpected error: {e}")

        st.markdown('</div>', unsafe_allow_html=True)

    # ── Right: info panels ────────────────────────────────────────────────────
    with col_info:
        st.markdown('<div class="section-header">Quick Stats</div>', unsafe_allow_html=True)

        # Account totals
        info = st.session_state.account_info
        if info:
            total_wallet = sum(float(a.get("walletBalance", 0)) for a in info.get("assets", []))
            total_margin = float(info.get("totalInitialMargin", 0))
            total_pnl    = float(info.get("totalUnrealizedProfit", 0))
            avail_margin = float(info.get("availableBalance", 0))

            pnl_color = "metric-green" if total_pnl >= 0 else "metric-red"

            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-label">Total Wallet Balance</div>
                <div class="metric-value metric-amber">{total_wallet:,.2f} <span style="font-size:0.8rem">USDT</span></div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Unrealized PnL</div>
                <div class="metric-value {pnl_color}">{total_pnl:+,.4f} <span style="font-size:0.8rem">USDT</span></div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Available Balance</div>
                <div class="metric-value">{avail_margin:,.2f} <span style="font-size:0.8rem">USDT</span></div>
                <div class="metric-sub">Margin used: {total_margin:,.2f} USDT</div>
            </div>
            """, unsafe_allow_html=True)
        else:
            st.info("Account data unavailable.")

        # Recent order (last result)
        if st.session_state.order_history:
            st.markdown('<div class="section-header" style="margin-top:24px;">Last Order Result</div>', unsafe_allow_html=True)
            last = st.session_state.order_history[0]
            success_color = "#0ecb81" if last["success"] else "#f6465d"
            success_icon  = "✓" if last["success"] else "✗"

            st.markdown(f"""
            <div class="order-card" style="border-color:{'#0ecb81' if last['success'] else '#f6465d'}40;">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
                    <div>
                        {side_badge(last['side'])}
                        <span style="font-family:'Space Mono',monospace;font-size:0.9rem;margin-left:8px;font-weight:600;">
                            {last['symbol']}
                        </span>
                    </div>
                    <div style="font-size:0.72rem;color:#5a6178;font-family:'Space Mono',monospace;">
                        {last['timestamp']}
                    </div>
                </div>
                <div style="display:grid;grid-template-columns:1fr 1fr;gap:4px 16px;font-size:0.8rem;">
                    <span style="color:#5a6178;">Order ID</span>
                    <span style="font-family:'Space Mono',monospace;">{last.get('order_id') or '—'}</span>
                    <span style="color:#5a6178;">Type</span>
                    <span style="font-family:'Space Mono',monospace;">{last['type']}</span>
                    <span style="color:#5a6178;">Quantity</span>
                    <span style="font-family:'Space Mono',monospace;">{last['qty']}</span>
                    <span style="color:#5a6178;">Status</span>
                    <span style="color:{success_color};font-family:'Space Mono',monospace;font-weight:600;">
                        {success_icon} {last.get('status') or last.get('error','Failed')}
                    </span>
                    {'<span style="color:#5a6178;">Exec Qty</span><span style="font-family:Space Mono,monospace;">' + str(last.get('executed_qty','—')) + '</span>' if last.get('executed_qty') else ''}
                    {'<span style="color:#5a6178;">Avg Price</span><span style="font-family:Space Mono,monospace;">' + fmt_num(last.get('avg_price'), 2) + '</span>' if last.get('avg_price') and last.get('avg_price') not in ('0','0.00','0.0000') else ''}
                </div>
            </div>
            """, unsafe_allow_html=True)

        # Quick tips
        st.markdown('<div class="section-header" style="margin-top:24px;">Tips</div>', unsafe_allow_html=True)
        st.markdown("""
        <div style="font-size:0.78rem;color:#5a6178;line-height:2;background:#1a1e2a;
                    border-radius:8px;padding:14px;">
            <b style="color:#8b92a8;">MARKET</b> — Fills instantly at best available price<br>
            <b style="color:#8b92a8;">LIMIT</b> — Rests in order book until price is reached<br>
            <b style="color:#8b92a8;">STOP_MARKET</b> — Triggers a market order at stop price<br>
            <b style="color:#8b92a8;">STOP_LIMIT</b> — Triggers a limit order at stop price<br>
            <b style="color:#f0b90b;">GTC</b> — Good Till Cancelled &nbsp;|&nbsp;
            <b style="color:#f0b90b;">IOC</b> — Immediate or Cancel
        </div>
        """, unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 2 — Positions
# ═══════════════════════════════════════════════════════════════════════════════

with tab_positions:
    st.markdown('<div class="section-header">Open Positions</div>', unsafe_allow_html=True)

    pcol1, pcol2 = st.columns([4, 1])
    with pcol2:
        if st.button("↻ Refresh", use_container_width=True):
            st.session_state.account_info = fetch_account()
            st.rerun()

    info = st.session_state.account_info
    if info:
        positions = [
            p for p in info.get("positions", [])
            if abs(float(p.get("positionAmt", 0))) > 0
        ]

        if positions:
            # Summary row
            total_notional = sum(
                abs(float(p.get("positionAmt", 0))) * float(p.get("markPrice", p.get("entryPrice", 0)))
                for p in positions
            )
            total_pnl_pos = sum(float(p.get("unrealizedProfit", 0)) for p in positions)

            c1, c2, c3 = st.columns(3)
            with c1:
                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-label">Open Positions</div>
                    <div class="metric-value metric-amber">{len(positions)}</div>
                </div>
                """, unsafe_allow_html=True)
            with c2:
                pnl_c = "metric-green" if total_pnl_pos >= 0 else "metric-red"
                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-label">Total Unrealized PnL</div>
                    <div class="metric-value {pnl_c}">{total_pnl_pos:+,.4f} USDT</div>
                </div>
                """, unsafe_allow_html=True)
            with c3:
                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-label">Total Notional</div>
                    <div class="metric-value">{total_notional:,.2f} USDT</div>
                </div>
                """, unsafe_allow_html=True)

            st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)

            for pos in positions:
                amt   = float(pos.get("positionAmt", 0))
                pnl   = float(pos.get("unrealizedProfit", 0))
                entry = float(pos.get("entryPrice", 0))
                liq   = float(pos.get("liquidationPrice", 0))
                lever = pos.get("leverage", "—")
                side_dir = "LONG" if amt > 0 else "SHORT"
                side_col = "#0ecb81" if amt > 0 else "#f6465d"
                pnl_col  = "#0ecb81" if pnl >= 0 else "#f6465d"

                st.markdown(f"""
                <div class="order-card">
                    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
                        <div style="display:flex;align-items:center;gap:10px;">
                            <span style="font-family:'Space Mono',monospace;font-size:1rem;font-weight:700;">
                                {pos.get('symbol','?')}
                            </span>
                            <span style="color:{side_col};font-size:0.75rem;font-family:'Space Mono',monospace;
                                  background:{side_col}22;border-radius:20px;padding:2px 10px;font-weight:700;">
                                {side_dir}
                            </span>
                            <span style="color:#5a6178;font-size:0.72rem;">×{lever}</span>
                        </div>
                        <div style="font-size:1rem;font-weight:600;color:{pnl_col};font-family:'Space Mono',monospace;">
                            {pnl:+,.4f} USDT
                        </div>
                    </div>
                    <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:10px;font-size:0.8rem;">
                        <div>
                            <div style="color:#5a6178;font-size:0.68rem;margin-bottom:2px;">POSITION SIZE</div>
                            <div style="font-family:'Space Mono',monospace;">{abs(amt):.4f}</div>
                        </div>
                        <div>
                            <div style="color:#5a6178;font-size:0.68rem;margin-bottom:2px;">ENTRY PRICE</div>
                            <div style="font-family:'Space Mono',monospace;">{entry:,.2f}</div>
                        </div>
                        <div>
                            <div style="color:#5a6178;font-size:0.68rem;margin-bottom:2px;">LIQ. PRICE</div>
                            <div style="font-family:'Space Mono',monospace;color:#f6465d;">{liq:,.2f}</div>
                        </div>
                    </div>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.markdown("""
            <div style="text-align:center;padding:60px 20px;background:#1a1e2a;border-radius:12px;
                        border:1px solid #252a38;">
                <div style="font-size:2rem;margin-bottom:12px;">📭</div>
                <div style="color:#5a6178;font-family:'Space Mono',monospace;font-size:0.85rem;">
                    No open positions
                </div>
                <div style="color:#3a4050;font-size:0.78rem;margin-top:6px;">
                    Place an order to open a position
                </div>
            </div>
            """, unsafe_allow_html=True)
    else:
        st.warning("Could not load account data. Try refreshing.")


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 3 — Order History
# ═══════════════════════════════════════════════════════════════════════════════

with tab_history:
    hcol1, hcol2 = st.columns([4, 1])
    with hcol1:
        st.markdown('<div class="section-header">Order History (This Session)</div>', unsafe_allow_html=True)
    with hcol2:
        if st.button("🗑 Clear", use_container_width=True):
            st.session_state.order_history = []
            st.rerun()

    history = st.session_state.order_history
    if history:
        # Summary stats
        total   = len(history)
        success = sum(1 for o in history if o["success"])
        failed  = total - success

        sc1, sc2, sc3 = st.columns(3)
        with sc1:
            st.markdown(f'<div class="metric-card"><div class="metric-label">Total Orders</div><div class="metric-value">{total}</div></div>', unsafe_allow_html=True)
        with sc2:
            st.markdown(f'<div class="metric-card"><div class="metric-label">Successful</div><div class="metric-value metric-green">{success}</div></div>', unsafe_allow_html=True)
        with sc3:
            st.markdown(f'<div class="metric-card"><div class="metric-label">Failed</div><div class="metric-value metric-red">{failed}</div></div>', unsafe_allow_html=True)

        st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)

        for order in history:
            bg_accent = "#0ecb8118" if order["success"] else "#f6465d18"
            left_col  = "#0ecb81" if order["success"] else "#f6465d"

            price_display = "—"
            if order.get("avg_price") and order["avg_price"] not in ("0", "0.00", "0.0000", None):
                price_display = f"${fmt_num(order['avg_price'], 2)}"
            elif order.get("price"):
                price_display = f"${fmt_num(order['price'], 2)}"

            order_id_disp = str(order.get("order_id") or "—")
            status_disp   = order.get("status") or ("Error" if not order["success"] else "—")
            err_html      = f'<div style="color:#f6465d;font-size:0.72rem;margin-top:6px;font-family:Space Mono,monospace;">⚠ {order["error"]}</div>' if order.get("error") else ""

            st.markdown(f"""
            <div class="order-card" style="border-left:3px solid {left_col};">
                <div style="display:flex;justify-content:space-between;align-items:flex-start;">
                    <div style="display:flex;align-items:center;gap:8px;">
                        {side_badge(order['side'])}
                        <span style="font-family:'Space Mono',monospace;font-size:0.9rem;font-weight:700;">
                            {order['symbol']}
                        </span>
                        <span style="font-size:0.75rem;color:#5a6178;background:#151820;
                              border-radius:4px;padding:1px 8px;font-family:'Space Mono',monospace;">
                            {order['type']}
                        </span>
                    </div>
                    <div style="text-align:right;">
                        <div style="font-size:0.68rem;color:#5a6178;font-family:'Space Mono',monospace;">
                            {order['timestamp']}
                        </div>
                        {status_badge(status_disp)}
                    </div>
                </div>
                <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:8px;
                            margin-top:12px;font-size:0.78rem;">
                    <div>
                        <div style="color:#5a6178;font-size:0.65rem;margin-bottom:2px;">ORDER ID</div>
                        <div style="font-family:'Space Mono',monospace;font-size:0.72rem;">{order_id_disp}</div>
                    </div>
                    <div>
                        <div style="color:#5a6178;font-size:0.65rem;margin-bottom:2px;">QTY</div>
                        <div style="font-family:'Space Mono',monospace;">{order['qty']}</div>
                    </div>
                    <div>
                        <div style="color:#5a6178;font-size:0.65rem;margin-bottom:2px;">PRICE</div>
                        <div style="font-family:'Space Mono',monospace;">{price_display}</div>
                    </div>
                    <div>
                        <div style="color:#5a6178;font-size:0.65rem;margin-bottom:2px;">EXEC QTY</div>
                        <div style="font-family:'Space Mono',monospace;">{order.get('executed_qty') or '—'}</div>
                    </div>
                </div>
                {err_html}
            </div>
            """, unsafe_allow_html=True)
    else:
        st.markdown("""
        <div style="text-align:center;padding:60px 20px;background:#1a1e2a;border-radius:12px;
                    border:1px solid #252a38;">
            <div style="font-size:2rem;margin-bottom:12px;">📋</div>
            <div style="color:#5a6178;font-family:'Space Mono',monospace;font-size:0.85rem;">
                No orders placed this session
            </div>
        </div>
        """, unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 4 — Logs
# ═══════════════════════════════════════════════════════════════════════════════

with tab_logs:
    lcol1, lcol2 = st.columns([4, 1])
    with lcol1:
        st.markdown('<div class="section-header">Application Logs (Last 60 Lines)</div>', unsafe_allow_html=True)
    with lcol2:
        refresh_logs = st.button("↻ Refresh", use_container_width=True, key="refresh_logs")

    log_content = read_log_tail(60)
    st.markdown(f'<div class="log-box">{log_content}</div>', unsafe_allow_html=True)

    st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)

    log_path = Path("logs/trading_bot.log")
    if log_path.exists():
        with open(log_path, "rb") as f:
            st.download_button(
                label="⬇ Download Full Log",
                data=f,
                file_name="trading_bot.log",
                mime="text/plain",
            )
    else:
        st.caption("Log file will appear here after your first order.")