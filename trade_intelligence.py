"""MTIS Trade Intelligence - Phase 5

Per MTIS ch. 5 & 6: Trade Intelligence
For every instrument, produce BUY/SELL/WAIT decisions with full evidence.
"""

import sys
import os

# Ensure package path is set for relative imports
if "__file__" in globals() and "deriv-mtis" in str(__file__):
    sys.path.insert(0, r"C:\Users\hp\OneDrive\Documents\deriv-mtis")

from data.deriv_client import (
    categorize_instrument,
    get_instrument_catalog,
    get_symbol_spec,
    get_tick_size,
    get_trade_contract_size,
    validate_candle_data,
)
from analysis.technical_indicators import TechnicalIndicators
from analysis.candle_patterns import (
    detect_bullish_engulfing,
    detect_bearish_engulfing,
    detect_pin_bar,
    detect_inside_bar,
    detect_outside_bar,
    detect_momentum_candle,
    analyze_wick_body,
    get_candle_body,
    get_candle_upper_wick,
    get_candle_lower_wick,
    get_candle_total_range,
    get_body_ratio,
    get_upper_wick_ratio,
    get_lower_wick_ratio,
)
from analysis.trend_intelligence import TrendAnalysis
from analysis.multi_timeframe import (
    analyze_timeframe,
    multi_timeframe_analysis,
    TIMEFRAMES,
    higher_tf,
    lower_tf,
)
from strategies.base_strategy import BaseStrategy
from mt5_integration import MT5Connection, MT5Bridge
from journal.trade_journal import TradeJournal


# ---------------------------------------------------------------------------
# Trade Decision Enum
# ---------------------------------------------------------------------------

DECISION_BUY = "BUY"
DECISION_SELL = "SELL"
DECISION_WAIT = "WAIT"


# ---------------------------------------------------------------------------
# Trade Intelligence Engine
# ---------------------------------------------------------------------------

