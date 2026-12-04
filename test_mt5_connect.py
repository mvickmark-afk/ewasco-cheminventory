"""Test MT5 connection."""
import sys
import os

_deriv_mtis = r"C:\Users\hp\OneDrive\Documents\deriv-mtis"
if _deriv_mtis not in sys.path:
    sys.path.insert(0, _deriv_mtis)

import importlib.util

# First import the data module
data_spec = importlib.util.spec_from_file_location(
    "deriv_mtis.data.deriv_client",
    os.path.join(_deriv_mtis, "data", "deriv_client.py")
)
data_module = importlib.util.module_from_spec(data_spec)
data_spec.loader.exec_module(data_module)

# Now import mt5_integration
mt5_spec = importlib.util.spec_from_file_location(
    "mt5_integration",
    os.path.join(_deriv_mtis, "mt5_integration.py")
)
mt5_module = importlib.util.module_from_spec(mt5_spec)
mt5_spec.loader.exec_module(mt5_module)

MT5Connection = mt5_module.MT5Connection
MT5Bridge = mt5_module.MT5Bridge
TradeJournal = mt5_module.TradeJournal

print("Creating MT5 connection...")
mt5_conn = MT5Connection()
connected = mt5_conn.connect()
print(f"Connected: {connected}")

if connected:
    print("Getting EURUSD price...")
    price = mt5_conn.get_price("EURUSD")
    if price is not None:
        bid = price["bid"]
        ask = price["ask"]
        print(f"EURUSD: bid={bid:.5f}, ask={ask:.5f}")
    else:
        print("No price data")
    
    info = mt5_conn.get_symbol_info("EURUSD")
    if info is not None:
        print(f"EURUSD spec: trade_mode={info['trade_mode']}, calc_mode={info['calc_mode']}")
    
    # Test bridge
    journal = TradeJournal(db_path="mt5_demo_journal.db")
    bridge = MT5Bridge(mt5_conn, journal)
    
    test_signal = {
        "instrument": "EURUSD",
        "direction": "BUY",
        "entry_price": price["bid"] if price else 1.0500,
        "stop_loss": 1.0400,
        "take_profit_1": 1.0600,
        "risk_to_reward": 2.0,
        "timeframe": "M5",
    }
    
    print("Executing test signal...")
    result = bridge.execute_signal(test_signal)
    retcode = result["retcode"]
    ticket = result["ticket"]
    status = result["status"]
    print(f"Order result: retcode={retcode}, ticket={ticket}, status={status}")
else:
    print("MT5 not connected - running in demo mode")
    price = {"bid": 1.0500, "ask": 1.0505}
    journal = TradeJournal(db_path="mt5_demo_journal.db")
    bridge = MT5Bridge(mt5_conn, journal)
    
    test_signal = {
        "instrument": "R_100",
        "direction": "BUY",
        "entry_price": 1.0500,
        "stop_loss": 0.9800,
        "take_profit_1": 1.1000,
        "risk_to_reward": 2.0,
        "timeframe": "M5",
    }
    
    print("Executing demo signal...")
    result = bridge.execute_signal(test_signal)
    retcode = result["retcode"]
    ticket = result["ticket"]
    status = result["status"]
    print(f"Demo order result: retcode={retcode}, ticket={ticket}, status={status}")

print("MT5 connection test complete")