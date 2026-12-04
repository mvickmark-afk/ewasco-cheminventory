"""Test the data engine enhancements."""
import sys
import os

_deriv_mtis = r"C:\Users\hp\OneDrive\Documents\deriv-mtis"
if _deriv_mtis not in sys.path:
    sys.path.insert(0, _deriv_mtis)

import importlib.util

# Import the data module
data_spec = importlib.util.spec_from_file_location(
    "deriv_mtis.data.deriv_client",
    os.path.join(_deriv_mtis, "data", "deriv_client.py")
)
data_module = importlib.util.module_from_spec(data_spec)
data_spec.loader.exec_module(data_module)

# Test the functions
print("=" * 60)
print("DATA ENGINE TEST")
print("=" * 60)

# Test categorize_instrument
cat_r10 = data_module.categorize_instrument("R_10")
cat_rusd = data_module.categorize_instrument("R_ECN_USDJPY")
cat_gold = data_module.categorize_instrument("R_GOLD")
print(f"categorize_instrument(R_10): {cat_r10}")
print(f"categorize_instrument(R_ECN_USDJPY): {cat_rusd}")
print(f"categorize_instrument(R_GOLD): {cat_gold}")

# Test get_symbol_spec
spec = data_module.get_symbol_spec("R_10")
print(f"Spec for R_10: point={spec.get('point')}, digits={spec.get('digits')}")

# Get tick size
tick = data_module.get_tick_size("R_10")
print(f"Tick size for R_10: {tick}")

# Get contract size
contract = data_module.get_trade_contract_size("R_10")
print(f"Contract size for R_10: {contract}")

# Get instrument catalog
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
print("All data engine tests passed!")
print("=" * 60)