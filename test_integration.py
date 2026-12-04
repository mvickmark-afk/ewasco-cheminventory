"""Test full integration of data engine and MT5."""
import sys
import os

_deriv_mtis = r"C:\Users\hp\OneDrive\Documents\deriv-mtis"
if _deriv_mtis not in sys.path:
    sys.path.insert(0, _deriv_mtis)

import importlib.util

# Import data module
data_spec = importlib.util.spec_from_file_location(
    "deriv_mtis.data.deriv_client",
    os.path.join(_deriv_mtis, "data", "deriv_client.py")
)
data_module = importlib.util.module_from_spec(data_spec)
data_spec.loader.exec_module(data_module)

# Import MT5 integration
mt5_spec = importlib.util.spec_from_file_location(
    "mt5_integration",
    os.path.join(_deriv_mtis, "mt5_integration.py")
)
mt5_module = importlib.util.module_from_spec(mt5_spec)
mt5_spec.loader.exec_module(mt5_module)

# Import journal module
journal_spec = importlib.util.spec_from_file_location(
    "deriv_mtis.journal.trade_journal",
    os.path.join(_deriv_mtis, "journal", "trade_journal.py")
)
journal_module = importlib.util.module_from_spec(journal_spec)
journal_spec.loader.exec_module(journal_module)
TradeJournal = journal_module.TradeJournal

# Test data engine functions
print("=" * 60)
print("DATA ENGINE TEST")
print("=" * 60)

cat_r10 = data_module.categorize_instrument("R_10")
print(f"R_10 category: {cat_r10}")

spec = data_module.get_symbol_spec("R_10")
print(f"R_10 specs: point={spec.get('point')}, digits={spec.get('digits')}")

tick = data_module.get_tick_size("R_10")
print(f"Tick size for R_10: {tick}")

contract = data_module.get_trade_contract_size("R_10")
print(f"Contract size for R_10: {contract}")

catalog = data_module.get_instrument_catalog()
print(f"\nCatalog has {len(catalog)} instruments")
print(f"First 5: {list(catalog.keys())[:5]}")

# Test validate_candle_data
import pandas as pd
df = pd.DataFrame({
    "open": [1.0, 2.0],
    "high": [1.5, 3.0],
    "low": [0.5, 1.0],
    "close": [1.2, 2.5],
})
valid, reason = data_module.validate_candle_data(df)
print(f"Candle validation: valid={valid}, reason={reason}")

print()
print("=" * 60)
print("MT5 INTEGRATION TEST")
print("=" * 60)

# Test MT5 connection
MT5Connection = mt5_module.MT5Connection
MT5Bridge = mt5_module.MT5Bridge

mt5_conn = MT5Connection()
connected = mt5_conn.connect()
print(f"MT5 connected: {connected}")

if connected:
    price = mt5_conn.get_price("EURUSD")
    if price:
        bid = price["bid"]
        ask = price["ask"]
        print(f"EURUSD live: bid={bid:.5f}, ask={ask:.5f}")
        
        # Test bridge
        journal = TradeJournal(db_path="mt5_integration_test.db")
        bridge = MT5Bridge(mt5_conn, journal)
        
        test_signal = {
            "instrument": "EURUSD",
            "direction": "BUY",
            "entry_price": bid,
            "stop_loss": bid - 0.0050,
            "take_profit_1": bid + 0.0050,
            "risk_to_reward": 2.0,
            "timeframe": "M5",
        }
        
        result = bridge.execute_signal(test_signal)
        retcode = result.get("retcode", 0)
        ticket = result.get("ticket", 0)
        status = result.get("status", "unknown")
        print(f"Trade result: retcode={retcode}, ticket={ticket}, status={status}")
    
    # Cleanup
    import MetaTrader5 as mt5
    mt5.shutdown()
    print("MT5 connection closed")

print()
print("=" * 60)
print("INTEGRATION TEST COMPLETE")
print("=" * 60)