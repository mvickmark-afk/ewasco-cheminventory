"""Test MT5 integration."""
import sys
import os

_deriv_mtis = r"C:\Users\hp\OneDrive\Documents\deriv-mtis"
if _deriv_mtis not in sys.path:
    sys.path.insert(0, _deriv_mtis)

from mt5_integration import MT5Connection, MT5Bridge
from deriv_mtis.journal.trade_journal import TradeJournal
import pandas as pd

print("=" * 60)
print("MT5 INTEGRATION TEST")
print("=" * 60)

# 1. Initialize MT5 connection
print("\n1. Initializing MT5 connection...")
mt5_conn = MT5Connection()
connected = mt5_conn.connect()
print(f"   MT5 connected: {connected}")

# 2. Get market data
print("\n2. Getting market data...")
if connected:
    price = mt5_conn.get_price("EURUSD")
    if price:
        print(f"   EURUSD live price: bid={price['bid']:.5f}, ask={price['ask']:.5f}")
    else:
        print("   No price data available")
    
    info = mt5_conn.get_symbol_info("EURUSD")
    if info:
        print(f"   EURUSD spec: trade_mode={info['trade_mode']}, calc_mode={info['calc_mode']}")
    
    # Test bridge
    journal = TradeJournal(db_path="mt5_test_journal.db")
    bridge = MT5Bridge(mt5_conn, journal)
    
    # Test signal execution
    test_signal = {
        "instrument": "EURUSD",
        "direction": "BUY",
        "entry_price": price["bid"] if price else 1.0500,
        "stop_loss": 1.0400,
        "take_profit_1": 1.0600,
        "take_profit_2": 1.0700,
        "risk_to_reward": 2.0,
        "timeframe": "M5",
    }
    
    print("\n3. Executing test signal...")
    result = bridge.execute_signal(test_signal)
    print(f"   Order result: retcode={result['retcode']}, ticket={result['ticket']}, status={result['status']}")
else:
    print("   MT5 not connected - using demo data")
    price = {"bid": 1.0500, "ask": 1.0505}
    info = {"trade_mode": 0, "calc_mode": 3}
    
    journal = TradeJournal(db_path="mt5_test_journal.db")
    bridge = MT5Bridge(mt5_conn, journal)
    
    test_signal = {
        "instrument": "R_100",
        "direction": "BUY",
        "entry_price": 1.0500,
        "stop_loss": 0.9800,
        "take_profit_1": 1.1000,
        "take_profit_2": 1.1400,
        "risk_to_reward": 2.0,
        "timeframe": "M5",
    }
    
    result = bridge.execute_signal(test_signal)
    print(f"   Order result: retcode={result['retcode']}, ticket={result['ticket']}, status={result['status']}")

# 4. Journal stats
print("\n4. Journal statistics...")
try:
    j = TradeJournal(db_path="mt5_test_journal.db")
    stats = j.get_stats_by_strategy()
    for strat, s in stats.items():
        print(f"   Strategy: {strat}, Trades: {s['total']}, Win rate: {s['win_rate']:.1%}")
except Exception as e:
    print(f"   Journal error: {e}")

print("\n" + "=" * 60)
print("MT5 INTEGRATION TEST COMPLETE")
print("=" * 60)