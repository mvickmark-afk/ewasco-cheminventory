"""MTIS Trend Intelligence - Phase 2B

Per MTIS ch. 7: Trend Intelligence
Implements explicit mathematical criteria for trend analysis.
All detections have algorithmic criteria - no certainty claims.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Any, Tuple
from .technical_indicators import TechnicalIndicators


# ---------------------------------------------------------------------------
# EMA Trends (MTIS ch. 7: EMA 20, 50, 100 and 200)
# ---------------------------------------------------------------------------

class TrendAnalysis:
    """Trend analysis using moving averages and directional indicators."""
    
    @staticmethod
    def calculate_emas(close: pd.Series, periods: List[int] = [20, 50, 100, 200]) -> Dict[int, pd.Series]:
        """Calculate EMA for given periods."""
        emas = {}
        for p in periods:
            emas[p] = TechnicalIndicators.ema(close, p)
        return emas
    
    @staticmethod
    def trend_direction(close: pd.Series, period: int = 20) -> str:
        """Determine trend direction based on EMA slope.
        
        Returns: 'uptrend', 'downtrend', or 'sideways'
        """
        ema_val = TechnicalIndicators.ema(close, period)
        # Compare current EMA to EMA from 'period' bars ago
        if len(ema_val) < period + 1:
            return "sideways"
        
        current = ema_val.iloc[-1]
        previous = ema_val.iloc[-(period + 1)]
        
        change_pct = (current - previous) / previous if previous != 0 else 0
        
        if change_pct > 0.001:  # 0.1% threshold
            return "uptrend"
        elif change_pct < -0.001:
            return "downtrend"
        else:
            return "sideways"
    
    @staticmethod
    def ema_crossover(short_ema: pd.Series, long_ema: pd.Series) -> Dict[str, Any]:
        """Detect EMA crossover signals.
        
        Criteria:
        - Bullish crossover: short EMA crosses above long EMA
        - Bearish crossover: short EMA crosses below long EMA
        """
        # Get the last two values
        if len(short_ema) < 2 or len(long_ema) < 2:
            return {"signal": "none", "met_criteria": False}
        
        prev_short = short_ema.iloc[-2]
        curr_short = short_ema.iloc[-1]
        prev_long = long_ema.iloc[-2]
        curr_long = long_ema.iloc[-1]
        
        # Bullish: short was below long, now above
        bullish = (prev_short <= prev_long) and (curr_short > curr_long)
        # Bearish: short was above long, now below
        bearish = (prev_short >= prev_long) and (curr_short < curr_long)
        
        if bullish:
            return {"signal": "bullish_crossover", "met_criteria": True, "strength": "golden"}
        elif bearish:
            return {"signal": "bearish_crossover", "met_criteria": True, "strength": "death"}
        else:
            return {"signal": "none", "met_criteria": False}


# ---------------------------------------------------------------------------
# ADX & Directional Movement (MTIS ch. 7)
# ---------------------------------------------------------------------------

    @staticmethod
    def adx_trend_strength(adx: pd.Series, threshold: float = 25) -> Dict[str, Any]:
        """ADX trend strength classification.
        
        Criteria (standard):
        - ADX < 20: Weak trend (range-bound market)
        - ADX 20-25: Developing trend
        - ADX 25-50: Strong trend
        - ADX > 50: Very strong trend (rare)
        
        Returns classification and whether trend is tradeable.
        """
        if len(adx) == 0:
            return {"strength": "unknown", "tradeable": False, "met_criteria": False}
        
        current_adx = adx.iloc[-1]
        
        if current_adx < 20:
            strength = "weak"
            tradeable = False
        elif current_adx < 25:
            strength = "developing"
            tradeable = False  # Developing, wait for confirmation
        elif current_adx < 50:
            strength = "strong"
            tradeable = True
        else:
            strength = "very strong"
            tradeable = True
        
        return {
            "strength": strength,
            "adx_value": round(current_adx, 2),
            "tradeable": tradeable,
            "met_criteria": True,
            "threshold_used": threshold
        }
    
    @staticmethod
    def directional_bias(plus_di: pd.Series, minus_di: pd.Series) -> Dict[str, Any]:
        """Determine directional bias from +DI and -DI.
        
        Criteria:
        - Bullish bias: +DI > -DI
        - Bearish bias: -DI > +DI
        - Strong bias: difference > 5 points
        """
        if len(plus_di) == 0 or len(minus_di) == 0:
            return {"bias": "unknown", "met_criteria": False}
        
        current_plus = plus_di.iloc[-1]
        current_minus = minus_di.iloc[-1]
        diff = current_plus - current_minus
        
        if current_plus > current_minus and diff > 5:
            bias = "strong_bullish"
        elif current_plus > current_minus:
            bias = "bullish"
        elif current_minus > current_plus and diff > 5:
            bias = "strong_bearish"
        elif current_minus > current_plus:
            bias = "bearish"
        else:
            bias = "neutral"
        
        return {
            "bias": bias,
            "plus_di": round(current_plus, 2),
            "minus_di": round(current_minus, 2),
            "difference": round(abs(diff), 2),
            "met_criteria": True
        }


# ---------------------------------------------------------------------------
# Market Structure: Higher Highs / Lower Lows
# ---------------------------------------------------------------------------

    @staticmethod
    def higher_highs_lows(candles: pd.DataFrame, lookback: int = 5) -> Dict[str, Any]:
        """Detect higher highs and higher lows (uptrend) or lower highs/lower lows (downtrend).
        
        Criteria (lookback bars):
        - Uptrend: current high > previous high AND current low > previous low (within lookback)
        - Downtrend: current high < previous high AND current low < previous low
        """
        if len(candles) < lookback + 1:
            return {"trend": "insufficient data", "met_criteria": False}
        
        # Get highs and lows from last (lookback + 1) candles
        recent = candles.tail(lookback + 1)
        
        current_high = recent["high"].iloc[-1]
        current_low = recent["low"].iloc[-1]
        
        previous_highs = recent["high"].iloc[:-1]
        previous_lows = recent["low"].iloc[:-1]
        
        has_higher_high = current_high > previous_highs.max()
        has_higher_low = current_low > previous_lows.max()
        
        has_lower_high = current_high < previous_highs.min()
        has_lower_low = current_low < previous_lows.min()
        
        if has_higher_high and has_higher_low:
            trend = "uptrend"
            met = True
        elif has_lower_high and has_lower_low:
            trend = "downtrend"
            met = True
        else:
            trend = "sideways"
            met = False
        
        return {
            "trend": trend,
            "met_criteria": met,
            "current_high": round(current_high, 5),
            "current_low": round(current_low, 5),
            "previous_high_max": round(previous_highs.max(), 5),
            "previous_low_min": round(previous_lows.min(), 5),
        }
    
    @staticmethod
    def swing_points(high: pd.Series, low: pd.Series, close: pd.Series, 
                     pivot_lookback: int = 3) -> Dict[str, Any]:
        """Identify swing highs and swing lows.
        
        A swing high is a peak where high >= highs lookback bars on either side.
        A swing low is a trough where low <= lows lookback bars on either side.
        """
        if len(high) < pivot_lookback * 2 + 1:
            return {"swing_highs": [], "swing_lows": [], "met_criteria": False}
        
        swing_highs = []
        swing_lows = []
        
        for i in range(pivot_lookback, len(high) - pivot_lookback):
            # Check if current high is a peak
            is_high_peak = (high.iloc[i] >= high.iloc[i-pivot_lookback:i]).all() and \
                           (high.iloc[i] >= high.iloc[i+1:i+pivot_lookback+1]).all()
            
            # Check if current low is a trough
            is_low_trough = (low.iloc[i] <= low.iloc[i-pivot_lookback:i]).all() and \
                           (low.iloc[i] <= low.iloc[i+1:i+pivot_lookback+1]).all()
            
            if is_high_peak:
                swing_highs.append({"index": i, "price": round(high.iloc[i], 5)})
            if is_low_trough:
                swing_lows.append({"index": i, "price": round(low.iloc[i], 5)})
        
        return {
            "swing_highs": swing_highs[-5:],  # Last 5
            "swing_lows": swing_lows[-5:],    # Last 5
            "met_criteria": len(swing_highs) > 0 or len(swing_lows) > 0
        }


# ---------------------------------------------------------------------------
# Support & Resistance
# ---------------------------------------------------------------------------

    @staticmethod
    def resistance_levels(high: pd.Series, lookback: int = 20, min_touches: int = 3) -> Dict[str, Any]:
        """Identify resistance levels (peaks that have been touched min_touches times).
        
        Criteria: a price level (high) that acts as resistance when price fails to break above it.
        """
        if len(high) < lookback:
            return {"levels": [], "met_criteria": False}
        
        # Find local peaks
        levels = []
        for i in range(lookback, len(high) - lookback):
            if high.iloc[i] > high.iloc[i-lookback:i].max() and high.iloc[i] > high.iloc[i+1:i+lookback].max():
                # This is a peak - count how many times price touched this level (approx)
                # Use closing prices near this level
                near = (abs(close - high.iloc[i]) / high.iloc[i] < 0.005)  # within 0.5%
                touches = near.sum()
                
                if touches >= min_touches:
                    levels.append({
                        "price": round(high.iloc[i], 5),
                        "touches": int(touches),
                        "index": int(i)
                    })
        
        # Return unique levels (deduplicate close prices)
        unique_levels = []
        seen = set()
        for level in sorted(levels, key=lambda x: x["price"], reverse=True):
            price_key = level["price"]
            if price_key not in seen:
                seen.add(price_key)
                unique_levels.append(level)
        
        return {
            "levels": unique_levels[:5],  # Top 5 resistance levels
            "met_criteria": len(unique_levels) > 0
        }
    
    @staticmethod
    def support_levels(low: pd.Series, close: pd.Series, lookback: int = 20, min_touches: int = 3) -> Dict[str, Any]:
        """Identify support levels (troughs that have been tested min_touches times)."""
        if len(low) < lookback:
            return {"levels": [], "met_criteria": False}
        
        levels = []
        for i in range(lookback, len(low) - lookback):
            if low.iloc[i] < low.iloc[i-lookback:i].min() and low.iloc[i] < low.iloc[i+1:i+lookback].min():
                # This is a trough - count touches
                near = (abs(close - low.iloc[i]) / low.iloc[i] < 0.005)
                touches = near.sum()
                
                if touches >= min_touches:
                    levels.append({
                        "price": round(low.iloc[i], 5),
                        "touches": int(touches),
                        "index": int(i)
                    })
        
        unique_levels = []
        seen = set()
        for level in sorted(levels, key=lambda x: x["price"]):
            price_key = level["price"]
            if price_key not in seen:
                seen.add(price_key)
                unique_levels.append(level)
        
        return {
            "levels": unique_levels[:5],  # Top 5 support levels
            "met_criteria": len(unique_levels) > 0
        }


# ---------------------------------------------------------------------------
# Trend Exhaustion
# ---------------------------------------------------------------------------

    @staticmethod
    def exhaustion_signal(adx: pd.Series, plus_di: pd.Series, minus_di: pd.Series,
                         volume: Optional[pd.Series] = None) -> Dict[str, Any]:
        """Detect trend exhaustion signals.
        
        Criteria:
        - ADX rising then falling (peak trend momentum)
        - +DI and -DI converging (momentum fading)
        - Optional: volume divergence
        """
        if len(adx) < 2 or len(plus_di) < 2 or len(minus_di) < 2:
            return {"signal": "none", "met_criteria": False}
        
        current_adx = adx.iloc[-1]
        prev_adx = adx.iloc[-2]
        
        current_plus = plus_di.iloc[-1]
        prev_plus = plus_di.iloc[-2]
        current_minus = minus_di.iloc[-1]
        prev_minus = minus_di.iloc[-2]
        
        adx_peaking = current_adx < prev_adx and prev_adx > adx.iloc[-3] if len(adx) >= 3 else False
        di_converging = abs(current_plus - current_minus) < abs(prev_plus - prev_minus)
        
        signal = "none"
        if adx_peaking and di_converging:
            signal = "exhaustion"
        elif adx_peaking:
            signal = "adx_peaking"
        elif di_converging:
            signal = "momentum_fading"
        
        return {
            "signal": signal,
            "adx_peak": current_adx < prev_adx,
            "di_convergence": di_converging,
            "met_criteria": signal != "none"
        }


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------

__all__ = [
    "TrendAnalysis",
    "higher_highs_lows",
    "swing_points",
    "resistance_levels",
    "support_levels",
    "exhaustion_signal",
    "adx_trend_strength",
    "directional_bias",
    "ema_crossover",
]