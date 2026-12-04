"""MTIS Multi-Timeframe Analysis - Phase 3

Per MTIS ch. 6: Multi-Timeframe Analysis
Evaluates each instrument across M1, M5, M15, M30, H1, H4, D1.
Higher timeframes establish market context; lower timeframes refine entries.
Identifies conflicting signals and reduces confidence when timeframes disagree.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Any, Tuple
from .technical_indicators import TechnicalIndicators
from .trend_intelligence import TrendAnalysis


# ---------------------------------------------------------------------------
# Timeframe Constants (MTIS ch. 6)
# ---------------------------------------------------------------------------

TIMEFRAMES = {
    "M1": 1,
    "M5": 5,
    "M15": 15,
    "M30": 30,
    "H1": 60,
    "H4": 240,
    "D1": 1440,
}

# Inverse: minutes -> timeframe name
MINUTES_TO_TF = {v: k for k, v in TIMEFRAMES.items()}


# ---------------------------------------------------------------------------
# Timeframe Resolution
# ---------------------------------------------------------------------------

def resolve_timeframe(tf_minutes: int) -> str:
    """Convert timeframe in minutes to TF name."""
    return MINUTES_TO_TF.get(tf_minutes, "M5")


def timeframe_minutes(tf_name: str) -> int:
    """Return timeframe in minutes."""
    return TIMEFRAMES.get(tf_name, 5)


def higher_tf(tf_name: str) -> str:
    """Return the next higher timeframe.
    
    Hierarchy: M1 < M5 < M15 < M30 < H1 < H4 < D1
    """
    order = ["M1", "M5", "M15", "M30", "H1", "H4", "D1"]
    if tf_name not in order:
        return "M5"
    idx = order.index(tf_name)
    if idx >= len(order) - 1:
        return tf_name  # already highest
    return order[idx + 1]


def lower_tf(tf_name: str) -> str:
    """Return the next lower timeframe."""
    order = ["M1", "M5", "M15", "M30", "H1", "H4", "D1"]
    if tf_name not in order:
        return "M5"
    idx = order.index(tf_name)
    if idx <= 0:
        return tf_name  # already lowest
    return order[idx - 1]


# ---------------------------------------------------------------------------
# Single Timeframe Analysis
# ---------------------------------------------------------------------------

def analyze_timeframe(tf_name: str, data: pd.DataFrame, indicators: Dict[str, Any] = None) -> Dict[str, Any]:
    """Analyze a single timeframe with indicators.
    
    Parameters
    ----------
    tf_name : str
        Timeframe name (M1, M5, M15, M30, H1, H4, D1)
    data : pd.DataFrame
        OHLCV data with at least ['open', 'high', 'low', 'close', 'volume']
    indicators : dict, optional
        Indicator values (EMA, RSI, MACD, etc. already calculated)
        
    Returns analysis result for this timeframe.
    """
    if indicators is None:
        indicators = {}
    
    result = {
        "timeframe": tf_name,
        "trend": "unknown",
        "bias": "neutral",
        "strength": 0.0,
        "indicators": {},
        "tf_minutes": timeframe_minutes(tf_name),
    }
    
    if data is None or len(data) < 10:
        return result
    
    # Extract price series
    close = data["close"]
    high = data["high"]
    low = data["low"]
    open_ = data["open"]
    
    # Default: calculate EMA 20 & 50 if not provided
    if "ema20" not in indicators or "ema50" not in indicators:
        emas = TrendAnalysis.calculate_emas(close, [20, 50])
        indicators = indicators if indicators else {}
        indicators["ema20"] = emas[20]
        indicators["ema50"] = emas[50]
    
    # Trend direction from EMA20 vs EMA50
    ema20_last = indicators["ema20"].iloc[-1]
    ema50_last = indicators["ema50"].iloc[-1]
    
    if ema20_last > ema50_last:
        result["trend"] = "uptrend"
        result["bias"] = "bullish"
    elif ema20_last < ema50_last:
        result["trend"] = "downtrend"
        result["bias"] = "bearish"
    else:
        result["trend"] = "sideways"
        result["bias"] = "neutral"
    
    # Strength based on EMA separation
    if ema20_last != 0 and ema50_last != 0:
        separation = abs(ema20_last - ema50_last) / abs(ema50_last)
        result["strength"] = min(separation * 100, 1.0)
    
    # Add indicator summaries
    result["indicators"] = {
        "ema20": round(float(ema20_last), 5),
        "ema50": round(float(ema50_last), 5),
    }
    
    return result


# ---------------------------------------------------------------------------
# Multi-Timeframe Analysis Engine
# ---------------------------------------------------------------------------

def multi_timeframe_analysis(
    symbol: str,
    timeframes: List[str] = None,
    get_data_func=None,
) -> Dict[str, Any]:
    """Run multi-timeframe analysis across specified timeframes.
    
    Parameters
    ----------
    symbol : str
        Instrument symbol
    timeframes : list, optional
        List of timeframe names to analyze. Default: all seven (M1, M5, M15, M30, H1, H4, D1)
    get_data_func : callable, optional
        Function that takes (symbol, tf_minutes) and returns pd.DataFrame.
        If None, uses placeholder data for framework testing.
        
    Returns structured result with:
    - Overall trend consensus
    - Confidence score (reduced by conflicts)
    - Entry timeframe recommendation
    - Per-timeframe analysis
    - Conflicting signals detection
    """
    if timeframes is None:
        timeframes = ["M1", "M5", "M15", "M30", "H1", "H4", "D1"]
    
    # Analyze each timeframe
    tf_results = []
    for tf in timeframes:
        tf_minutes = timeframe_minutes(tf)
        if get_data_func:
            data = get_data_func(symbol, tf_minutes)
        else:
            # Placeholder data for framework testing
            data = pd.DataFrame({
                "open": [1.0],
                "high": [1.01],
                "low": [0.99],
                "close": [1.0],
                "volume": [1000],
            })
        
        analysis = analyze_timeframe(tf, data, {})
        analysis["tf_minutes"] = tf_minutes
        tf_results.append(analysis)
    
    # Determine overall consensus
    bullish_tfs = sum(1 for r in tf_results if r["trend"] == "uptrend")
    bearish_tfs = sum(1 for r in tf_results if r["trend"] == "downtrend")
    sideways_tfs = sum(1 for r in tf_results if r["trend"] == "sideways")
    
    total = len(tf_results)
    if bullish_tfs > bearish_tfs and bullish_tfs > sideways_tfs:
        overall_trend = "uptrend"
        confidence = bullish_tfs / total
    elif bearish_tfs > bullish_tfs and bearish_tfs > sideways_tfs:
        overall_trend = "downtrend"
        confidence = bearish_tfs / total
    else:
        overall_trend = "sideways"
        confidence = 1.0 - max(bullish_tfs, bearish_tfs) / total
    
    # Reduce confidence if conflicts exist
    conflicts = []
    for r in tf_results:
        if r["trend"] != overall_trend and r["trend"] != "sideways":
            conflicts.append({
                "timeframe": r["timeframe"],
                "trend": r["trend"],
                "strength": r["strength"],
            })
    
    if conflicts:
        confidence = confidence * 0.8  # 20% reduction per conflicting TF
    
    # Identify best timeframe for entry (lowest timeframe in trend direction)
    entry_tf = None
    for r in reversed(tf_results):  # reversed = lowest timeframe first
        if r["trend"] == overall_trend:
            entry_tf = r["timeframe"]
            break
    
    return {
        "symbol": symbol,
        "overall_trend": overall_trend,
        "confidence": round(confidence, 3),
        "entry_timeframe": entry_tf,
        "timeframe_results": tf_results,
        "conflicts": conflicts,
        "higher_timeframe_context": {
            "highest_tf": max(timeframes, key=lambda t: timeframe_minutes(t)),
            "lowest_tf": min(timeframes, key=lambda t: timeframe_minutes(t)),
        },
    }