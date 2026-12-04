"""MTIS Base Strategy - Phase 4

Per MTIS ch. 9: Strategy Intelligence Engine
Defines the interface for all strategies.
Each strategy must implement: generate_signal(), get_performance_stats().

Every strategy must have:
- Entry criteria (explicit mathematical/algorithmic criteria)
- Exit criteria
- Stop-loss methodology
- Take-profit methodology
- Market conditions where it works
- Conditions where it should not be used
- Historical performance statistics

DO NOT declare any strategy the best without out-of-sample validation.
"""

from typing import Dict, List, Optional, Any, Tuple
import numpy as np
import pandas as pd


class BaseStrategy:
    """Base class for all MTIS strategies.
    
    Subclasses must implement:
    - generate_signal(symbol, data, indicators) -> Optional[Dict]
    - get_performance_stats() -> Dict[str, float]
    - should_execute(market_condition) -> bool
    """
    
    def __init__(self, name: str, risk_per_trade: float = 0.02,
                 max_daily_loss: float = 0.05, **kwargs):
        self.name = name
        self.risk_per_trade = risk_per_trade
        self.max_daily_loss = max_daily_loss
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
    
    def generate_signal(self, symbol: str, data: pd.DataFrame, 
                       indicators: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Generate a trading signal.
        
        Must return dict with keys:
        - direction: "BUY" or "SELL"
        - entry_zone: [price_low, price_high] or single price
        - stop_loss: float
        - tp1: float
        - tp2: float
        - tp3: float
        - risk_to_reward: float
        - timeframe: str
        - strategy: str (self.name)
        - confidence: float (0-100)
        - supporting_evidence: list
        - conflicting_evidence: list
        - expiry: datetime or None
        
        Returns None if no signal should be generated.
        """
        raise NotImplementedError("Subclasses must implement generate_signal()")
    
    def should_execute(self, market_condition: Dict[str, Any]) -> bool:
        """Check if strategy should execute given current market conditions.
        
        Args:
            market_condition: dict with keys like:
                - "trend": "uptrend"/"downtrend"/"sideways"
                - "volatility": float
                - "adx": float (if available)
                - "rsi": float (if available)
                
        Returns True if strategy can execute, False if should WAIT.
        """
        return True  # Override in subclasses
    
    def update_stats(self, trade_result: Dict[str, Any]):
        """Update strategy performance statistics from a trade result.
        
        Trade result dict keys:
        - pnl: float (profit/loss)
        - direction: "BUY"/"SELL"
        - duration: int (bars held)
        - exit_reason: str
        """
        self.stats["total_trades"] += 1
        if trade_result["pnl"] > 0:
            self.stats["winning_trades"] += 1
            self.consecutive_wins += 1
            self.consecutive_losses = 0
        else:
            self.stats["losing_trades"] += 1
            self.consecutive_losses += 1
            self.consecutive_wins = 0
        
        self.stats["total_pnl"] += trade_result["pnl"]
        self.trade_history.append(trade_result)
        
        # Update win rate
        if self.stats["total_trades"] > 0:
            self.stats["win_rate"] = self.stats["winning_trades"] / self.stats["total_trades"]
        
        # Update max consecutive losses
        if self.consecutive_losses > self.stats["max_consecutive_losses"]:
            self.stats["max_consecutive_losses"] = self.consecutive_losses
        
        # Calculate profit factor
        total_wins = sum(t["pnl"] for t in self.trade_history if t["pnl"] > 0)
        total_losses = abs(sum(t["pnl"] for t in self.trade_history if t["pnl"] < 0))
        if total_wins > 0 and total_losses > 0:
            self.stats["profit_factor"] = total_wins / total_losses
        elif total_wins > 0:
            self.stats["profit_factor"] = float('inf')
        
        # Calculate expectancy: (win_rate * avg_win) - (loss_rate * avg_loss)
        if self.stats["total_trades"] > 0:
            avg_win = total_wins / self.stats["winning_trades"] if self.stats["winning_trades"] > 0 else 0
            avg_loss = abs(total_losses) / self.stats["losing_trades"] if self.stats["losing_trades"] > 0 else 0
            self.stats["expectancy"] = (self.stats["win_rate"] * avg_win) - ((1 - self.stats["win_rate"]) * avg_loss)
    
    def get_performance_stats(self) -> Dict[str, float]:
        """Return strategy performance statistics."""
        return self.stats.copy()


# -------------------------------------------------------------------------
# 4.1 Trend Continuation Strategy
# -------------------------------------------------------------------------

class TrendContinuationStrategy(BaseStrategy):
    """Strategy: Trend Continuation
    
    Entry: Enter in direction of existing trend on pullback
    Exit: Trail SL, close against trend
    SL: Below recent swing low (BUY) / Above recent swing high (SELL)
    TP: 2-3x risk, at next resistance/support
    
    Works in: H1+ timeframes with ADX > 20 (developing/strong trend)
    Should NOT use: ADX < 20 (range-bound), consecutive losses > 3
    """
    
    def __init__(self, **kwargs):
        super().__init__(name="trend_continuation", **kwargs)
    
    def should_execute(self, market_condition: Dict[str, Any]) -> bool:
        # Cannot execute if already too many consecutive losses
        if market_condition.get("consecutive_losses", 0) >= 3:
            return False
        # Cannot execute in strong downtrend if long strategy
        if self.name == "trend_continuation" and market_condition.get("trend") == "downtrend":
            # Could add logic here for short strategy execution
            pass
        return True
    
    def generate_signal(self, symbol: str, data: pd.DataFrame, 
                       indicators: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Generate trend continuation signal.
        
        Criteria:
        - Trend established: EMA20 > EMA50 (BUY) or EMA20 < EMA50 (SELL)
        - Pullback: Price retraces to EMA20
        - Confirmation: RSI not overbought/oversold
        """
        close = data["close"]
        high = data["high"]
        low = data["low"]
        
        # Ensure indicators have EMAs
        if "ema20" not in indicators or "ema50" not in indicators:
            emas = TrendAnalysis.calculate_emas(close, [20, 50])
            indicators = indicators if indicators else {}
            indicators["ema20"] = emas[20]
            indicators["ema50"] = emas[50]
        
        ema20 = indicators["ema20"].iloc[-1]
        ema50 = indicators["ema50"].iloc[-1]
        current_close = close.iloc[-1]
        prev_close = close.iloc[-2]
        
        # Bullish trend continuation
        if ema20 > ema50:  # uptrend
            # Pullback to EMA20: current close below EMA20 but above EMA50
            if current_close < ema20 and current_close > ema50:
                # RSI check - not overbought
                if "rsi" in indicators:
                    rsi = indicators["rsi"].iloc[-1]
                    if rsi < 70:  # not overbought
                        # Calculate SL below recent swing low
                        swing_low = low.iloc[-5:].min()
                        sl = swing_low * 0.998  # 0.2% below
                        
                        # TP at 2x risk
                        risk = ema20 - current_close
                        if risk > 0:
                            tp1 = current_close + risk * 1.5
                            tp2 = current_close + risk * 2.5
                            tp3 = current_close + risk * 4.0
                            
                            return {
                                "direction": "BUY",
                                "entry_zone": [current_close, current_close + 0.001],
                                "stop_loss": sl,
                                "tp1": tp1,
                                "tp2": tp2,
                                "tp3": tp3,
                                "risk_to_reward": 2.0,
                                "timeframe": "H1",
                                "strategy": self.name,
                                "confidence": 75,
                                "supporting_evidence": ["EMA20 above EMA50", "Pullback to EMA20", "RSI not overbought"],
                                "conflicting_evidence": [],
                                "expiry": None,
                            }
        
        # Bearish trend continuation
        elif ema20 < ema50:  # downtrend
            if current_close > ema20 and current_close < ema50:
                if "rsi" in indicators:
                    rsi = indicators["rsi"].iloc[-1]
                    if rsi > 30:  # not oversold
                        swing_high = high.iloc[-5:].max()
                        sl = swing_high * 1.002  # 0.2% above
                        
                        risk = current_close - ema20
                        if risk > 0:
                            tp1 = current_close - risk * 1.5
                            tp2 = current_close - risk * 2.5
                            tp3 = current_close - risk * 4.0
                            
                            return {
                                "direction": "SELL",
                                "entry_zone": [current_close - 0.001, current_close],
                                "stop_loss": sl,
                                "tp1": tp1,
                                "tp2": tp2,
                                "tp3": tp3,
                                "risk_to_reward": 2.0,
                                "timeframe": "H1",
                                "strategy": self.name,
                                "confidence": 75,
                                "supporting_evidence": ["EMA20 below EMA50", "Pullback to EMA20", "RSI not oversold"],
                                "conflicting_evidence": [],
                                "expiry": None,
                            }
        
        return None


# -------------------------------------------------------------------------
# 4.2 Pullback Entries Strategy
# -------------------------------------------------------------------------

class PullbackEntriesStrategy(BaseStrategy):
    """Strategy: Pullback Entries
    
    Enter on pullback to support/resistance with momentum confirmation.
    Works on M15-H1 timeframes.
    """
    
    def __init__(self, **kwargs):
        super().__init__(name="pullback_entries", **kwargs)
    
    def should_execute(self, market_condition: Dict[str, Any]) -> bool:
        # Pullbacks work best in trending markets but not extreme
        adx = market_condition.get("adx", 25)
        if adx is not None and adx > 50:
            return False  # Too strong, trend may exhaust soon
        return True
    
    def generate_signal(self, symbol: str, data: pd.DataFrame, 
                       indicators: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Generate pullback entry signal.
        
        Criteria:
        - Price near support (BUY) or resistance (SELL)
        - Momentum confirmation: RSI moving from extreme
        - Volume confirmation (if available)
        """
        close = data["close"]
        high = data["high"]
        low = data["low"]
        
        # Ensure we have basic indicators
        if "rsi" not in indicators:
            # Calculate RSI if not provided
            delta = close.diff()
            gain = (delta.where(delta > 0, 0)).rolling(14).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
            rs = gain / loss
            indicators["rsi"] = 100 - (100 / (1 + rs))
        
        rsi = indicators["rsi"].iloc[-1]
        current_close = close.iloc[-1]
        prev_close = close.iloc[-2]
        
        # Find recent support/resistance from data
        resistance = data["high"].rolling(20).max().iloc[-1]
        support = data["low"].rolling(20).min().iloc[-1]
        
        # BUY: price near support, RSI oversold but recovering
        if current_close <= support * 1.005 and rsi < 30:
            # Check for RSI recovery (rising from oversold)
            if len(indicators.get("rsi", [rsi])) > 1:
                prev_rsi = indicators["rsi"].iloc[-2] if len(indicators.get("rsi", [])) > 1 else rsi
                if rsi > prev_rsi:  # RSI recovering from oversold
                    swing_low = data["low"].rolling(10).min().iloc[-1]
                    sl = swing_low * 0.998
                    
                    risk = current_close - swing_low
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
                                "timeframe": "M15",
                                "strategy": self.name,
                                "confidence": 70,
                                "supporting_evidence": ["Price at support level", "RSI oversold and recovering", "20-period support"],
                                "conflicting_evidence": [],
                                "expiry": None,
                            }
        
        # SELL: price near resistance, RSI overbought and declining
        if current_close >= resistance * 0.995 and rsi > 70:
            if len(indicators.get("rsi", [])) > 1:
                prev_rsi = indicators["rsi"].iloc[-2] if len(indicators.get("rsi", [])) > 1 else rsi
                if rsi < prev_rsi:  # RSI declining from overbought
                    swing_high = data["high"].rolling(10).max().iloc[-1]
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
                        "timeframe": "M15",
                        "strategy": self.name,
                        "confidence": 70,
                        "supporting_evidence": ["Price at resistance level", "RSI overbought and declining", "20-period resistance"],
                        "conflicting_evidence": [],
                        "expiry": None,
                    }
        
        return None


# -------------------------------------------------------------------------
# 4.3 Support/Resistance Reversal Strategy
# -------------------------------------------------------------------------

class SupportResistanceReversalStrategy(BaseStrategy):
    """Strategy: Support/Resistance Reversal
    
    Trade reversals at established support/resistance levels.
    Uses candlestick confirmation (engulfing, pin bar).
    """
    
    def __init__(self, **kwargs):
        super().__init__(name="support_resistance_reversal", **kwargs)
    
    def should_execute(self, market_condition: Dict[str, Any]) -> bool:
        # Reversals work best in sideways markets, not strong trends
        trend = market_condition.get("trend", "sideways")
        if trend in ["strong_uptrend", "strong_downtrend"]:
            return False
        return True
    
    def generate_signal(self, symbol: str, data: pd.DataFrame, 
                       indicators: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Generate S/R reversal signal.
        
        Criteria:
        - Price at established support/resistance level
        - Candlestick reversal pattern (engulfing, pin bar)
        - RSI divergence confirmation
        """
        close = data["close"]
        high = data["high"]
        low = data["low"]
        
        # Find recent S/R levels
        resistance = data["high"].rolling(20).max().iloc[-1]
        support = data["low"].rolling(20).min().iloc[-1]
        
        # Ensure we have RSI and candle pattern data
        if "rsi" not in indicators:
            delta = close.diff()
            gain = (delta.where(delta > 0, 0)).rolling(14).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
            rs = gain / loss
            indicators["rsi"] = 100 - (100 / (1 + rs))
        
        rsi = indicators["rsi"].iloc[-1]
        prev_close = close.iloc[-2]
        current_close = close.iloc[-1]
        
        # Bullish reversal at support
        if current_close <= support * 1.005 and rsi < 30:
            # Check for bullish engulfing or pin bar
            prev = data.iloc[-2]
            curr = data.iloc[-1]
            
            # Check bullish engulfing
            is_engulfing = (prev["close"] < prev["open"] and  # prev bearish
                           curr["close"] > curr["open"] and  # curr bullish
                           curr["open"] < prev["close"] and  # curr open below prev close
                           curr["close"] > prev["open"])  # curr close above prev open
            
            # Check pin bar bullish
            body = abs(curr["close"] - curr["open"])
            total_range = curr["high"] - curr["low"]
            if total_range > 0:
                upper_wick = curr["high"] - max(curr["open"], curr["close"])
                lower_wick = min(curr["open"], curr["close"]) - curr["low"]
                is_pin_bar = (body / total_range < 0.3) and (lower_wick / total_range > 0.6) and (upper_wick / total_range < 0.1)
            else:
                is_pin_bar = False
            
            if is_engulfing or is_pin_bar:
                swing_low = data["low"].rolling(10).min().iloc[-1]
                sl = swing_low * 0.998
                risk = current_close - swing_low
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
                    "confidence": 75,
                    "supporting_evidence": ["Price at support", "RSI oversold", "Candle reversal pattern"],
                    "conflicting_evidence": [],
                    "expiry": None,
                }
        
        # Bearish reversal at resistance
        if current_close >= resistance * 0.995 and rsi > 70:
            prev = data.iloc[-2]
            curr = data.iloc[-1]
            
            # Bearish engulfing
            is_engulfing = (prev["close"] > prev["open"] and  # prev bullish
                           curr["close"] < curr["open"] and  # curr bearish
                           curr["open"] > prev["close"] and  # curr open above prev close
                           curr["close"] < prev["open"])  # curr close below prev open
            
            # Check bearish pin bar
            if total_range > 0:
                upper_wick = curr["high"] - max(curr["open"], curr["close"])
                lower_wick = min(curr["open"], curr["close"]) - curr["low"]
                is_pin_bar = (body / total_range < 0.3) if (body := abs(curr["close"] - curr["open"])) else False
                is_pin_bar = (body / total_range < 0.3) and (upper_wick / total_range > 0.6) and (lower_wick / total_range < 0.1)
            else:
                is_pin_bar = False
            
            if is_engulfing or is_pin_bar:
                swing_high = data["high"].rolling(10).max().iloc[-1]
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
                    "confidence": 75,
                    "supporting_evidence": ["Price at resistance", "RSI overbought", "Candle reversal pattern"],
                    "conflicting_evidence": [],
                    "expiry": None,
                }
        
        return None


