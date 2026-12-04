"""Test Deriv WebSocket connection with provided APP_ID."""
import sys
import os

# Add MTIS package to path
_deriv_mtis_path = r"C:\Users\hp\OneDrive\Documents\deriv-mtis"
if _deriv_mtis_path not in sys.path:
    sys.path.insert(0, _deriv_mtis_path)

# Import the data module directly using its file path
import importlib.util
spec = importlib.util.spec_from_file_location(
    "deriv_mtis.data.deriv_client",
    os.path.join(_deriv_mtis_path, "data", "deriv_client.py")
)
deriv_client_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deriv_client_module)
DerivWebSocket = deriv_client_module.DerviWebSocket

print(f"DerivWebSocket imported from: {deriv_client_module.__file__}")
print(f"APP_ID in module: {deriv_client_module.__dict__.get('APP_ID', 'not set')}")

import asyncio

async def test_connect():
    ws = DerivWebSocket(app_id="358MZHsfoT8QlQtQIJfpJ", token="")
    success = await ws.connect()
    if success:
        print("✅ Connected to Deriv WebSocket")
        
        # Try to get market data for R_100
        data = await ws.get_market_data("R_100")
        if data:
            print(f"Market data for R_100: price={data['price']}, bid={data['bid']}, ask={data['ask']}, spread={data['spread']}")
        else:
            print("No market data received (may need subscription)")
        
        # Try to stream ticks
        print("Streaming ticks (5 seconds)...")
        tick_count = 0
        async def tick_callback(tick):
            nonlocal tick_count
            tick_count += 1
            if tick_count <= 5:
                price = tick["price"]
                ts = tick["timestamp"]
                print(f"  Tick: {price} at {ts}")
        
        await ws.stream_ticks("R_100", tick_callback)
        await asyncio.sleep(5)
        
        print(f"Received {tick_count} ticks in 5 seconds")
        
        # Get synthetic index spec
        spec = ws.get_synthetic_index_spec("R_100")
        print(f"Synthetic index spec for R_100: {spec}")
        
        await ws.disconnect()
        print("✅ Disconnected")
    else:
        print("❌ Failed to connect")

asyncio.run(test_connect())