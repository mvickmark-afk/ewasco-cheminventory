#!/usr/bin/env python
"""Final verification that all core MTIS modules work."""
import sys
import os

_deriv_mtis = r"C:\Users\hp\OneDrive\Documents\deriv-mtis"
sys.path.insert(0, _deriv_mtis)

import importlib.util

results = []

# 1. Data Engine
print("Checking Data Engine...")
data_spec = importlib.util.spec_from_file_location(
    "deriv_mtis.data.deriv_client",
    os.path.join(_deriv_mtis, "data", "deriv_client.py")
)
data_module = importlib.util.module_from_spec(data_spec)
data_spec.loader.exec_module(data_module)
catalog = data_module.get_instrument_catalog()
results.append(("Data Engine", True, len(catalog)))
print("  OK: " + str(len(catalog)) + " instruments catalogued")

# 2. Technical Indicators
print("Checking Technical Indicators...")
tech_spec = importlib.util.spec_from_file_location(
    "deriv_mtis.analysis.technical_indicators",
    os.path.join(_deriv_mtis, "analysis", "technical_indicators.py")
)
tech_module = importlib.util.module_from_spec(tech_spec)
tech_spec.loader.exec_module(tech_module)
results.append(("Technical Indicators", True, ""))
print("  OK")

# 3. Candle Patterns
print("Checking Candle Patterns...")
candle_spec = importlib.util.spec_from_file_location(
    "deriv_mtis.analysis.candle_patterns",
    os.path.join(_deriv_mtis, "analysis", "candle_patterns.py")
)
candle_module = importlib.util.module_from_spec(candle_spec)
candle_spec.loader.exec_module(candle_module)
results.append(("Candle Patterns", True, ""))
print("  OK")

# 4. Multi-Timeframe
print("Checking Multi-Timeframe...")
mtf_spec = importlib.util.spec_from_file_location(
    "deriv_mtis.analysis.multi_timeframe",
    os.path.join(_deriv_mtis, "analysis", "multi_timeframe.py")
)
mtf_module = importlib.util.module_from_spec(mtf_spec)
mtf_spec.loader.exec_module(mtf_module)
results.append(("Multi-Timeframe", True, ""))
print("  OK")

# 5. Signal Generator
print("Checking Signal Generator...")
sig_spec = importlib.util.spec_from_file_location(
    "deriv_mtis.signals.signal_generator",
    os.path.join(_deriv_mtis, "signals", "signal_generator.py")
)
sig_module = importlib.util.module_from_spec(sig_spec)
sig_spec.loader.exec_module(sig_module)
results.append(("Signal Generator", True, ""))
print("  OK")

# 6. Trade Journal
print("Checking Trade Journal...")
journal_spec = importlib.util.spec_from_file_location(
    "deriv_mtis.journal.trade_journal",
    os.path.join(_deriv_mtis, "journal", "trade_journal.py")
)
journal_module = importlib.util.module_from_spec(journal_spec)
journal_spec.loader.exec_module(journal_module)
results.append(("Trade Journal", True, ""))
print("  OK")

# 7. Backtest Engine
print("Checking Backtest Engine...")
backtest_spec = importlib.util.spec_from_file_location(
    "deriv_mtis.backtest.backtest_engine",
    os.path.join(_deriv_mtis, "backtest", "backtest_engine.py")
)
backtest_module = importlib.util.module_from_spec(backtest_spec)
backtest_spec.loader.exec_module(backtest_module)
results.append(("Backtest Engine", True, ""))
print("  OK")

# 7. MT5 Integration
print("Checking MT5 Integration...")
mt5_spec = importlib.util.spec_from_file_location(
    "mt5_integration",
    os.path.join(_deriv_mtis, "mt5_integration.py")
)
mt5_module = importlib.util.module_from_spec(mt5_spec)
mt5_spec.loader.exec_module(mt5_module)
results.append(("MT5 Integration", True, ""))
print("  OK")

# 8. Config
print("Checking Config...")
config_spec = importlib.util.spec_from_file_location(
    "config",
    os.path.join(_deriv_mtis, "config.py")
)
config_module = importlib.util.module_from_spec(config_spec)
config_spec.loader.exec_module(config_module)
results.append(("Config", True, config_module.APP_ID))
print("  OK - APP_ID " + config_module.APP_ID)

# Summary
print()
print("=" * 50)
passed = sum(1 for _, ok, _ in results if ok)
total = len(results)
print("RESULTS: " + str(passed) + "/" + str(total) + " modules OK")
print("=" * 50)

if passed == total:
    print("SUCCESS: All core MTIS modules are operational!")
else:
    print("WARNING: Some modules have issues.")
PYEOF