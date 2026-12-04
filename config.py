"""Master Trade Intelligence System (MTIS) - Configuration"""

# Deriv API Settings
APP_ID = "358MZHsfoT8QlQtQIJfpJ"  # Provided by user
TOKEN = ""  # Leave empty for read-only WebSocket access; set for authenticated actions

# Synthetic indices to monitor (MTIS ch. 2 priority)
SYNTHETIC_PRIORITY = ["R_10", "R_25", "R_50", "R_75", "R_100"]

# Other markets
FOREX_PAIRS = ["R_ECN_USDJPY", "R_ECN_EURUSD", "R_ECN_GBPUSD"]
COMMODITIES = ["R_GOLD", "R_SILVER"]

# Risk Management Defaults
DEFAULT_RISK_PER_TRADE = 0.02  # Fraction of equity to risk per trade (2%)
DEFAULT_MAX_DAILY_LOSS = 0.05  # Maximum daily loss fraction (5%)
DEFAULT_RISK_REWARD_MIN = 1.5  # Minimum acceptable risk-reward ratio

# Timeframe configuration (MTIS ch. 6)
# - Higher timeframe: H4, H1
# - Intermediate timeframe: M30, M15
# - Entry timeframe: M5, M1

# Technical indicators settings (MTIS ch. 7)
# - EMA 9, 20, 50 and 200
# - RSI period 14, overbought 70, oversold 30
# - ATR period 14
# - Bollinger Bands period 20, 2.0 std

# Candle pattern recognition (MTIS ch. 5)
# - Engulfing, pin bars, hammers, shooting stars, doji
# - Inside bars, outside bars, marubozu
# - Tweezer tops and bottoms
# - Three-candle reversal patterns