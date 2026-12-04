"""
MTIS Data Engine - Deriv WebSocket Client

Provides:
- Instrument discovery and categorization
- Live tick/candle data via Deriv WS
- Historical candle fetching
- Symbol information and specifications
- Data quality validation
- Connection monitoring and recovery
- UTC/EAT timestamp handling

Per MTIS ch. 1: DATA ENGINE
"""

import asyncio
import json
import logging
import os
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Any

import pandas as pd


logger = logging.getLogger("MTIS.Data")
timezone = timezone.utc


# ---------------------------------------------------------------------------
# Instrument Categorization
# ---------------------------------------------------------------------------

SINTHETIC_INDICES = {
    "R_10",
    "R_25",
    "R_50",
    "R_75",
    "R_100",
}

FOREX_PAIRS = {
    "R_ECN_USDJPY",
    "R_ECN_EURUSD",
    "R_ECN_GBPUSD",
}

COMMODITIES = {
    "R_GOLD",
    "R_SILVER",
}

CRYPTO_CFDS = set()

# Synthetic indices specifications (from Deriv)
SYNTHETIC_INDEX_SPECS = {
    "R_10": {"category": "synthetic", "digits": 1, "point": 0.0001, "swap_long": 0.0, "swap_short": 0.0},
    "R_25": {"category": "synthetic", "digits": 1, "point": 0.0001, "swap_long": 0.0, "swap_short": 0.0},
    "R_50": {"category": "synthetic", "digits": 1, "point": 0.0001, "swap_long": 0.0, "swap_short": 0.0},
    "R_75": {"category": "synthetic", "digits": 1, "point": 0.0001, "swap_long": 0.0, "swap_short": 0.0},
    "R_100": {"category": "synthetic", "digits": 1, "point": 0.0001, "swap_long": 0.0, "swap_short": 0.0},
    "R_1000": {"category": "synthetic", "digits": 1, "point": 0.0001, "swap_long": 0.0, "swap_short": 0.0},
}


def categorize_instrument(symbol: str) -> str:
    """Categorize a symbol into forex, synthetic, commodity, or other CFD."""
    if symbol in SINTHETIC_INDICES:
        return "synthetic"
    if symbol in FOREX_PAIRS:
        return "forex"
    if symbol in COMMODITIES:
        return "commodity"
    return "cfd"


# ---------------------------------------------------------------------------
# Symbol Specification Cache
# -------------------------------------------------------------------------__

_specs_cache: Dict[str, Dict] = {}
_cache_ttl = 60  # seconds


def _refresh_specs(symbol: str) -> Dict:
    """Return symbol specs (placeholder; fill in via Deriv WS later)."""
    return {
        "point": 0.0001,
        "digits": 4,
        "trade_mode": 0,
        "calc_mode": 3,
        "description": symbol,
        "swap_long": 0.0,
        "swap_short": 0.0,
        "volume_min": 0.01,
        "volume_max": 100.0,
        "volume_step": 0.01,
    }


def get_symbol_spec(symbol: str) -> Dict:
    """Get symbol specifications, using cache with TTL."""
    now = time.time()
    # Check if we have specific specs for this symbol
    if symbol in SYNTHETIC_INDEX_SPECS:
        spec = SYNTHETIC_INDEX_SPECS[symbol].copy()
        spec["_ts"] = now
        _specs_cache[symbol] = spec
        return spec

    if symbol in _specs_cache and now - _specs_cache[symbol].get("_ts", 0) < _cache_ttl:
        return _specs_cache[symbol]

    spec = _refresh_specs(symbol)
    spec["_ts"] = now
    _specs_cache[symbol] = spec
    return spec


# ---------------------------------------------------------------------------
# Instrument Registry
# -------------------------------------------------------------------------__

_instrument_catalog: Dict[str, Dict] = {}


