"""Test Deriv WebSocket connection with provided APP_ID."""
import sys
import os

_deriv_mtis_path = r"C:\Users\hp\OneDrive\Documents\deriv-mtis"
if _deriv_mtis_path not in sys.path:
    sys.path.insert(0, _deriv_mtis_path)

import importlib.util
spec = importlib.util.spec_from_file_location(
    "deriv_mtis.data.deriv_client",
    os.path.join(_deriv_mtis_path, "data", "deriv_client.py")
)
deriv_client_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deriv_client_module)

# Get DerivWebSocket class correctly
DerivWebSocket = getattr(deriv_client_module, "DerivWebSocket", None)
if DerivWebSocket is None:
    print("❌ DerivWebSocket not found in module")
    sys.exit(1)

SPEC = deriv_client_module.SYNTHETIC_INDEX_SPECS

import asyncio

async def test_connect():
    ws = DerivWebSocket(app_id="358MZHsfoT8QlQtQIJfpJ", token="")
    success = await ws.connect()
    if success:
        print("✅ Connected to Deriv WebSocket")
        
        # Get market data
        data = await ws.get_market_data("R_100")
        if data:
            price = data["price"]
            bid = data["bid"]
            ask = data["ask"]
            spread = data["spread"]
            print("Market data for R_100:")
            print(f"  price: {price}")
            print(f"  bid: {bid}")
            print(f"  ask: {ask}")
            print(f"  spread: {spread}")
        else:
            print("No market data received")
        
        # Stream ticks
        print("Streaming ticks (5 seconds)...")
        tick_count = 0
        async def tick_callback(tick):
            nonlocal tick_count
            tick_count += 1
        
        await ws.stream_ticks("R_100", tick_callback)
        await asyncio.sleep(5)
        print(f"Ticks received: {tick_count}")
        
        # Get synthetic index spec
        spec_data = SPEC.get("R_100", {})
        print(f"Synthetic index spec for R_100:")
        print(f"  name: {spec_data.get('name')}")
        print(f"  characteristics: {spec_data.get('characteristics')}")
        print(f"  note: {spec_data.get('note')}")
        
        await ws.disconnect()
        print("✅ Disconnected - test complete")
    else:
        print("❌ Failed to connect")

asyncio.run(test_connect())