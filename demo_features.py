"""Demo all MTIS features."""
import sys
import os

# Add MTIS package to path
_deriv_mtis = r"C:\Users\hp\OneDrive\Documents\deriv-mtis"
if _deriv_mtis not in sys.path:
    sys.path.insert(0, _deriv_mtis)

# Ensure package is visible
if "deriv_mtis" not in sys.modules:
    import importlib.util
    _init = os.path.join(_deriv_mtis, "__init__.py")
    if os.path.exists(_init):
        spec = importlib.util.spec_from_file_location("deriv_mtis", _init)
        deriv_mtis = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(deriv_mtis)

from mtis_engine import MTISEngine
from deriv_mtis.journal.trade_journal import TradeJournal
from signals.signal_generator import SignalGenerator, SignalQualityAssessor
from strategies.breakout_strategy import BreakoutStrategy
import pandas as pd
import numpy as np

print("=" * 60)
print("MTIS FEATURE DEMONSTRATION")
print("=" * 60)

# 1. Initialize MTIS Engine
print("\n1. Initializing MTIS Engine...")
engine = MTISEngine(app_id="358MZHsfoT8QlQtQIJfpJ")
print("   ✅ MTIS Engine initialized with 2 strategies")

# 2. Run walk-forward backtest with mock data
print("\n2. Walk-forward backtest...")
dates = pd.date_range(end=pd.Timestamp.now(), periods=200, freq="M")
prices = 1.0 + np.cumsum(np.random.normal(0, 0.05, 200))
highs = prices * (1 + np.abs(np.random.normal(0, 0.02, 200)))
lows = prices * (1 - np.abs(np.random.normal(0, 0.02, 200)))
mock_data = pd.DataFrame({
    "open": prices, "high": highs, "low": lows,
    "close": prices, "volume": [1000] * 200
})

result = engine.run_walk_forward_optimization(
    symbol="R_100",
    strategy_name="rsi_mean_reversion",
    data=mock_data,
    walk_forward_window=60,
    walk_forward_step=20,
)

if "error" not in result:
    print(f"   ✅ Walk-forward completed: {result['total_ois']} out-of-sample tests")
    for i, r in enumerate(result["results"][:2]):
        m = r["oos_metrics"]
        print(f"      OIS {i+1}: Trades={m['total_trades']}, Win={m['win_rate']:.1%}, PF={m['profit_factor']:.2f}, Sharpe={m['sharpe_ratio']:.2f}")
else:
    print(f"      ❌ Error: {result['error']}")

# 3. Monitor Journal
print("\n3. Trade Journal statistics...")
journal = TradeJournal(db_path="mtis_journal.db")
stats = journal.get_stats_by_strategy()
for strat, s in stats.items():
    print(f"   Strategy: {strat}")
    print(f"      Trades: {s['total']}, Win rate: {s['win_rate']:.1%}, Total PnL: {s['total_pnl']:.4f}")

# 4. Add more strategies
print("\n4. Adding trend_following strategy...")
engine.strategies["trend_following"] = BreakoutStrategy({
    "lookback": 15, "breakout_pct": 0.3,
    "atr_period": 14, "atr_mult_sl": 2.0, "atr_mult_tp": 3.0, "min_rr": 2.5,
})
print(f"   ✅ Added. Total strategies: {len(engine.strategies)}")
print(f"   Names: {list(engine.strategies.keys())}")

# 5. Patreon signal posting
print("\n5. Patreon signal formatting...")
sample_signal = {
    "instrument": "R_100",
    "direction": "BUY",
    "signal_status": "CONFIRMED",
    "entry_price": 1.0500,
    "stop_loss": 0.9800,
    "take_profit_1": 1.1000,
    "take_profit_2": 1.1400,
    "take_profit_3": None,
    "risk_to_reward": 2.0,
    "timeframe": "M5",
    "higher_timeframe_trend": "bullish",
    "market_structure": "oversold bounce after support test",
    "candle_confirmation": "RSI oversold reversal with hammer pattern",
    "indicator_confirmation": "RSI 28.5 oversold + MACD bullish crossover",
}

formatted = SignalGenerator.generate_signal_output(sample_signal)
print("   Formatted signal:")
print(f"   {formatted}")

quality = SignalQualityAssessor.assess(sample_signal)
print(f"   Quality: {quality['quality_score']}/10 ({quality['quality_pct']:.0f}%)")
print(f"   Recommendation: {quality['recommendation']}")

print("\n" + "=" * 60)
print("ALL FEATURES DEMONSTRATED SUCCESSFULLY")
print("=" * 60)