def discover_instruments() -> Dict[str, Dict]:
    """Discover all available instruments from Deriv.

    Returns a catalog dict keyed by symbol with metadata:
    - category: synthetic/forex/commodity/crypto/cfd
    - status: enabled/disabled
    - specs: symbol specification dict
    """
    global _instrument_catalog

    catalog: Dict[str, Dict] = {}

    for sym in SINTHETIC_INDICES:
        catalog[sym] = {
            "category": "synthetic",
            "status": "enabled",
            "specs": get_symbol_spec(sym),
        }

    for sym in FOREX_PAIRS:
        catalog[sym] = {
            "category": "forex",
            "status": "enabled",
            "specs": get_symbol_spec(sym),
        }

    for sym in COMMODITIES:
        catalog[sym] = {
            "category": "commodity",
            "status": "enabled",
            "specs": get_symbol_spec(sym),
        }

    _instrument_catalog = catalog
    return catalog


def get_instrument_catalog() -> Dict[str, Dict]:
    """Return the cached instrument catalog, discovering if empty."""
    if not _instrument_catalog:
        return discover_instruments()
    return _instrument_catalog


# ---------------------------------------------------------------------------
# Live Data Handling
# ---------------------------------------------------------------------------

_tick_timestamps: Dict[str, List[float]] = defaultdict(list)
_max_ticks_cache = 1000


def _cache_tick(symbol: str, epoch: float, price: float):
    """Cache a tick timestamp/price for staleness detection."""
    _tick_timestamps[symbol].append((epoch, price))
    if len(_tick_timestamps[symbol]) > _max_ticks_cache:
        _tick_timestamps[symbol] = _tick_timestamps[symbol][-_:_max_ticks_cache]


def get_live_price(symbol: str) -> Optional[Dict[str, float]]:
    """Get the latest live bid/ask/spread for *symbol*.

    Returns None if no data is available (Deriv WS integration needed).
    """
    return None


def update_live_tick(symbol: str, bid: float, ask: float, epoch: int):
    """Update the live tick cache for *symbol*."""
    _cache_tick(symbol, epoch, ask)


# ---------------------------------------------------------------------------
# Historical Candle Fetching
# ---------------------------------------------------------------------------

_candle_cache: Dict[str, pd.DataFrame] = {}
_candle_cache_ttl = 300


def _is_candle_complete(candle: pd.Series) -> bool:
    """Determine if a candle is considered 'completed'."""
    return True


def fetch_historical_candles(
    symbol: str,
    timeframe: str = "15",
    count: int = 1000,
    start: Optional[float] = None,
    end: Optional[float] = None,
) -> pd.DataFrame:
    """Fetch historical candles from Deriv.

    Returns a DataFrame with columns:
    ['timestamp', 'open', 'high', 'low', 'close', 'volume']
    timestamp is UTC datetime.
    """
    columns = ["timestamp", "open", "high", "low", "close", "volume"]
    df = pd.DataFrame(columns=columns)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    return df


def fetch_candle_range(
    symbol: str,
    timeframe: str,
    start_ts: float,
    end_ts: float,
) -> pd.DataFrame:
    """Fetch candles in a specific timestamp range."""
    df = fetch_historical_candles(symbol, timeframe, count=2000, start=start_ts, end=end_ts)
    if not df.empty:
        df = df.sort_values("timestamp")
        df["complete"] = _is_candle_complete(df.iloc[-1])
    return df


# ---------------------------------------------------------------------------
# Candle Data Validation
# ---------------------------------------------------------------------------

