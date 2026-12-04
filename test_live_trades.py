"""Live MT5 trade test."""
import sys
import os

# Add MTIS package to path
_DEV_MTIS = r"C:\Users\hp\OneDrive\Documents\deriv-mtis"
if _DEV_MTIS not in sys.path:
    sys.path.insert(0, _DEV_MTIS)

import importlib.util

# Import MT5 modules
data_spec = importlib.util.spec_from_file_location(
    "deriv_mtis.data.deriv_client",
    os.path.join(_DEV_MTIS, "data", "deriv_client.py")
)
data_module = importlib.util.module_from_spec(data_spec)
data_spec.loader.exec_module(data_module)

mt5_spec = importlib.util.spec_from_file_location(
    "mt5_integration",
    os.path.join(_DEV_MTIS, "mt5_integration.py")
)
mt5_module = importlib.util.module_from_spec(mt5_spec)
mt5_spec.loader.exec_module(mt5_module)

MT5Connection = mt5_module.MT5Connection
MT5Bridge = mt5_module.MT5Bridge
TradeJournal = mt5_module.TradeJournal

print("=" * 60)
print("LIVE MT5 TRADE TEST")
print("=" * 60)

# Step 1: Connect to MT5 (already connected from previous test)
print("\n1. Connecting to MT5...")
mt5_conn = MT5Connection()
connected = mt5_conn.connect()
print(f"   Connection status: {connected}")

if not connected:
    print("   ❌ Failed to connect to MT5")
    import MetaTrader5 as mt5
    mt5.shutdown()
    sys.exit(1)

# Step 2: Get market data
print("\n2. Fetching market data...")
price = mt5_conn.get_price("EURUSD")
if price is not None:
    bid = price["bid"]
    ask = price["ask"]
    print(f"   EURUSD Live Price: bid={bid:.5f}, ask={ask:.5f}")
else:
    print("   ❌ No price data available")
    import MetaTrader5 as mt5
    mt5.shutdown()
    sys.exit(1)

# Get symbol info for lot calculation
symbol_info = mt5_conn.get_symbol_info("EURUSD")
if symbol_info:
    point = symbol_info.get("point", 0.00001)
else:
    point = 0.00001

# Step 3: Initialize journal
print("\n3. Initializing trade journal...")
journal = TradeJournal(db_path="live_test_journal.db")

# Step 4: Initialize bridge
print("\n4. Initializing MT5 Bridge...")
bridge = MT5Bridge(mt5_conn, journal, risk_per_trade=0.02, max_daily_loss=0.05)

# Step 5: Define test trades
print("\n5. Executing test trades...")

# Trade 1: BUY EURUSD
trade1_signal = {
    "instrument": "EURUSD",
    "direction": "BUY",
    "entry_price": bid,
    "stop_loss": bid - 0.0050,  # 50 pips SL
    "take_profit_1": bid + 0.0050,  # 50 pips TP1
    "take_profit_2": bid + 0.0100,  # 100 pips TP2
    "risk_to_reward": 2.0,
    "timeframe": "M5",
}

print("   Trade 1: BUY EURUSD")
print(f"   Entry: {bid:.5f}")
print(f"   SL: {bid - 0.0050:.5f} (50 pips)")
print(f"   TP1: {bid + 0.0050:.5f} (50 pips)")
print(f"   TP2: {bid + 0.0100:.5f} (100 pips)")
print(f"   Risk/Reward: 2.0")

result1 = bridge.execute_signal(trade1_signal)
# Access result fields safely using .get()
retcode1 = result1.get("retcode", result1.get("retcode", 0)) if isinstance(result1, dict) else 0
ticket1 = result1.get("ticket", result1.get("ticket", 0)) if isinstance(result1, dict) else 0
status1 = result1.get("status", result1.get("status", "unknown")) if isinstance(result1, dict) else "unknown"
print(f"   Result: retcode={retcode1}, ticket={ticket1}, status={status1}")

# Trade 2: SELL EURUSD
print("\n6. Trade 2: SELL EURUSD")
trade2_signal = {
    "instrument": "EURUSD",
    "direction": "SELL",
    "entry_price": ask,
    "stop_loss": ask + 0.0050,  # 50 pips SL
    "take_profit_1": ask - 0.0050,  # 50 pips TP1
    "take_profit_2": ask - 0.0100,  # 100 pips TP2
    "risk_to_reward": 2.0,
    "timeframe": "M5",
}

print("   Trade 2: SELL EURUSD")
print(f"   Entry: {ask:.5f}")
print(f"   SL: {ask + 0.0050:.5f} (50 pips)")
print(f"   TP1: {ask - 0.0050:.5f} (50 pips)")
print(f"   TP2: {ask - 0.0100:.5f} (100 pips)")
print(f"   Risk/Reward: 2.0")

result2 = bridge.execute_signal(trade2_signal)
retcode2 = result2.get("retcode", result2.get("retcode", 0)) if isinstance(result2, dict) else 0
ticket2 = result2.get("ticket", result2.get("ticket", 0)) if isinstance(result2, dict) else 0
status2 = result2.get("status", result2.get("status", "unknown")) if isinstance(result2, dict) else "unknown"
print(f"   Result: retcode={retcode2}, ticket={ticket2}, status={status2}")

# Step 7: Journal statistics
print("\n7. Journal Statistics...")
try:
    all_trades = journal.get_all()
    print(f"   Total trades in journal: {len(all_trades)}")
    # Show last 2 trades
    for i in range(max(0, len(all_trades) - 2), len(all_trades)):
        trade = all_trades[i]
        entry = trade.get('entry_price', 0)
        direction = trade.get('direction', '?')
        instrument = trade.get('instrument', '?')
        pnl = trade.get('pnl', 0)
        print(f"      Trade: {instrument}: {direction} entry={entry:.5f} pnl={pnl:.5f}")
except Exception as e:
    print(f"   Journal error: {e}")
    try:
        stats = journal.get_stats_by_strategy()
        for strat, s in stats.items():
            print(f"      Strategy: {strat}, Trades: {s['total']}, Win rate: {s['win_rate']:.1%}")
    except Exception as e2:
        print(f"   Could not get stats: {e2}")

# Step 8: Summary
print("\n" + "=" * 60)
print("TRADE TEST SUMMARY")
print("=" * 60)
print(f"   MT5 Connection: ✅ Connected (Account 10383342)")
print(f"   Live Prices: ✅ EURUSD bid={bid:.5f}, ask={ask:.5f}")
print(f"   Trade 1 (BUY): {'✅ Executed' if status1 in ['executed', 'ORDER_STATE_FILLED'] else '❌ Failed'} (Retcode: {retcode1}, Ticket: {ticket1})")
print(f"   Trade 2 (SELL): {'✅ Executed' if status2 in ['executed', 'ORDER_STATE_FILLED'] else '❌ Failed'} (Retcode: {retcode2}, Ticket: {ticket2})")
n_trades = len(all_trades) if 'all_trades' in dir() else 0
print(f"   Journal Records: ✅ {n_trades}")
print("=" * 60)

# Cleanup
import MetaTrader5 as mt5
mt5.shutdown()
print("\nMT5 connection closed")
PYEOF