# -------------------------------------------------------------------------
# 4.4 Breakout and Retest Strategy
# -------------------------------------------------------------------------

class BreakoutRetestStrategy(BaseStrategy):
    """Strategy: Breakout and Retest
    
    Trade breakouts of key levels, then enter on retest of the breakout level.
    """
    
    def __init__(self, **kwargs):
        super().__init__(name="breakout_retest", **kwargs)
    
    def should_execute(self, market_condition: Dict[str, Any]) -> bool:
        # Breakouts need ADX > 20 for valid trend
        adx = market_condition.get("adx", 20)
        return adx > 20
    
    def generate_signal(self, symbol: str, data: pd.DataFrame, 
                       indicators: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Generate breakout retest signal.
        
        Criteria:
        - Price breaks key level (resistance for BUY, support for SELL)
        - Retest the broken level
        - Confirmation: volume/price action
        """
        close = data["close"]
        high = data["high"]
        low = data["low"]
        
        # Find resistance/support levels
        resistance = data["high"].rolling(20).max().iloc[-1]
        support = data["low"].rolling(20).min().iloc[-1]
        
        current_close = close.iloc[-1]
        prev_close = close.iloc[-2]
        
        # Bullish breakout: price breaks resistance
        if current_close > resistance and prev_close <= resistance:
            # Now look for retest of resistance as support
            # If price pulls back toward resistance and bounces up
            if low.iloc[-1] < resistance and close.iloc[-1] > resistance:
                # Wait for next bar close above resistance
                if len(data) >= 3 and close.iloc[-2] > resistance:
                    swing_low = low.iloc[-5:].min()
                    sl = swing_low * 0.998
                    risk = current_close - swing_low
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
                        "confidence": 80,
                        "supporting_evidence": ["Breakout of resistance", "Retest as support", "ADX > 20"],
                        "conflicting_evidence": [],
                        "expiry": None,
                    }
        
        # Bearish breakout: price breaks support
        if current_close < support and prev_close >= support:
            if high.iloc[-1] > resistance and close.iloc[-2] < support:
                swing_high = data["high"].rolling(5).max().iloc[-1]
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
                    "confidence": 80,
                    "supporting_evidence": ["Breakout of support", "Retest as resistance", "ADX > 20"],
                    "conflicting_evidence": [],
                    "expiry": None,
                }
        
        return None


# -------------------------------------------------------------------------
# 4.5 Momentum Trading Strategy
# -------------------------------------------------------------------------

class MomentumTradingStrategy(BaseStrategy):
    """Strategy: Momentum Trading
    
    Trade with strong momentum, using RSI and ADX filters.
    Enter on momentum acceleration, exit on divergence.
    """
    
    def __init__(self, **kwargs):
        super().__init__(name="momentum_trading", **kwargs)
    
    def should_execute(self, market_condition: Dict[str, Any]) -> bool:
        adx = market_condition.get("adx", 20)
        rsi = market_condition.get("rsi", 50)
        # Momentum needs ADX > 20 and RSI not extreme
        return adx > 20 and 30 < rsi < 70
    
    def generate_signal(self, symbol: str, data: pd.DataFrame, 
                       indicators: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Generate momentum trading signal.
        
        Criteria:
        - RSI in 30-70 range (not overbought/oversold)
        - ADX > 20 (trend strength)
        - Momentum acceleration: RSI moving toward overbought/oversold
        - MACD histogram expansion
        """
        close = data["close"]
        
        # Ensure we have RSI and MACD
        if "rsi" not in indicators:
            delta = close.diff()
            gain = (delta.where(delta > 0, 0)).rolling(14).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
            rs = gain / loss
            indicators["rsi"] = 100 - (100 / (1 + rs))
        
        if "macd" not in indicators:
            # Simple MACD calculation
            ema12 = close.ewm(span=12, adjust=False).mean()
            ema26 = close.ewm(span=26, adjust=False).mean()
            macd_line = ema12 - ema26
            signal_line = macd_line.ewm(span=9, adjust=False).mean()
            histogram = macd_line - signal_line
            indicators["macd"] = {
                "macd": macd_line.iloc[-1],
                "signal": signal_line.iloc[-1],
                "histogram": histogram.iloc[-1],
            }
        
        rsi = indicators["rsi"].iloc[-1]
        macd = indicators["macd"]
        current_close = close.iloc[-1]
        prev_close = close.iloc[-2]
        
        # Bullish momentum: RSI rising toward overbought, MACD histogram expanding
        if rsi > 50 and rsi < 70 and macd["histogram"] > 0:
            # Check if histogram is expanding (previous was smaller)
            # Need at least 3 bars of data
            if len(indicators.get("macd", {}).get("histogram", [macd["histogram"]])) > 1:
                # Simple check: RSI moving toward 70
                if len(indicators.get("rsi", [])) > 1:
                    prev_rsi = indicators["rsi"].iloc[-2]
                    if rsi > prev_rsi:  # RSI increasing toward overbought
                        sl = current_close * 0.998
                        risk = current_close - (current_close * 0.998)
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
                            "timeframe": "M5",
                            "strategy": self.name,
                            "confidence": 65,
                            "supporting_evidence": ["RSI in momentum zone (50-70)", "MACD histogram positive", "ADX > 20"],
                            "conflicting_evidence": [],
                            "expiry": None,
                        }
        
        # Bearish momentum: RSI below 50, MACD histogram negative
        if rsi < 50 and rsi > 30 and macd["histogram"] < 0:
            if len(indicators.get("rsi", [])) > 1:
                prev_rsi = indicators["rsi"].iloc[-2]
                if rsi < prev_rsi:  # RSI decreasing toward oversold
                    sl = current_close * 1.002
                    risk = (current_close * 1.002) - current_close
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
                        "timeframe": "M5",
                        "strategy": self.name,
                        "confidence": 65,
                        "supporting_evidence": ["RSI in momentum zone (30-50)", "MACD histogram negative", "ADX > 20"],
                        "conflicting_evidence": [],
                        "expiry": None,
                    }
        
        return None


