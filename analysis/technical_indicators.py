"""
MTIS Technical Indicator Engine

Provides calculations for all indicators specified in MTIS ch. 7.
Uses pandas DataFrames with OHLCV data.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Any


class TechnicalIndicators:
    """Container for all technical indicator calculations."""
    
    @staticmethod
    def ema(series: pd.Series, period: int) -> pd.Series:
        """Exponential Moving Average."""
        return series.ewm(alpha=1/period, min_periods=period, adjust=False).mean()
    
    @staticmethod
    def sma(series: pd.Series, period: int) -> pd.Series:
        """Simple Moving Average."""
        return series.rolling(window=period).mean()
    
    @staticmethod
    def rsi(series: pd.Series, period: int = 14) -> pd.Series:
        """Relative Strength Index."""
        delta = series.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        return rsi
    
    @staticmethod
    def macd(series: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> Dict:
        """MACD (Moving Average Convergence Divergence)."""
        fast_ema = TechnicalIndicators.ema(series, fast)
        slow_ema = TechnicalIndicators.ema(series, slow)
        macd_line = fast_ema - slow_ema
        signal_line = TechnicalIndicators.ema(macd_line, signal)
        histogram = macd_line - signal_line
        
        return {
            "macd": macd_line,
            "signal": signal_line,
            "histogram": histogram
        }
    
    @staticmethod
    def adx(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> Dict:
        """Average Directional Index (ADX)."""
        # Calculate +DM, -DM, TR
        plus_dm = high.diff()
        minus_dm = low.diff()
        plus_dm = plus_dm.where(plus_dm > minus_dm & (plus_dm > 0), 0)
        minus_dm = minus_dm.where(minus_dm > plus_dm & (minus_dm > 0), 0)
        
        tr = pd.concat([
            (high - low).abs(),
            (high - close.shift(1)).abs(),
            (low - close.shift(1)).abs()
        ], axis=1).max(axis=1)
        
        # Smoothed values
        tr_smooth = tr.rolling(period).mean()
        plus_dm_smooth = plus_dm.rolling(period).mean()
        minus_dm_smooth = minus_dm.rolling(period).mean()
        
        plus_di = 100 * (plus_dm_smooth / tr_smooth).abs()
        minus_di = 100 * (minus_dm_smooth / tr_smooth).abs()
        
        dx = 100 * (abs(plus_di - minus_di) / (plus_di + minus_di))
        adx_line = dx.rolling(period).mean()
        
        return {
            "adx": adx_line,
            "plus_di": plus_di,
            "minus_di": minus_di
        }
    
    @staticmethod
    def atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
        """Average True Range."""
        tr = pd.concat([
            (high - low).abs(),
            (high - close.shift(1)).abs(),
            (low - close.shift(1)).abs()
        ], axis=1).max(axis=1)
        return tr.rolling(period).mean()
    
    @staticmethod
    def bollinger_bands(series: pd.Series, period: int = 20, std: float = 2.0) -> Dict:
        """Bollinger Bands."""
        ma = TechnicalIndicators.sma(series, period)
        std_dev = series.rolling(period).std()
        upper = ma + (std_dev * std)
        lower = ma - (std_dev * std)
        width = upper - lower
        
        return {
            "upper": upper,
            "middle": ma,
            "lower": lower,
            "band_width": width,
            "price_position": (series - lower) / (upper - lower)  # 0 to 1
        }
    
    @staticmethod
    def stochastic(high: pd.Series, low: pd.Series, close: pd.Series, 
                   k_period: int = 14, d_period: int = 3) -> Dict:
        """Stochastic Oscillator."""
        lowest_low = low.rolling(window=k_period).min()
        highest_high = high.rolling(window=k_period).max()
        k_percent = 100 * (close - lowest_low) / (highest_high - lowest_low)
        d_percent = k_percent.rolling(window=d_period).mean()
        
        return {
            "k": k_percent,
            "d": d_percent
        }
    
    @staticmethod
    def williams_r(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
        """Williams %R."""
        highest_high = high.rolling(window=period).max()
        lowest_low = low.rolling(window=period).min()
        will_r = -100 * (highest_high - close) / (highest_high - lowest_low)
        return will_r
    
    @staticmethod
    def parabolic_sar(high: pd.Series, low: pd.Series, accel: float = 0.02, max_accel: float = 0.2) -> pd.Series:
        """Parabolic SAR (Simple implementation)."""
        # Basic PSAR - full algorithm is complex
        # This is a placeholder for the concept
        return pd.Series(index=high.index, dtype=float)
    
    @staticmethod
    def cci(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
        """Commodity Channel Index."""
        typical_price = (high + low + close) / 3
        sma_tp = TechnicalIndicators.sma(typical_price, period)
        mad = typical_price.rolling(period).apply(
            lambda x: np.mean(np.abs(x - np.mean(x))), raw=True
        )
        cci = (typical_price - sma_tp) / (0.015 * mad)
        return cci
    
    @staticmethod
    def momentum(series: pd.Series, period: int = 10) -> pd.Series:
        """Price momentum - simple rate of change."""
        return series.pct_change(period) * 100  # Percentage change
    
    @staticmethod
    def vortex(high: pd.Series, low: pd.Series, close: pd.Series, 
               period: int = 14) -> Dict:
        """Vortex Indicator."""
        # True range moving averages
        tr = pd.concat([
            (high - low).abs(),
            (high - close.shift(1)).abs(),
            (low - close.shift(1)).abs()
        ], axis=1).max(axis=1)
        
        vm_plus = (high - close.shift(1)).rolling(period).abs().sum()
        vm_minus = (low - close.shift(1)).rolling(period).abs().sum()
        
        vi_plus = vm_plus / tr.rolling(period).sum()
        vi_minus = vm_minus / tr.rolling(period).sum()
        
        return {
            "vi_plus": vi_plus,
            "vi_minus": vi_minus
        }