"""MTIS Candle Pattern Recognition - Phase 2A

Per MTIS ch. 5: Candle Pattern Recognition
Implements explicit mathematical criteria for candlestick patterns.
All detections have explicit criteria - no certainty claims.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Any, Tuple
from .technical_indicators import TechnicalIndicators


# ---------------------------------------------------------------------------
# Candle Structure Helpers
# ---------------------------------------------------------------------------

def get_candle_body(candle: pd.Series) -> float:
    """Return absolute body size."""
    return abs(candle["close"] - candle["open"])


def get_candle_upper_wick(candle: pd.Series) -> float:
    """Upper wick = high - max(open, close)."""
    return candle["high"] - max(candle["open"], candle["close"])


def get_candle_lower_wick(candle: pd.Series) -> float:
    """Lower wick = min(open, close) - low."""
    return min(candle["open"], candle["close"]) - candle["low"]


def get_candle_total_range(candle: pd.Series) -> float:
    """Total range = high - low."""
    return candle["high"] - candle["low"]


def get_body_ratio(candle: pd.Series) -> float:
    """Body / total range. Returns 0 if range is 0."""
    range_ = get_candle_total_range(candle)
    if range_ == 0:
        return 0.0
    return get_candle_body(candle) / range_


def get_upper_wick_ratio(candle: pd.Series) -> float:
    """Upper wick / total range."""
    range_ = get_candle_total_range(candle)
    if range_ == 0:
        return 0.0
    return get_candle_upper_wick(candle) / range_


def get_lower_wick_ratio(candle: pd.Series) -> float:
    """Lower wick / total range."""
    range_ = get_candle_total_range(candle)
    if range_ == 0:
        return 0.0
    return get_candle_lower_wick(candle) / range_


# ---------------------------------------------------------------------------
# 2A.1 Engulfing Patterns
# ---------------------------------------------------------------------------

def detect_bullish_engulfing(candle: pd.Series, prev_candle: pd.Series) -> Dict[str, Any]:
    """Detect bullish engulfing.

    Criteria (from MTIS ch. 5):
    - Previous candle: bearish (close < open)
    - Current candle: bullish (close > open)
    - Current body fully engulfs previous body:
        current.open < prev.close AND current.close > prev.open
    - Wick criteria: current upper wick < previous upper wick
                    current lower wick < previous lower wick (relaxed)

    Returns dict with { "pattern": "bullish_engulfing", "strength": float, "met_criteria": bool }
    """
    # Previous must be bearish
    prev_bearish = prev_candle["close"] < prev_candle["open"]
    # Current must be bullish
    curr_bullish = candle["close"] > candle["open"]

    if not (prev_bearish and curr_bullish):
        return {"pattern": "bullish_engulfing", "strength": 0.0, "met_criteria": False}

    # Body engulfment: current open below prev close, current close above prev open
    engulfs = candle["open"] < prev_candle["close"] and candle["close"] > prev_candle["open"]
    if not engulfs:
        return {"pattern": "bullish_engulfing", "strength": 0.0, "met_criteria": False}

    # Wick compression (optional but improves quality)
    prev_upper = get_candle_upper_wick(prev_candle)
    prev_lower = get_candle_lower_wick(prev_candle)
    curr_upper = get_candle_upper_wick(candle)
    curr_lower = get_candle_lower_wick(candle)

    # Stronger if current wicks are smaller or equal
    wick_quality = (curr_upper <= prev_upper) and (curr_lower <= prev_lower)

    # Strength based on body size relative to previous
    body_ratio = get_body_ratio(candle)
    prev_body_ratio = get_body_ratio(prev_candle)
    strength = min(body_ratio / max(prev_body_ratio, 0.001), 1.0)

    met = engulfs and wick_quality
    return {
        "pattern": "bullish_engulfing",
        "strength": round(strength, 3),
        "met_criteria": met,
        "details": {
            "prev_bearish": prev_bearish,
            "curr_bullish": curr_bullish,
            "engulfs": engulfs,
            "wick_quality": wick_quality,
        },
    }


def detect_bearish_engulfing(candle: pd.Series, prev_candle: pd.Series) -> Dict[str, Any]:
    """Detect bearish engulfing.

    Criteria (MTIS ch. 5):
    - Previous candle: bullish (close > open)
    - Current candle: bearish (close < open)
    - Current body fully engulfs previous body:
        current.open > prev.close AND current.close < prev.open
    """
    # Previous must be bullish
    prev_bullish = prev_candle["close"] > prev_candle["open"]
    # Current must be bearish
    curr_bearish = candle["close"] < candle["open"]

    if not (prev_bullish and curr_bearish):
        return {"pattern": "bearish_engulfing", "strength": 0.0, "met_criteria": False}

    # Body engulfment
    engulfs = candle["open"] > prev_candle["close"] and candle["close"] < prev_candle["open"]
    if not engulfs:
        return {"pattern": "bearish_engulfing", "strength": 0.0, "met_criteria": False}

    # Wick compression
    prev_upper = get_candle_upper_wick(prev_candle)
    prev_lower = get_candle_lower_wick(prev_candle)
    curr_upper = get_candle_upper_wick(candle)
    curr_lower = get_candle_lower_wick(candle)
    wick_quality = (curr_upper <= prev_upper) and (curr_lower <= prev_lower)

    # Strength
    body_ratio = get_body_ratio(candle)
    prev_body_ratio = get_body_ratio(prev_candle)
    strength = min(body_ratio / max(prev_body_ratio, 0.001), 1.0)

    met = engulfs and wick_quality
    return {
        "pattern": "bearish_engulfing",
        "strength": round(strength, 3),
        "met_criteria": met,
        "details": {
            "prev_bullish": prev_bullish,
            "curr_bearish": curr_bearish,
            "engulfs": engulfs,
            "wick_quality": wick_quality,
        },
    }


# ---------------------------------------------------------------------------
# 2A.2 Pin Bars / Rejection Candles
# ---------------------------------------------------------------------------

def detect_pin_bar(candle: pd.Series, body_ratio_threshold: float = 0.3,
                   wick_ratio_threshold: float = 0.66) -> Dict[str, Any]:
    """Detect pin bar / rejection candle.

    Criteria (MTIS ch. 5):
    - Small body: body / total ratio < threshold
    - Long wick: at least one wick / total ratio > wick_ratio_threshold
    - Typically: lower wick >= 2x body (bullish pin bar at support)
                 upper wick >= 2x body (bearish pin bar at resistance)

    Args:
        body_ratio_threshold: max body/total for "small body"
        wick_ratio_threshold: min wick/total for "long wick"

    Returns pattern detection dict.
    """
    body_r = get_body_ratio(candle)
    upper_wick_r = get_upper_wick_ratio(candle)
    lower_wick_r = get_lower_wick_ratio(candle)

    is_bullish_pin = (body_r < body_ratio_threshold) and (lower_wick_r > wick_ratio_threshold) and (upper_wick_r < body_ratio_threshold * 2)
    is_bearish_pin = (body_r < body_ratio_threshold) and (upper_wick_r > wick_ratio_threshold) and (lower_wick_r < body_ratio_threshold * 2)

    if is_bullish_pin:
        return {
            "pattern": "pin_bar_bullish",
            "strength": round(min(lower_wick_r / 0.66, 1.0), 3),
            "met_criteria": True,
            "details": {
                "body_ratio": round(body_r, 3),
                "upper_wick_ratio": round(upper_wick_r, 3),
                "lower_wick_ratio": round(lower_wick_r, 3),
                "is_bullish": True,
            },
        }
    elif is_bearish_pin:
        return {
            "pattern": "pin_bar_bearish",
            "strength": round(min(upper_wick_r / 0.66, 1.0), 3),
            "met_criteria": True,
            "details": {
                "body_ratio": round(body_r, 3),
                "upper_wick_ratio": round(upper_wick_r, 3),
                "lower_wick_ratio": round(lower_wick_r, 3),
                "is_bullish": False,
            },
        }
    else:
        return {
            "pattern": "none",
            "strength": 0.0,
            "met_criteria": False,
            "details": {
                "body_ratio": round(body_r, 3),
                "upper_wick_ratio": round(upper_wick_r, 3),
                "lower_wick_ratio": round(lower_wick_r, 3),
            },
        }


# ---------------------------------------------------------------------------
# 2A.3 Inside Bars & Outside Bars
# ---------------------------------------------------------------------------

def detect_inside_bar(candle: pd.Series, prev_candle: pd.Series) -> Dict[str, Any]:
    """Detect inside bar.

    Criteria: current candle's high < prev high AND current low > prev low
    (entire current range inside previous range).
    """
    inside = candle["high"] < prev_candle["high"] and candle["low"] > prev_candle["low"]

    if inside:
        # Calculate compression = how much smaller the range is
        prev_range = get_candle_total_range(prev_candle)
        curr_range = get_candle_total_range(candle)
        compression = curr_range / prev_range if prev_range > 0 else 1.0
        return {
            "pattern": "inside_bar",
            "strength": round(min(compression, 1.0), 3),
            "met_criteria": True,
            "details": {"compression": round(compression, 3)},
        }
    else:
        return {
            "pattern": "none",
            "strength": 0.0,
            "met_criteria": False,
            "details": {},
        }


def detect_outside_bar(candle: pd.Series, prev_candle: pd.Series) -> Dict[str, Any]:
    """Detect outside bar (range engulfing).

    Criteria: current high > prev high AND current low < prev low
    (current entirely engulfs previous range).
    """
    outside = candle["high"] > prev_candle["high"] and candle["low"] < prev_candle["low"]

    if outside:
        prev_range = get_candle_total_range(prev_candle)
        curr_range = get_candle_total_range(candle)
        engulfment = curr_range / prev_range if prev_range > 0 else 1.0
        return {
            "pattern": "outside_bar",
            "strength": round(min(engulfment, 1.0), 3),
            "met_criteria": True,
            "details": {"engulfment_ratio": round(engulfment, 3)},
        }
    else:
        return {
            "pattern": "none",
            "strength": 0.0,
            "met_criteria": False,
            "details": {},
        }


# ---------------------------------------------------------------------------
# 2A.4 Momentum Candles
# ---------------------------------------------------------------------------

def detect_momentum_candle(candle: pd.Series, min_body_ratio: float = 0.5,
                          min_wick_ratio: float = 0.2) -> Dict[str, Any]:
    """Detect momentum candle - strong move with minimal wick.

    Criteria:
    - Body / total range > min_body_ratio (strong directional move)
    - Both wicks / total ratio < min_wick_ratio (little rejection)
    - Direction determined by close vs open
    """
    body_r = get_body_ratio(candle)
    upper_wick_r = get_upper_wick_ratio(candle)
    lower_wick_r = get_lower_wick_ratio(candle)

    is_bullish_momentum = body_r > min_body_ratio and upper_wick_r < min_wick_ratio and lower_wick_r < min_wick_ratio and candle["close"] > candle["open"]
    is_bearish_momentum = body_r > min_body_ratio and upper_wick_r < min_wick_ratio and lower_wick_r < min_wick_ratio and candle["close"] < candle["open"]

    if is_bullish_momentum:
        return {
            "pattern": "momentum_bullish",
            "strength": round(body_r, 3),
            "met_criteria": True,
            "details": {
                "body_ratio": round(body_r, 3),
                "direction": "bullish",
            },
        }
    elif is_bearish_momentum:
        return {
            "pattern": "momentum_bearish",
            "strength": round(body_r, 3),
            "met_criteria": True,
            "details": {
                "body_ratio": round(body_r, 3),
                "direction": "bearish",
            },
        }
    else:
        return {
            "pattern": "none",
            "strength": 0.0,
            "met_criteria": False,
            "details": {"body_ratio": round(body_r, 3)},
        }


# ---------------------------------------------------------------------------
# 2A.5 Consecutive Candles
# ---------------------------------------------------------------------------

def detect_consecutive_bullish(candles: List[pd.Series], min_count: int = 3) -> Dict[str, Any]:
    """Detect consecutive bullish candles.

    Returns count of consecutive bullish candles ending at the last candle.
    """
    count = 0
    for c in reversed(candles):
        if c["close"] > c["open"]:
            count += 1
        else:
            break
    return {
        "pattern": "consecutive_bullish" if count >= min_count else "none",
        "strength": round(min(count / min_count, 1.0), 3),
        "met_criteria": count >= min_count,
        "details": {"consecutive_count": count},
    }


def detect_consecutive_bearish(candles: List[pd.Series], min_count: int = 3) -> Dict[str, Any]:
    """Detect consecutive bearish candles."""
    count = 0
    for c in reversed(candles):
        if c["close"] < c["open"]:
            count += 1
        else:
            break
    return {
        "pattern": "consecutive_bearish" if count >= min_count else "none",
        "strength": round(min(count / min_count, 1.0), 3),
        "met_criteria": count >= min_count,
        "details": {"consecutive_count": count},
    }


# ---------------------------------------------------------------------------
# 2A.6 Wick-to-Body Ratios (standalone utility)
# ---------------------------------------------------------------------------

def analyze_wick_body(candle: pd.Series) -> Dict[str, float]:
    """Return wick-to-body analysis for a single candle."""
    body = abs(candle["close"] - candle["open"])
    if body == 0:
        return {"body": 0, "upper_wick": candle["high"] - candle["close"] if candle["close"] >= candle["open"] else candle["high"] - candle["open"],
                "lower_wick": candle["low"] - candle["open"] if candle["open"] >= candle["close"] else candle["low"] - candle["close"],
                "total_range": candle["high"] - candle["low"]}

    upper_wick = candle["high"] - max(candle["open"], candle["close"])
    lower_wick = min(candle["open"], candle["close"]) - candle["low"]
    total_range = candle["high"] - candle["low"]

    return {
        "body": round(body, 5),
        "upper_wick": round(upper_wick, 5),
        "lower_wick": round(lower_wick, 5),
        "total_range": round(total_range, 5),
        "upper_wick_to_body": round(upper_wick / body, 5),
        "lower_wick_to_body": round(lower_wick / body, 5),
        "body_to_range": round(body / total_range, 5) if total_range > 0 else 0.0,
    }


# ---------------------------------------------------------------------------
# Export Pattern Functions
# ---------------------------------------------------------------------------

__all__ = [
    "get_candle_body",
    "get_candle_upper_wick",
    "get_candle_lower_wick",
    "get_candle_total_range",
    "get_body_ratio",
    "get_upper_wick_ratio",
    "get_lower_wick_ratio",
    "detect_bullish_engulfing",
    "detect_bearish_engulfing",
    "detect_pin_bar",
    "detect_inside_bar",
    "detect_outside_bar",
    "detect_momentum_candle",
    "detect_consecutive_bullish",
    "detect_consecutive_bearish",
    "analyze_wick_body",
]