# -------------------------------------------------------------------------
# 4.6 Volatility Expansion Strategy
# -------------------------------------------------------------------------

class VolatilityExpansionStrategy(BaseStrategy):
    """Strategy: Volatility Expansion
    
    Trade expanded volatility periods (ATR high + price acceleration).
    Buy on pullback in expanding volatility, sell on rally.
    """
    
    def __init__(self, **kwargs):
        super().__init__(name="volatility_expansion", **kwargs)
    
    def should_execute(self, market_condition: Dict[str, Any]) -> bool:
        atr = market_condition.get("atr", 0)
        atr_threshold = market_condition.get("atr_threshold", 1.5)
        # Execute when ATR is above threshold (expanded volatility)
        return atr > atr_threshold if atr else False
    
    def generate_signal(self, symbol: str, data: pd.DataFrame, 
                       indicators: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Generate volatility expansion signal.
        
        Criteria:
        - ATR above threshold (expanded volatility)
        - Price pullback after expansion (for BUY) or rally (for SELL)
        - Bollinger Band squeeze release
        """
        close = data["close"]
        high = data["high"]
        low = data["low"]
        
        # Ensure ATR is available
        if "atr" not in indicators:
            # Calculate ATR
            high_low = high - low
            high_close = (high - close.shift(1)).abs()
            low_close = (low - close.shift(1)).abs()
            tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
            indicators["atr"] = tr.rolling(14).mean()
        
        atr = indicators["atr"].iloc[-1]
        atr_threshold = indicators.get("atr_threshold", 1.5)
        
        # Bollinger Bands
        sma = close.rolling(20).mean()
        std = close.rolling(20).std()
        upper_bb = sma + (2 * std)
        lower_bb = sma - (2 * std)
        
        current_close = close.iloc[-1]
        prev_close = close.iloc[-2]
        upper_band = upper_bb.iloc[-1]
        lower_band = lower_bb.iloc[-1]
        
        # BUY: price pulled back to lower Bollinger Band in expanded volatility
        if current_close <= lower_band and atr > atr_threshold:
            # Check for bullish candle
            prev = data.iloc[-2]
            curr = data.iloc[-1]
            if curr["close"] > curr["open"]:  # bullish candle
                swing_low = low.rolling(10).min().iloc[-1]
                sl = swing_low * 0.998
                risk = current_close - swing_low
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
                    "supporting_evidence": ["Volatility expanded (ATR above threshold)", "Price at lower BB", "Bullish candle confirmation"],
                    "conflicting_evidence": [],
                    "expiry": None,
                }
        
        # SELL: price rallied to upper Bollinger Band in expanded volatility
        if current_close >= upper_band and atr > atr_threshold:
            if prev["close"] < prev["open"]:  # bearish candle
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
                    "supporting_evidence": ["Volatility expanded (ATR above threshold)", "Price at upper BB", "Bearish candle confirmation"],
                    "conflicting_evidence": [],
                    "expiry": None,
                }
        
        return None


# -------------------------------------------------------------------------
# 4.7 Range Trading Strategy
# -------------------------------------------------------------------------

class RangeTradingStrategy(BaseStrategy):
    """Strategy: Range Trading
    
    Trade within established ranges, buying support, selling resistance.
    Use oscillators (RSI, Stochastic) for entry timing.
    """
    
    def __init__(self, **kwargs):
        super().__init__(name="range_trading", **kwargs)
    
    def should_execute(self, market_condition: Dict[str, Any]) -> bool:
        # Range trading works in sideways markets, not trending
        adx = market_condition.get("adx", 20)
        # ADX < 25 suggests range-bound market
        return adx is not None and adx < 25
    
    def generate_signal(self, symbol: str, data: pd.DataFrame, 
                       indicators: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Generate range trading signal.
        
        Criteria:
        - Price at range support (BUY) or resistance (SELL)
        - Oscillator (RSI) in extreme within range
        - Stochastic %K/%D confirmation
        """
        close = data["close"]
        high = data["high"]
        low = data["low"]
        
        # Find recent high/low for range
        resistance = data["high"].rolling(20).max().iloc[-1]
        support = data["low"].rolling(20).min().iloc[-1]
        
        # Calculate RSI if not provided
        if "rsi" not in indicators:
            delta = close.diff()
            gain = (delta.where(delta > 0, 0)).rolling(14).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
            rs = gain / loss
            indicators["rsi"] = 100 - (100 / (1 + rs))
        
        rsi = indicators["rsi"].iloc[-1]
        current_close = close.iloc[-1]
        
        # BUY at range support: price near support, RSI oversold
        if current_close <= support * 1.005 and rsi < 30:
            # Wait for RSI recovery signal
            if len(indicators.get("rsi", [])) > 1:
                prev_rsi = indicators["rsi"].iloc[-2]
                if rsi > prev_rsi:  # recovering from oversold
                    sl = support * 0.998
                    risk = current_close - swing_low if False else support * 0.002  # simplified
                    # Actually calculate properly
                    swing_low = data["low"].rolling(10).min().iloc[-1]
                    sl = swing_low * 0.998
                    risk = current_close - swing_low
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
                        "timeframe": "M15",
                        "strategy": self.name,
                        "confidence": 65,
                        "supporting_evidence": ["Range support level", "RSI oversold", "Sideways market (ADX < 25)"],
                        "conflicting_evidence": [],
                        "expiry": None,
                    }
        
        # SELL at range resistance: price near resistance, RSI overbought
        if current_close >= resistance * 0.995 and rsi > 70:
            if len(indicators.get("rsi", [])) > 1:
                prev_rsi = indicators["rsi"].iloc[-2]
                if rsi < prev_rsi:  # declining from overbought
                    swing_high = data["high"].rolling(10).max().iloc[-1]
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
                        "timeframe": "M15",
                        "strategy": self.name,
                        "confidence": 65,
                        "supporting_evidence": ["Range resistance level", "RSI overbought", "Sideways market (ADX < 25)"],
                        "conflicting_evidence": [],
                        "expiry": None,
                    }
        
        return None


