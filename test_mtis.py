"""Test script for MTIS engine."""
import sys
sys.path.insert(0, r"C:\Users\hp\OneDrive\Documents\deriv-mtis")

from mtis_engine import MTISEngine

engine = MTISEngine(app_id=1089)
result = engine.generate_signal(
    symbol="R_100",
    timeframe="M5",
    strategy_name="rsi_mean_reversion"
)

if result:
    print("Signal generated successfully")
    print("="*50)
    print(result["formatted_signal"])
    print("="*50)
    qa = result["quality_assessment"]
    print(f"\nQuality Score: {qa['quality_score']}/10")
    print(f"Quality %: {qa['quality_pct']:.1f}%")
    print(f"Recommendation: {qa['recommendation']}")
else:
    print("No signal generated")
    print("This is OK - may need proper market data")