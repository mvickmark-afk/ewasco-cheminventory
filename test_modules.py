"""Test all repository modules can be imported."""
import sys
import os

_deriv_mtis = r"C:\Users\hp\OneDrive\Documents\deriv-mtis"
sys.path.insert(0, _deriv_mtis)

import importlib.util

# Check all major modules can be imported
print("=== REPOSITORY MODULE CHECK ===")
print()

modules = [
    ("config", os.path.join(_deriv_mtis, "config.py")),
    ("data/deriv_client", os.path.join(_deriv_mtis, "data", "deriv_client.py")),
    ("analysis/technical_indicators", os.path.join(_deriv_mtis, "analysis", "technical_indicators.py")),
    ("analysis/candle_patterns", os.path.join(_deriv_mtis, "analysis", "candle_patterns.py")),
    ("analysis/multi_timeframe", os.path.join(_deriv_mtis, "analysis", "multi_timeframe.py")),
    ("strategies/rsi_mean_reversion", os.path.join(_deriv_mtis, "strategies", "rsi_mean_reversion.py")),
    ("strategies/breakout_strategy", os.path.join(_deriv_mtis, "strategies", "breakout_strategy.py")),
    ("signals/signal_generator", os.path.join(_deriv_mtis, "signals", "signal_generator.py")),
    ("journal/trade_journal", os.path.join(_deriv_mtis, "journal", "trade_journal.py")),
    ("backtest/backtest_engine", os.path.join(_deriv_mtis, "backtest", "backtest_engine.py")),
    ("mt5_integration", os.path.join(_deriv_mtis, "mt5_integration.py")),
    ("mtis_engine", os.path.join(_deriv_mtis, "mtis_engine.py")),
]

results = []
for name, path in modules:
    try:
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        results.append((name, True, ""))
        print("  OK:", name)
    except Exception as e:
        results.append((name, False, str(e)[:50]))
        print("  FAIL:", name, "-", str(e)[:50])

print()
print("=== RESULTS ===")
passed = sum(1 for _, ok, _ in results if ok)
failed = sum(1 for _, ok, _ in results if not ok)
print("Passed:", passed, "/", len(results))
print("Failed:", failed, "/", len(results))

if failed > 0:
    print()
    print("Failed modules:")
    for name, ok, err in results:
        if not ok:
            print("  -", name, "-", err)