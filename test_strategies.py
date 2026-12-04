"""Test strategies module."""
import sys
import os

_deriv_mtis = r"C:\Users\hp\OneDrive\Documents\deriv-mtis"
sys.path.insert(0, _deriv_mtis)

import importlib.util

# Import base strategy
spec = importlib.util.spec_from_file_location(
    "strategies.base_strategy",
    os.path.join(_deriv_mtis, "strategies", "base_strategy.py")
)
base_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base_mod)

# Import strategies via package
spec2 = importlib.util.spec_from_file_location(
    "strategies.rsi_mean_reversion",
    os.path.join(_deriv_mtis, "strategies", "rsi_mean_reversion.py")
)
rsi_mod = importlib.util.module_from_spec(spec2)
spec2.loader.exec_module(rsi_mod)

import pandas as pd
import numpy as np

print("=" * 60)
print("TESTING STRATEGIES")
print("=" * 60)

# Test 1: Base Strategy
print("\n1. Base Strategy:")
strategy = base_mod.TrendContinuationStrategy()
print("   TrendContinuationStrategy created:", strategy.name)
print("   Stats initially:", strategy.get_performance_stats())

# Test 2: Generate signal with sample data
print("\n2. Generate Signal:")
np.random.seed(42)
prices = np.cumsum(np.random.randn(50)) + 105.0
closes = pd.Series(prices)
highs = closes + pd.Series(np.random.rand(50) * 0.5)
lows = closes - pd.Series(np.random.rand(50) * 0.5)
data = pd.DataFrame({
    "open": closes - 0.001,
    "high": highs,
    "low": lows,
    "close": closes,
    "volume": 1000,
})

indicators = {
    "ema20": closes.ewm(span=20, adjust=False).mean(),
    "ema50": closes.ewm(span=50, adjust=False).mean(),
    "rsi": pd.Series(np.random.rand(50) * 100 + 50),
}

signal = strategy.generate_signal("R_100", data, indicators)
if signal:
    print("   Signal generated: YES")
    print("   Direction:", signal.get("direction"))
    print("   Entry zone:", signal.get("entry_zone"))
    print("  SL:", signal.get("stop_loss"))
    print("  TP1:", signal.get("tp1"))
    print("  Risk/Reward:", signal.get("risk_to_reward"))
else:
    print("   Signal generated: NO (no conditions met)")

# Test 3: Update stats
print("\n3. Update Stats:")
strategy.update_stats({"pnl": 100, "direction": "BUY", "duration": 5, "exit_reason": "TP1"})
stats = strategy.get_performance_stats()
print("   Total trades:", stats["total_trades"])
print("   Win rate:", stats["win_rate"])
print("   Total PnL:", stats["total_pnl"])

# Test 4: RSI Mean Reversion Strategy
print("\n4. RSI Mean Reversion Strategy:")
rsi_strategy = rsi_mod.RSIMeanReversion()
rsi_signal = rsi_strategy.generate_signal("R_100", data, indicators)
if rsi_signal:
    print("   Signal generated: YES")
    print("   Direction:", rsi_signal.get("direction"))
    print("  SL:", rsi_signal.get("stop_loss"))
    print("  TP1:", rsi_signal.get("tp1"))
    print("  Risk/Reward:", rsi_signal.get("risk_to_reward"))
else:
    print("   Signal generated: NO (no conditions met)")

# Test 5: Should execute
print("\n5. Should Execute:")
market_condition = {"trend": "uptrend", "consecutive_losses": 0}
result = strategy.should_execute(market_condition)
print("   Should execute (uptrend, no losses):", result)

market_condition2 = {"trend": "uptrend", "consecutive_losses": 3}
result2 = strategy.should_execute(market_condition2)
print("   Should execute (uptrend, 3 losses):", result2)

print()
print("=" * 60)
print("STRATEGY TESTS COMPLETE")
print("=" * 60)