class TradeIntelligence:
    """Core trade intelligence engine that produces BUY/SELL/WAIT decisions.

    For each instrument, evaluates:
    - Technical evidence (candlesticks, trends, momentum, volatility)
    - Multi-timeframe alignment
    - Strategy signals
    - Risk engine constraints
    - Produces decision with full evidence trail
    """

    def __init__(self, risk_engine=None, **kwargs):
        self.risk_engine = risk_engine
        self.kwargs = kwargs
        self.signal_history = []
        self.decision_history = []

    def evaluate_instrument(
        self,
        symbol: str,
        mt5_conn: MT5Connection,
        journal: TradeJournal,
        strategy_engine: type = None,
        **kwargs,
    ) -> Dict[str, Any]:
        """Evaluate one instrument and produce a trade decision.

        Returns dict with:
        - decision: BUY/SELL/WAIT
        - entry_zone: price range
        - stop_loss: float
        - tp1, tp2, tp3: float
        - risk_to_reward: float
        - confidence: float (0-100)
        - supporting_evidence: list of strings
        - conflicting_evidence: list of strings
        - multi_timeframe_alignment: str
        - strategy: str
        - expiry: datetime or None
        - invalidation_conditions: list
        """
        # Initialize decision
        decision = {
            "decision": DECISION_WAIT,
            "entry_zone": None,
            "stop_loss": None,
            "tp1": None,
            "tp2": None,
            "tp3": None,
            "risk_to_reward": 0.0,
            "confidence": 0.0,
            "supporting_evidence": [],
            "conflicting_evidence": [],
            "multi_timeframe_alignment": "neutral",
            "strategy": None,
            "expiry": None,
            "invalidation_conditions": [],
        }

        # 1. Get market data from MT5
        price_data = mt5_conn.get_price(symbol)
        if price_data is None:
            return decision  # Cannot trade without price data

        bid = price_data["bid"]
        ask = price_data["ask"]
        spread = ask - bid

        # 2. Get instrument catalog and specs
        catalog = get_instrument_catalog()
        if symbol not in catalog:
            return decision  # Unknown instrument

        instrument_info = catalog[symbol]
        category = instrument_info["category"]
        spec = get_symbol_spec(symbol)
        tick_size = get_tick_size(symbol)

        # 3. Candle pattern analysis
        candle_signals = self._analyze_candle_patterns(candle_data=None, symbol=symbol)

        # 4. Technical indicator analysis
        technical_signals = self._analyze_technical(
            symbol, category, spec, tick_size
        )

        # 5. Multi-timeframe analysis
        tf_results = multi_timeframe_analysis(
            symbol,
            timeframes=["M5", "H1", "D1"],
            get_data_func=lambda s, tf: None,  # No real data fetch in this phase
        )

        # 6. Strategy engine signals (if provided)
        strategy_signals = []
        if strategy_engine:
            try:
                strat = strategy_engine(
                    name=kwargs.get("strategy_name", "trend_continuation"),
                    risk_per_trade=kwargs.get("risk_per_trade", 0.02),
                    max_daily_loss=kwargs.get("max_daily_loss", 0.05),
                )
                # Generate signal with available data
                strat_signal = strat.generate_signal(
                    symbol, None, {}
                )
                if strat_signal:
                    strategy_signals.append(strat_signal)
            except Exception:
                # Strategy execution error - continue without it
                pass

        # 7. Integrate all signals and produce decision
        decision = self._integrate_decisions(
            decision,
            price_data,
            instrument_info,
            tf_results,
            technical_signals,
            candle_signals,
            strategy_signals,
            spread,
            tick_size,
        )

        # 8. Risk engine check
        if self.risk_engine:
            risk_check = self.risk_engine.check_trade_eligibility(
                symbol,
                decision["decision"],
                {"entry_zone": decision.get("entry_zone"), "stop_loss": decision.get("stop_loss")},
            )
            if not risk_check.get("approved", True):
                decision["decision"] = DECISION_WAIT
                decision["conflicting_evidence"].append(
                    f"Risk engine blocked: {risk_check.get('reason', 'unknown')}"
                )

        # 9. Record decision in history
        self.decision_history.append(
            {
                "symbol": symbol,
                "decision": decision["decision"],
                "timestamp": datetime.utcnow(),
                "confidence": decision["confidence"],
                "strategy": decision.get("strategy"),
            }
        )

        return decision

    def _analyze_technical(self, symbol, category, spec, tick_size):
        """Analyze technical indicators for a candle."""
        indicators = {}

        if category in ("synthetic", "forex", "commodity", "crypto"):
            # Calculate RSI
            # In production, would use real historical data
            indicators["rsi"] = 50.0  # default neutral

            # Calculate EMA
            indicators["ema20"] = TechnicalIndicators.ema  # placeholder
            indicators["ema50"] = TechnicalIndicators.ema  # placeholder

            # Calculate MACD
            indicators["macd"] = TechnicalIndicators.macd  # placeholder

        # Add Bollinger Bands
        # indicators["bb_upper"], indicators["bb_lower"] = TechnicalIndicators.bollinger_bands(...)

        return indicators

    def _analyze_candle_patterns(self, candle_data, symbol):
        """Analyze candlestick patterns."""
        signals = []
        # In production, would use real candle data
        # For now, return empty list or basic analysis
        return signals

    def _integrate_decisions(
        self,
        decision,
        price_data,
        instrument_info,
        tf_results,
        technical_signals,
        candle_signals,
        strategy_signals,
        spread,
        tick_size,
    ):
        """Integrate all analysis signals into final trade decision."""

        bid = price_data["bid"]
        ask = price_data["ask"]
        current_close = bid  # Make decision based on bid for BUY, ask for SELL

        # Initialize counters
        bullish_signals = 0
        bearish_signals = 0
        wait_signals = 0

        # Multi-timeframe alignment
        uptrend_tfs = sum(
            1
            for r in tf_results.get("timeframe_results", [])
            if r.get("trend") == "uptrend"
        )
        downtrend_tfs = sum(
            1
            for r in tf_results.get("timeframe_results", [])
            if r.get("trend") == "downtrend"
        )
        sideways_tfs = sum(
            1
            for r in tf_results.get("timeframe_results", [])
            if r.get("trend") == "sideways"
        )

        # Rule 1: Multi-timeframe alignment
        if uptrend_tfs > downtrend_tfs and uptrend_tfs > sideways_tfs:
            decision["multi_timeframe_alignment"] = "bullish"
            bullish_signals += 1
        elif downtrend_tfs > uptrend_tfs and downtrend_tfs > sideways_tfs:
            decision["multi_timeframe_alignment"] = "bearish"
            bearish_signals += 1
        else:
            decision["multi_timeframe_alignment"] = "neutral"
            wait_signals += 1

        # Rule 2: Technical indicators - RSI
        rsi = technical_signals.get("rsi", 50)
        if isinstance(rsi, pd.Series):
            rsi = rsi.iloc[-1] if len(rsi) > 0 else 50

        # Bullish technical: RSI oversold (reversal) or in bullish zone (momentum)
        if rsi < 30:
            # Oversold - potential reversal BUY
            bullish_signals += 1
            decision["supporting_evidence"].append("RSI oversold (< 30)")
        elif rsi > 70:
            # Overbought - potential reversal SELL
            bearish_signals += 1
            decision["supporting_evidence"].append("RSI overbought (> 70)")
        elif 30 <= rsi <= 50:
            # Bullish momentum
            bullish_signals += 0.5
            decision["supporting_evidence"].append("RSI bullish zone (30-50)")
        elif 50 <= rsi <= 70:
            # Bearish momentum
            bearish_signals += 0.5
            decision["supporting_evidence"].append("RSI bearish zone (50-70)")

        # Rule 3: Candle patterns
        if any("Bullish engulfing" in s for s in candle_signals):
            bullish_signals += 1
            decision["supporting_evidence"].append("Bullish engulfing pattern")
        if any("Bearish engulfing" in s for s in candle_signals):
            bearish_signals += 1
            decision["supporting_evidence"].append("Bearish engulfing pattern")

        # Rule 4: Strategy signals
        for ss in strategy_signals:
            if ss["direction"] == DECISION_BUY:
                bullish_signals += ss.get("confidence", 50) / 20.0  # Scale
            elif ss["direction"] == DECISION_SELL:
                bearish_signals += ss.get("confidence", 50) / 20.0

        # Rule 5: Conflicting evidence
        all_conflicts = []
        if tf_results.get("conflicts"):
            all_conflicts.extend(tf_results["conflicts"])
        # Add any signal conflicts
        if bullish_signals > 0 and bearish_signals > 0:
            all_conflicts.append("Mixed bullish/bearish signals detected")
            wait_signals += 1

        decision["conflicting_evidence"] = all_conflicts

        # Rule 6: Calculate final decision
        total_signals = bullish_signals + bearish_signals + wait_signals

        if total_signals == 0:
            # No clear signals - WAIT
            decision["decision"] = DECISION_WAIT
            decision["confidence"] = 0.0
            decision["invalidation_conditions"].append(
                "No clear signals from any analysis module"
            )
            return decision

        # Calculate confidence proportion
        bull_pct = bullish_signals / total_signals if total_signals > 0 else 0
        bear_pct = bearish_signals / total_signals if total_signals > 0 else 0

        # Determine decision
        if bull_pct > bear_pct and bull_pct > 0.6:
            # Strong bullish case
            decision["decision"] = DECISION_BUY
            decision["confidence"] = round(bull_pct * 100, 1)

            # Set entry zone at current bid (with spread consideration)
            decision["entry_zone"] = [round(bid - spread * 0.5, 5), round(bid + spread * 0.5, 5)]

            # Set stop loss below recent low (placeholder - would use real data)
            decision["stop_loss"] = round(bid - (tick_size * 10), 5)

            # Set Take Profits at 1:2:3 risk:reward ratio
            risk = bid - decision["stop_loss"]
            if risk > 0:
                decision["tp1"] = round(bid + risk * 1.0, 5)
                decision["tp2"] = round(bid + risk * 2.0, 5)
                decision["tp3"] = round(bid + risk * 3.0, 5)
            else:
                decision["tp1"] = round(bid + tick_size * 5, 5)
                decision["tp2"] = round(bid + tick_size * 10, 5)
                decision["tp3"] = round(bid + tick_size * 15, 5)
            decision["risk_to_reward"] = 2.0  # 1:2:3 ratio

            decision["strategy"] = "multi-timeframe_trend"
            decision["expiry"] = datetime.utcnow() + timedelta(hours=4)

            decision["supporting_evidence"].append(
                f"MTIS multi-timeframe analysis: {uptrend_tfs} uptrend TFs vs {downtrend_tfs} downtrend"
            )

        elif bear_pct > bull_pct and bear_pct > 0.6:
            # Strong bearish case
            decision["decision"] = DECISION_SELL
            decision["confidence"] = round(bear_pct * 100, 1)

            decision["entry_zone"] = [round(bid - spread * 0.5, 5), round(bid + spread * 0.5, 5)]

            decision["stop_loss"] = round(bid + (tick_size * 10), 5)

            risk = decision["stop_loss"] - bid
            if risk > 0:
                decision["tp1"] = round(bid - risk * 1.0, 5)
                decision["tp2"] = round(bid - risk * 2.0, 5)
                decision["tp3"] = round(bid - risk * 3.0, 5)
            else:
                decision["tp1"] = round(bid - tick_size * 5, 5)
                decision["tp2"] = round(bid - tick_size * 10, 5)
                decision["tp3"] = round(bid - tick_size * 15, 5)
            decision["risk_to_reward"] = 2.0

            decision["strategy"] = "multi-timeframe_trend"
            decision["expiry"] = datetime.utcnow() + timedelta(hours=4)

            decision["supporting_evidence"].append(
                f"MTIS multi-timeframe analysis: {downtrend_tfs} downtrend TFs vs {uptrend_tfs} uptrend"
            )

        elif bull_pct > 0.4:
          # Weak bullish - might be a pullback entry
            decision["decision"] = DECISION_BUY
            decision["confidence"] = round(bull_pct * 100, 1)
            decision["entry_zone"] = [round(bid - spread * 0.5, 5), round(bid + spread * 0.5, 5)]
            decision["stop_loss"] = round(bid - (tick_size * 10), 5)
            decision["tp1"] = round(bid + (bid - decision["stop_loss"]) * 1.5, 5)
            decision["tp2"] = round(bid + (bid - decision["stop_loss"]) * 2.5, 5)
            decision["tp3"] = round(bid + (bid - decision["stop_loss"]) * 4.0, 5)
            decision["risk_to_reward"] = 2.0
            decision["strategy"] = "pullback_entries"
            decision["expiry"] = datetime.utcnow() + timedelta(hours=8)

            decision["supporting_evidence"].append(
                "Weak bullish - pullback entry strategy"
            )

        elif bear_pct > 0.4:
            # Weak bearish
            decision["decision"] = DECISION_SELL
            decision["confidence"] = round(bear_pct * 100, 1)
            decision["entry_zone"] = [round(bid - spread * 0.5, 5), round(bid + spread * 0.5, 5)]
            decision["stop_loss"] = round(bid + (tick_size * 10), 5)
            risk = decision["stop_loss"] - bid
            if risk > 0:
                decision["tp1"] = round(bid - risk * 1.5, 5)
                decision["tp2"] = round(bid - risk * 2.5, 5)
                decision["tp3"] = round(bid - risk * 4.0, 5)
            else:
                decision["tp1"] = round(bid - tick_size * 5, 5)
                decision["tp2"] = round(bid - tick_size * 10, 5)
                decision["tp3"] = round(bid - tick_size * 15, 5)
                decision["risk_to_reward"] = 2.0
            decision["strategy"] = "pullback_entries"
            decision["expiry"] = datetime.utcnow() + timedelta(hours=8)

            decision["supporting_evidence"].append(
                "Weak bearish - pullback entry strategy"
            )

        else:
            # Insufficient evidence
            decision["decision"] = DECISION_WAIT
            decision["confidence"] = round(min(bull_pct, bear_pct) * 100, 1) if (bull_pct > 0 or bear_pct > 0) else 0.0
            decision["invalidation_conditions"].append(
                "Insufficient evidence across all analysis modules"
            )

        # Ensure confidence is at least 0 if decision is WAIT
        if decision["decision"] == DECISION_WAIT:
            decision["confidence"] = 0.0

        return decision


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------

__all__ = [
    "TradeIntelligence",
    "DECISION_BUY",
    "DECISION_SELL",
    "DECISION_WAIT",
]