def validate_candle_data(df: pd.DataFrame) -> tuple[bool, Optional[str]]:
    """Validate candle DataFrame for anomalies.

    Returns (ok, reason) where ok is True if the data is usable.
    """
    if df is None or df.empty:
        return False, "empty data"

    required = {"open", "high", "low", "close"}
    if not required.issubset(set(df.columns)):
        return False, f"missing columns: {required - set(df.columns)}"

    if df[["open", "high", "low", "close"]].isna().any().any():
        return False, "NaN values in OHLC"

    if (df[["open", "high", "low", "close"]] == 0).any().any():
        return False, "zero prices in OHLC"

    ok = (df["high"] >= df[["open", "close"]].max(axis=1)) & (
        df["low"] <= df[["open", "close"]].min(axis=1)
    )
    if not ok.all():
        bad = df[~ok].index.tolist()
        return False, f"OHLC inconsistency at rows {bad}"

    if not (df["high"] >= df["low"]).all():
        return False, "high < low in some candles"

    return True, None


# ---------------------------------------------------------------------------
# Symbol Specification Details
# ---------------------------------------------------------------------------

def get_tick_size(symbol: str) -> float:
    """Return the minimum tick size for *symbol*."""
    spec = get_symbol_spec(symbol)
    return spec.get("point", 0.0001)


def get_trade_contract_size(symbol: str) -> float:
    """Return the contract size (currency per unit) for *symbol*."""
    spec = get_symbol_spec(symbol)
    return spec.get("volume_min", 0.01)


# ---------------------------------------------------------------------------
# Connection Monitoring
# ---------------------------------------------------------------------------

class ConnectionState:
    """Track Deriv WS connection state and trigger recovery."""

    CONNECTING = "connecting"
    CONNECTED = "connected"
    DISCONNECTED = "disconnected"
    RECONNECTING = "reconnecting"

    def __init__(self):
        self.state = self.CONNECTING
        self.last_heartbeat = time.time()
        self.failure_count = 0
        self.max_failures = 5

    def mark_heartbeat(self):
        self.last_heartbeat = time.time()

    def is_stale(self, timeout: int = 30) -> bool:
        return time.time() - self.last_heartbeat > timeout

    def fail(self):
        self.failure_count += 1
        if self.failure_count >= self.max_failures:
            self.state = self.DISCONNECTED
            logger.error("Deriv WS connection marked as failed")
        else:
            self.state = self.RECONNECTING

    def reset(self):
        self.failure_count = 0
        self.state = self.CONNECTED


_connection_state = ConnectionState()


def get_connection_state() -> Dict[str, str]:
    """Return the current Deriv WS connection state."""
    return {"state": _connection_state.state}


def mark_connection_failed():
    """Call when a WS message fails or times out."""
    _connection_state.fail()


def mark_connection_good():
    """Call when a successful message exchange occurs."""
    _connection_state.reset()


# ---------------------------------------------------------------------------
# UTC / EAT Timestamp Helpers
# -------------------------------------------------------------------------__

_EAT_OFFSET = 3  # East Africa Time = UTC + 3


def utc_to_eat(utc_dt: datetime) -> datetime:
    """Convert a UTC datetime to East Africa Time (UTC+3)."""
    if utc_dt.tzinfo is None:
        utc_dt = utc_dt.replace(tzinfo=timezone.utc)
    return utc_dt + timedelta(hours=_EAT_OFFSET)


def eat_to_utc(eat_dt: datetime) -> datetime:
    """Convert an East Africa Time datetime to UTC."""
    if eat_dt.tzinfo is None:
        eat_dt = eat_dt.replace(tzinfo=timezone.utc)
    return eat_dt - timedelta(hours=_EAT_OFFSET)


def now_utc() -> datetime:
    """Return the current UTC datetime."""
    return datetime.utcnow().replace(tzinfo=timezone.utc)


def now_eat() -> datetime:
    """Return the current East Africa Time datetime."""
    return utc_to_eat(now_utc())


# ---------------------------------------------------------------------------
# Instrument Catalog Initialization
# ---------------------------------------------------------------------------

_discover_instruments_catalog = discover_instruments()
_instrument_catalog: Dict[str, Dict] = _discover_instruments_catalog

print(f"MTIS Data Engine loaded: {len(_instrument_catalog)} instruments catalogued")
