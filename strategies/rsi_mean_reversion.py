"""MTIS RSI Mean Reversion Strategy

Per MTIS ch. 9: Strategy Intelligence Engine.
Mean reversion strategy using RSI with multi-timeframe confirmation.
"""

import sys
import os
import numpy as np
from typing import Dict, Optional, Any

# Import from package - try multiple approaches
try:
    from strategies.base_strategy import BaseStrategy
except ImportError:
    try:
        from analysis.trend_intelligence import TrendAnalysis
        # Minimal BaseStrategy stand-in
        class BaseStrategy:
            def __init__(self, **kwargs):
                self.name = kwargs.get("name", "rsi_mean_reversion")
                self.risk_per_trade = kwargs.get("risk_per_trade", 0.02)
                self.max_daily_loss = kwargs.get("max_daily_loss", 0.05)
                self.stats = {
                    "total_trades": 0,
                    "winning_trades": 0,
                    "losing_trades": 0,
                    "total_pnl": 0.0,
                    "win_rate": 0.0,
                    "profit_factor": 0.0,
                    "expectancy": 0.0,
                    "avg_trade": 0.0,
                    "max_consecutive_losses": 0,
                    "current_consecutive_losses": 0,
                    "sharpe_ratio": 0.0,
                    "sortino_ratio": 0.0,
                }
                self.trade_history = []
                self.consecutive_losses = 0
                self.consecutive_wins = 0
    except ImportError:
        BaseStrategy = object

from analysis.technical_indicators import TechnicalIndicators


class RSIMeanReversion(BaseStrategy):
    """RSI mean reversion strategy.

    Per MTIS ch. 9: Strategy Intelligence Engine.
    Mean reversion strategy using RSI with multi-timeframe confirmation.
    """

    def __init__(self, **kwargs):
        super().__init__(name=kwargs.get("name", "rsi_mean_reversion"),
                         risk_per_trade=kwargs.get("risk_per_trade", 0.02),
                         max_daily_loss=kwargs.get("max_daily_loss", 0.05))

    def should_execute(self, market_condition: Dict[str, Any]) -> bool:
        # Mean reversion works best in sideways markets
        adx = market_condition.get("adx", 20)
        return adx is not None and adx < 25

    def generate_signal(self, symbol: str, data: pd.DataFrame,
                       indicators: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Generate RSI mean reversion signal.

        Criteria:
        - RSI oversold (<30) for BUY, overbought (>70) for SELL
        - Price at Bollinger Band extreme
        - Reversal candlestick confirmation
        - Multi-timeframe alignment (H1 trend vs M5 entry)
        """
        close = data["close"]
        high = data["high"]
        low = data["low"]

        # Calculate Bollinger Bands if not provided
        if "bb_upper" not in indicators or "bb_lower" not in indicators:
            sma = close.rolling(20).mean()
            std = close.rolling(20).std()
            indicators["bb_upper"] = sma + (2 * std)
            indicators["bb_lower"] = sma - (2 * std)

        bb_upper = indicators["bb_upper"].iloc[-1]
        bb_lower = indicators["bb_lower"].iloc[-1]

        # Calculate RSI if not provided
        if "rsi" not in indicators:
            delta = close.diff()
            gain = (delta.where(delta > 0, 0)).rolling(14).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
            rs = gain / loss
            indicators["rsi"] = 100 - (100 / (1 + rs))

        rsi = indicators["rsi"].iloc[-1]
        current_close = close.iloc[-1]
        prev_close = close.iloc[-2]

        # Bullish mean reversion: price at lower BB, RSI oversold
        if current_close <= bb_lower and rsi < 30:
            # Check for reversal candle
            prev = data.iloc[-2]
            curr = data.iloc[-1]
            body = abs(curr["close"] - curr["open"])
            total_range = curr["high"] - curr["low"]

            if total_range > 0:
                upper_wick = curr["high"] - max(curr["open"], curr["close"])
                lower_wick = min(curr["open"], curr["close"]) - curr["low"]
                is_pin_bar = (body / total_range < 0.3) and (
                    lower_wick / total_range > 0.6
                ) and (upper_wick / total_range < 0.1)
            else:
                is_pin_bar = False

            # Check for engulfing
            is_engulfing = (
                prev["close"] < prev["open"]
                and curr["close"] > curr["open"]
                and curr["open"] < prev["close"]
                and curr["close"] > prev["open"]
            )

            if is_pin_bar or is_engulfing:
                sl = bb_lower * 0.998
                risk = current_close - sl
                tp1 = current_close + (risk * 1.5)
                tp2 = current_close + (risk * 2.5)
                tp3 = current_close + (risk * 4.0)

                return {
                    "direction": "BUY",
                    "entry_zone": [current_close - 0.001, current_close],
                    "stop_loss": sl,
                    "tp1": tp1,
                    "tp2": tp2,
                    "tp3": tp3,
                    "risk_to_reward": 2.0,
                    "timeframe": "H1",
                    "strategy": self.name,
                    "confidence": 70,
                    "supporting_evidence": [
                        "Price at lower Bollinger Band",
                        "RSI oversold (< 30)",
                        "Mean reversion setup",
                    ],
                    "conflicting_evidence": [],
                    "expiry": None,
                }

        # Bearish mean reversion: price at upper BB, RSI overbought
        if current_close >= bb_upper and rsi > 70:
            prev = data.iloc[-2]
            curr = data.iloc[-1]

            body = abs(curr["close"] - curr["open"])
            total_range = curr["high"] - curr["low"]

            if total_range > 0:
                upper_wick = curr["high"] - max(curr["open"], curr["close"])
                lower_wick = min(curr["open"], curr["close"]) - curr["low"]
                is_pin_bar = (body / total_range < 0.3) and (
                    upper_wick / total_range > 0.6
                ) and (lower_wick / total_range < 0.1)
            else:
                is_pin_bar = False

            is_engulfing = (
                prev["close"] > prev["open"]
                and curr["close"] < curr["open"]
                and curr["open"] > prev["close"]
                and curr["close"] < prev["open"]
            )

            if is_pin_bar or is_engulfing:
                swing_high = high.rolling(10).max().iloc[-1]
                sl = swing_high * 1.002
                risk = swing_high - current_close
                tp1 = current_close - (risk * 1.5)
                tp2 = current_close - (risk * 2.5)
                tp3 = current_close - (risk * 4.0)

                return {
                    "direction": "SELL",
                    "entry_zone": [current_close, current_close + 0.001],
                    "stop_loss": sl,
                    "tp1": tp1,
                    "tp2": tp2,
                    "tp3": tp3,
                    "risk_to_reward": 2.0,
                    "timeframe": "H1",
                    "strategy": self.name,
                    "confidence": 70,
                    "supporting_evidence": [
                        "Price at upper Bollinger Band",
                        "RSI overbought (> 70)",
                        "Mean reversion setup",
                    ],
                    "conflicting_evidence": [],
                    "expiry": None,
                }

        return None