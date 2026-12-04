"""
MTIS Breakout Strategy

Per MTIS ch. 9: Strategy Intelligence Engine.
Breakout strategy with multi-timeframe confirmation and volatility filter.
"""

import pandas as pd
import numpy as np
from typing import Dict, Optional, Any
from .base_strategy import BaseStrategy


class BreakoutStrategy(BaseStrategy):
    """Breakout strategy with multi-timeframe confirmation."""
    
    name = "breakout"
    description = "Price breakout from consolidation with trend filter"
    
    def __init__(self, parameters: Dict = None):
        super().__init__(parameters)
        self.lookback = self.parameters.get("lookback", 20)  # Candles for range
        self.breakout_pct = self.parameters.get("breakout_pct", 0.5)  # % above/below
        self.atr_period = self.parameters.get("atr_period", 14)
        self.atr_mult_sl = self.parameters.get("atr_mult_sl", 1.5)  # ATR multiples for SL
        self.atr_mult_tp = self.parameters.get("atr_mult_tp", 2.5)  # ATR multiples for TP
        self.min_rr = self.parameters.get("min_rr", 2.0)  # Minimum risk-reward
        self.use_higher_tf_filter = self.parameters.get("use_higher_tf_filter", True)
        self.higher_tf_for_filter = self.parameters.get("higher_tf_for_filter", "H1")
        
    def generate_signal(self, 
                        data: pd.DataFrame, 
                        symbol: str,
                        timeframe: str = "M5") -> Optional[Dict]:
        """Generate breakout signal.
        
        Returns signal dict or None if no valid breakout setup.
        """
        if data.empty or len(data) < self.lookback + 5:
            return None
        
        # Calculate range from lookback candles (exclude current)
        lookback_data = data.iloc[:-1] if len(data) > self.lookback else data
        range_high = lookback_data['high'].iloc[-self.lookback:-1].max()
        range_low = lookback_data['low'].iloc[-self.lookback:-1].min()
        range_size = range_high - range_low
        
        if range_size == 0:
            return None
        
        # Current candle (latest)
        latest = data.iloc[-1]
        latest_close = float(latest['close'])
        latest_high = float(latest['high'])
        latest_low = float(latest['low'])
        latest_open = float(latest['open'])
        
        # Calculate ATR for SL/TP
        atr = self._calculate_atr(data, self.atr_period)
        latest_atr = float(atr.iloc[-1]) if not np.isnan(float(atr.iloc[-1])) else range_size * 0.3
        
        signal = None
        
        # LONG breakout: close above range_high + breakout_pct% of range
        long_threshold = range_high + (range_size * self.breakout_pct / 100)
        
        if latest_close > long_threshold:
            # Bullish breakout
            # Check higher timeframe trend (simplified)
            higher_tf_bullish = self._check_higher_tf_trend(data, "bullish")
            
            if higher_tf_bullish or self._is_valid_breakout_context(data, "long"):
                # Entry on break of threshold
                entry_price = max(latest_high, long_threshold)
                
                # SL: below range low or ATR-based
                sl_distance = max(range_low - entry_price, -latest_atr * self.atr_mult_sl)
                sl_price = entry_price + sl_distance  # negative distance means below
                
                # TP: ATR-based
                tp_distance = latest_atr * self.atr_mult_tp
                tp_price_1 = entry_price + tp_distance * 1.0
                tp_price_2 = entry_price + tp_distance * 2.0
                tp_price_3 = entry_price + tp_distance * 3.0
                
                # Risk-reward calculation
                risk = abs(entry_price - sl_price)
                if risk > 0:
                    rr_1 = (tp_price_1 - entry_price) / risk if tp_price_1 > entry_price else 0
                    rr_2 = (tp_price_2 - entry_price) / risk if tp_price_2 > entry_price else 0
                    
                    if rr_1 >= self.min_rr or rr_2 >= self.min_rr:
                        confidence = min(1.0, (latest_close - long_threshold) / range_size + 0.3)
                        
                        signal = {
                            "instrument": symbol,
                            "direction": "BUY",
                            "signal_status": "CONFIRMED",
                            "entry_price": entry_price,
                            "stop_loss": sl_price,
                            "take_profit_1": tp_price_1,
                            "take_profit_2": tp_price_2,
                            "take_profit_3": tp_price_3,
                            "risk_to_reward": max(rr_1, rr_2),
                            "timeframe": timeframe,
                            "higher_timeframe_trend": "bullish" if higher_tf_bullish else "neutral",
                            "market_structure": "breakout from consolidation",
                            "candle_confirmation": "close above resistance",
                            "indicator_confirmation": f"Breakout {latest_close:.5f} > {long_threshold:.5f}"
                        }
        
        # SHORT breakout: close below range_low - breakout_pct% of range
        short_threshold = range_low - (range_size * self.breakout_pct / 100)
        
        if latest_close < short_threshold:
            # Bearish breakout
            higher_tf_bearish = self._check_higher_tf_trend(data, "bearish")
            
            if higher_tf_bearish or self._is_valid_breakout_context(data, "short"):
                entry_price = min(latest_low, short_threshold)
                
                # SL: above range high or ATR-based
                sl_distance = max(entry_price - range_high, latest_atr * self.atr_mult_sl)
                sl_price = entry_price + sl_distance  # positive means above
                
                # TP: ATR-based
                tp_distance = latest_atr * self.atr_mult_tp
                tp_price_1 = entry_price - tp_distance * 1.0
                tp_price_2 = entry_price - tp_distance * 2.0
                tp_price_3 = entry_price - tp_distance * 3.0
                
                # Risk-reward calculation
                risk = abs(sl_price - entry_price)
                if risk > 0:
                    rr_1 = (entry_price - tp_price_1) / risk if tp_price_1 < entry_price else 0
                    rr_2 = (entry_price - tp_price_2) / risk if tp_price_2 < entry_price else 0
                    
                    if rr_1 >= self.min_rr or rr_2 >= self.min_rr:
                        confidence = min(1.0, (short_threshold - latest_close) / range_size + 0.3)
                        
                        signal = {
                            "instrument": symbol,
                            "direction": "SELL",
                            "signal_status": "CONFIRMED",
                            "entry_price": entry_price,
                            "stop_loss": sl_price,
                            "take_profit_1": tp_price_1,
                            "take_profit_2": tp_price_2,
                            "take_profit_3": tp_price_3,
                            "risk_to_reward": max(rr_1, rr_2),
                            "timeframe": timeframe,
                            "higher_timeframe_trend": "bearish" if higher_tf_bearish else "neutral",
                            "market_structure": "breakdown from consolidation",
                            "candle_confirmation": "close below support",
                            "indicator_confirmation": f"Breakdown {latest_close:.5f} < {short_threshold:.5f}"
                        }
        
        return signal
    
    def _calculate_atr(self, data: pd.DataFrame, period: int) -> pd.Series:
        """Calculate Average True Range."""
        high = data['high']
        low = data['low']
        close = data['close']
        
        tr = pd.concat([
            (high - low).abs(),
            (high - close.shift(1)).abs(),
            (low - close.shift(1)).abs()
        ], axis=1).max(axis=1)
        
        return tr.rolling(window=period).mean()
    
    def _check_higher_tf_trend(self, data: pd.DataFrame, direction: str) -> bool:
        """Check higher timeframe trend (simplified placeholder)."""
        # In full implementation would use actual higher timeframe data
        # For now, use simple price momentum check
        if len(data) < 20:
            return True  # Assume valid if not enough data
        
        closes = data['close']
        # Compare first half vs second half of data
        mid = len(closes) // 2
        first_half_change = (closes.iloc[mid] - closes.iloc[0]) / closes.iloc[0] * 100
        second_half_change = (closes.iloc[-1] - closes.iloc[mid]) / closes.iloc[mid] * 100
        
        if direction == "bullish":
            return second_half_change > first_half_change * 0.5
        else:
            return second_half_change < first_half_change * 0.5
    
    def _is_valid_breakout_context(self, data: pd.DataFrame, direction: str) -> bool:
        """Check if breakout context is valid."""
        # Basic check: not breaking in direction of strong existing trend
        if len(data) < 30:
            return True
        
        closes = data['close']
        # Calculate if trend is strong in opposite direction
        sma_20 = closes.rolling(20).mean().iloc[-1]
        current_price = closes.iloc[-1]
        
        if direction == "long":
            # For long breakout, not price well above SMA indicating strong uptrend
            # (which would make breakout less likely to add value)
            return current_price < sma_20 * 1.05  # Not excessively above SMA
        else:
            return current_price > sma_20 * 0.95  # Not excessively below SMA