# -------------------------------------------------------------------------
# 4.8 Mean Reversion Strategy
# -------------------------------------------------------------------------

class MeanReversionStrategy(BaseStrategy):
    """Strategy: Mean Reversion
    
    Trade return to mean after extreme price moves.
    Use RSI extremes and Bollinger Band touches.
    """
    
    def __init__(self, **kwargs):
        super().__init__(name="mean_reversion", **kwargs)
    
    def should_execute(self, market_condition: Dict[str, Any]) -> bool:
        # Mean reversion works best in sideways markets
        adx = market_condition.get("adx", 20)
        return adx is not None and adx < 25
    
    def generate_signal(self, symbol: str, data: pd.DataFrame, 
                       indicators: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Generate mean reversion signal.
        
        Criteria:
        - Price at Bollinger Band extreme
        - RSI at extreme (overbought/oversold)
        - Price reversal candlestick pattern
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
        rsi = indicators.get("rsi", None)
        if "rsi" not in indicators:
            delta = close.diff()
            gain = (delta.where(delta > 0, 0)).rolling(14).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
            rs = gain / loss
            indicators["rsi"] = 100 - (100 / (1 + rs))
        
        rsi = indicators["rsi"].iloc[-1] if rsi else 50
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
                is_pin_bar = (body / total_range < 0.3) and (lower_wick / total_range > 0.6) and (upper_wick / total_range < 0.1)
            else:
                is_pin_bar = False
            
            # Also check for engulfing
            is_engulfing = (prev["close"] < prev["open"] and  # prev bearish
                           curr["close"] > curr["open"] and  # curr bullish
                           curr["open"] < prev["close"] and
                           curr["close"] > prev["open"])
            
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
                    "supporting_evidence": ["Price at lower Bollinger Band", "RSI oversold (< 30)", "Mean reversion setup"],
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
                is_pin_bar = (body / total_range < 0.3) and (upper_wick / total_range > 0.6) and (lower_wick / total_range < 0.1)
            else:
                is_pin_bar = False
            
            is_engulfing = (prev["close"] > prev["open"] and  # prev bullish
                           curr["close"] < curr["open"] and  # curr bearish
                           curr["open"] > prev["close"] and
                           curr["close"] < prev["open"])
            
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
                    "supporting_evidence": ["Price at upper Bollinger Band", "RSI overbought (> 70)", "Mean reversion setup"],
                    "conflicting_evidence": [],
                    "expiry": None,
                }
        
        return None