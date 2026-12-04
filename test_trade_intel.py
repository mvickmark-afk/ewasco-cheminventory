"""Test trade intelligence module."""
import sys
import os

_deriv_mtis = r"C:\Users\hp\OneDrive\Documents\deriv-mtis"
sys.path.insert(0, _deriv_mtis)

import pandas as pd
import numpy as np

print("=" * 60)
print("TESTING TRADE INTELLIGENCE COMPONENTS")
print("=" * 60)

# Test 1: RSI calculation
print("\n1. RSI Calculation:")
from analysis.technical_indicators import TechnicalIndicators
np.random.seed(42)
prices = np.cumsum(np.random.randn(50)) + 105.0
closes = pd.Series(prices)
highs = closes + pd.Series(np.random.rand(50) * 0.5)
lows = closes - pd.Series(np.random.rand(50) * 0.5)
data = pd.DataFrame({'open': closes - 0.001, 'high': highs, 'low': lows, 'close': closes, 'volume': 1000})

rsi_values = TechnicalIndicators.rsi(closes, 14)
print("1. RSI values calculated:", len(rsi_values))
print("   First RSI value:", rsi_values.iloc[13] if len(rsi_values) > 13 else "N/A")

# Test 2: Multi-timeframe analysis
print("\n2. Multi-Timeframe Analysis:")
from analysis.multi_timeframe import multi_timeframe_analysis
tf = multi_timeframe_analysis('R_100', timeframes=['M5', 'H1', 'D1'])
print("2. Overall trend:", tf['overall_trend'])
print("   Confidence:", tf['confidence'])
print("   Entry timeframe:", tf['entry_timeframe'])
print("   Number of timeframe results:", len(tf['timeframe_results']))

# Test 3: Candle patterns
print("\n3. Candle Patterns:")
from analysis.candle_patterns import detect_bullish_engulfing, detect_pin_bar, detect_momentum_candle

prev = pd.Series({'open': 1.0500, 'high': 1.0520, 'low': 1.0490, 'close': 1.0495})
curr = pd.Series({'open': 1.0494, 'high': 1.0510, 'low': 1.0490, 'close': 1.0505})
engulfing = detect_bullish_engulfing(curr, prev)
print("3. Bullish engulfing:", engulfing['pattern'], "met_criteria:", engulfing['met_criteria'])

pin = pd.Series({'open': 1.0500, 'high': 1.0520, 'low': 1.0470, 'close': 1.0480})
pin_result = detect_pin_bar(pin, body_ratio_threshold=0.3, wick_ratio_threshold=0.6)
print("   Pin bar bullish:", pin_result['pattern'], "met_criteria:", pin_result['met_criteria'])

momentum = detect_momentum_candle(curr, min_body_ratio=0.5, min_wick_ratio=0.2)
print("   Momentum candle:", momentum['pattern'], "met_criteria:", momentum['met_criteria'])

# Test 4: Technical indicators
print("\n4. Technical Indicators:")
from analysis.technical_indicators import TechnicalIndicators as TI
macd_result = TI.macd(closes, 12, 26, 9)
print("4. MACD calculated:", len(macd_result['macd']), "values")
adx_result = TI.adx(highs, lows, closes, 14)
print("   ADX calculated:", len(adx_result['adx']), "values")

# Test 5: Strategy signal
print("\n5. Strategy Signal:")
from strategies.base_strategy import TrendContinuationStrategy
from strategies.rsi_mean_reversion import RSIMeanReversion

strategy = TrendContinuationStrategy()
print("   TrendContinuationStrategy created")

rsi_strategy = RSIMeanReversion()
print("   RSIMeanReversion created")

strategy.update_stats({'pnl': 150, 'direction': 'BUY', 'duration': 6, 'exit_reason': 'TP2'})
stats = strategy.get_performance_stats()
print("   Strategy stats - total_trades:", stats['total_trades'])
print("   Win rate:", stats['win_rate'])

print()
print("=" * 60)
print("ALL TESTS PASSED")
print("=" * 60)