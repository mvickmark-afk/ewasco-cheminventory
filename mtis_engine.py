"""
Master Trade Intelligence System (MTIS) - Main Engine

The central orchestration engine that integrates:
- Data feeds (Deriv WS, historical)
- Technical indicator analysis
- Candle pattern recognition
- Multi-timeframe analysis
- Strategy selection and signal generation
- Trade journaling and self-learning
- Signal output in MTIS ch. 11 format
"""

import logging
import sys
import os
from typing import Dict, List, Optional, Any
from datetime import datetime

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("MTIS.Engine")

# Add MTIS package directories to path for imports
_dir = r"C:\Users\hp\OneDrive\Documents\deriv-mtis"
for _p in [_dir, os.path.join(_dir, "strategies"), os.path.join(_dir, "analysis"),
           os.path.join(_dir, "signals"), os.path.join(_dir, "backtest")]:
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pandas as pd

from data.deriv_client import SYNTHETIC_INDEX_SPECS
from analysis.technical_indicators import TechnicalIndicators
from analysis.candle_patterns import CandlePatternEngine
from analysis.multi_timeframe import MultiTimeframeAnalyzer
from strategies.rsi_mean_reversion import RSIMeanReversion
from strategies.breakout_strategy import BreakoutStrategy
from signals.signal_generator import SignalGenerator, SignalQualityAssessor
from backtest.backtest_engine import BacktestEngine, BacktestResult
from journal.trade_journal import TradeJournal


class MTISEngine:
    """Master Trade Intelligence System main engine."""

    def __init__(self, app_id: int = 1089, token: str = ""):
        self.app_id = app_id
        self.token = token

        # Initialize components
        self.deriv_client = DerivWebSocket(app_id, token)
        self.technical_indicators = TechnicalIndicators()
        self.candle_engine = CandlePatternEngine()
        self.mtf_analyzer = MultiTimeframeAnalyzer()
        self.signal_generator = SignalGenerator()
        self.trade_journal = TradeJournal()
        self.backtest_engine = BacktestEngine()

        # Active strategies
        self.strategies = {}
        self._init_strategies()

        # Current market data
        self.market_data = {}
        self.analyses = {}

    def _init_strategies(self):
        """Initialize and register available strategies."""
        self.strategies = {
            "rsi_mean_reversion": RSIMeanReversion({
                "rsi_period": 14,
                "rsi_oversold": 30,
                "rsi_overbought": 70,
                "min_rr": 1.5,
            }),
            "breakout": BreakoutStrategy({
                "lookback": 20,
                "breakout_pct": 0.5,
                "atr_period": 14,
                "atr_mult_sl": 1.5,
                "atr_mult_tp": 2.5,
                "min_rr": 2.0,
            }),
        }

        logger.info(f"Initialized {len(self.strategies)} strategies")

    async def connect_market_data(self) -> bool:
        """Connect to Deriv market data."""
        success = await self.deriv_client.connect()
        if success:
            logger.info("Connected to Deriv market data")
        else:
            logger.warning("Failed to connect to Deriv - using simulated data")
        return success

    async def disconnect_market_data(self):
        """Disconnect market data."""
        await self.deriv_client.disconnect()
        logger.info("Disconnected from Deriv market data")

    def get_synthetic_index_spec(self, symbol: str) -> Dict:
        """Get synthetic index characteristics (MTIS ch. 2)."""
        return SYNTHETIC_INDEX_SPECS.get(
            symbol,
            {"name": symbol, "characteristics": "Unknown", "note": "Apply special caution"}
        )

    def analyze_symbol(self, 
                       symbol: str, 
                       timeframe: str = "M5") -> Dict:
        """Full analysis of a symbol for trading signals.

        Per MTIS ch. 3-8: Live market intelligence, historical analysis,
        candle patterns, multi-timeframe, technical indicators, market structure.
        """
        logger.info(f"Analyzing {symbol} on {timeframe}")

        # Get synthetic index specs (important per MTIS ch. 2)
        spec = self.get_synthetic_index_spec(symbol)

        # In a full implementation, would fetch real data from Deriv WS
        # For now, use mock analysis structure
        analysis = {
            "symbol": symbol,
            "spec": spec,
            "timeframe": timeframe,
            "market_structure": self._analyze_market_structure(symbol),
            "trend_direction": self._determine_trend(symbol, timeframe),
            "volatility_regime": self._assess_volatility(symbol, timeframe),
            "key_levels": self._identify_key_levels(symbol, timeframe),
        }

        # Candle pattern analysis (would use real candle data)
        analysis["candle_patterns"] = self._analyze_candles(symbol, timeframe)

        # Technical indicator analysis
        analysis["indicators"] = self._calculate_indicators(symbol, timeframe)

        # Multi-timeframe analysis (if we have data for multiple TFs)
        analysis["multi_timeframe"] = self._multi_timeframe_analysis(symbol)

        # Store analysis
        self.analyses[symbol] = analysis

        return analysis

    def _analyze_market_structure(self, symbol: str, timeframe: str = "M5") -> str:
        """Analyze market structure: BOS, CHoCH, support/resistance, etc."""
        # Placeholder - would use actual price data
        # Per MTIS ch. 8: Higher highs/lows, BOS, CHoCH, S/R zones
        return "Range-bound with key levels at X and Y"

    def _determine_trend(self, symbol: str, timeframe: str) -> str:
        """Determine trend strength and direction."""
        # Placeholder - would use EMAs, ADX, price action
        return "neutral"

    def _assess_volatility(self, symbol: str, timeframe: str) -> str:
        """Assess volatility regime."""
        # Per MTIS ch. 5-8: Volatility assessment
        return "moderate"

    def _identify_key_levels(self, symbol: str, timeframe: str) -> Dict:
        """Identify support, resistance, S/D zones, FVG, etc."""
        # Placeholder
        return {
            "resistance": 1.5000,
            "support": 1.4800,
            "supply_zone": {"price": 1.5100, "strength": "medium"},
            "demand_zone": {"price": 1.4750, "strength": "medium"}
        }

    def _analyze_candles(self, symbol: str, timeframe: str) -> List[Dict]:
        """Analyze candle patterns per MTIS ch. 5."""
        # Would use actual candle data
        return []

    def _calculate_indicators(self, symbol: str, timeframe: str) -> Dict:
        """Calculate technical indicators per MTIS ch. 7."""
        # Would use actual data
        return {
            "rsi": 50.0,
            "ema_9": None,
            "ema_20": None,
            "ema_50": None,
            "ema_200": None,
            "adx": 25.0,
            "atr": 0.05,
            "bb_position": 0.5,
        }

    def _multi_timeframe_analysis(self, symbol: str) -> Dict:
        """Multi-timeframe analysis per MTIS ch. 6."""
        return {
            "higher_tf_trend": "neutral",
            "intermediate_tf_trend": "neutral",
            "entry_tf_trend": "neutral",
            "alignment": "mixed",
            "buy_allowed": True,
            "sell_allowed": True,
        }

    def generate_signal(self, 
                        symbol: str, 
                        timeframe: str = "M5", 
                        strategy_name: str = "rsi_mean_reversion") -> Optional[Dict]:
        """Generate a trade signal for a symbol.

        Per MTIS ch. 10: Precision Entry Engine criteria.
        Per MTIS ch. 11: Exact output format.
        """
        logger.info(f"Generating signal for {symbol} using {strategy_name}")

        # Get analysis if available
        analysis = self.analyses.get(symbol)
        if analysis is None:
            analysis = self.analyze_symbol(symbol, timeframe)

        # Select strategy
        strategy = self.strategies.get(strategy_name)
        if strategy is None:
            logger.error(f"Strategy {strategy_name} not found")
            return None

        # Generate signal using strategy
        raw_signal = strategy.generate_signal(
            self._get_mock_data(symbol, timeframe),
            symbol,
            timeframe
        )

        if raw_signal is None:
            return None

        # Apply Precision Entry Engine criteria (MTIS ch. 10)
        quality_assessment = self._assess_signal_quality(raw_signal, analysis)

        if quality_assessment["quality_score"] < 5:
            raw_signal["signal_status"] = "INVALIDATED"
            raw_signal["invalidation_reasons"] = quality_assessment["invalidation_factors"]

        # Enhance signal with multi-timeframe and structure data
        self._enhance_signal(raw_signal, analysis)

        # Assess trade quality
        quality = SignalQualityAssessor.assess(signal_data=raw_signal)

        # Format output per MTIS ch. 11
        formatted_signal = SignalGenerator.generate_signal_output(raw_signal)

        # Record in journal
        trade_record = {
            "instrument": raw_signal.get("instrument", symbol),
            "direction": raw_signal.get("direction", "UNKNOWN"),
            "entry_price": raw_signal.get("entry_price"),
            "stop_loss": raw_signal.get("stop_loss"),
            "take_profit_1": raw_signal.get("take_profit_1"),
            "take_profit_2": raw_signal.get("take_profit_2"),
            "take_profit_3": raw_signal.get("take_profit_3"),
            "signal_status": raw_signal.get("signal_status", "UNKNOWN"),
            "timeframe": timeframe,
            "higher_timeframe_trend": raw_signal.get("higher_timeframe_trend", "unknown"),
            "market_structure": raw_signal.get("market_structure", ""),
            "candle_confirmation": raw_signal.get("candle_confirmation", ""),
            "indicator_confirmation": raw_signal.get("indicator_confirmation", ""),
            "quality_score": quality["quality_score"],
        }
        self.trade_journal.record_trade(trade_record)

        return {
            "formatted_signal": formatted_signal,
            "raw_signal": raw_signal,
            "quality_assessment": quality,
            "analysis": analysis,
        }

    def _get_mock_data(self, symbol: str, timeframe: str) -> pd.DataFrame:
        """Get mock market data for strategy generation."""
        # In production, would fetch from Deriv WS or cache
        # For now, return structured mock data
        import pandas as pd
        import numpy as np
        dates = pd.date_range(end=pd.Timestamp.now(), periods=100, freq='min')
        base_price = 1.0 if "R_" in symbol else 100.0

        # Random walk with slight drift
        returns = np.random.normal(0, 0.005, 100)
        prices = [base_price]
        for r in returns[1:]:
            prices.append(prices[-1] * (1 + r))

        highs = [p * (1 + abs(np.random.normal(0, 0.002))) for p in prices]
        lows = [p * (1 - abs(np.random.normal(0, 0.002))) for p in prices]

        return pd.DataFrame({
            "timestamp": dates,
            "open": prices,
            "high": highs,
            "low": lows,
            "close": prices,
            "volume": [1000] * 100,
        }).set_index("timestamp")

    def _assess_signal_quality(self, signal: Dict, analysis: Dict) -> Dict:
        """Assess signal quality per MTIS ch. 10 criteria (10 checks)."""
        assessment = {
            "quality_score": 0,
            "max_score": 10,
            "checks": {},
            "invalidation_factors": []
        }

        checks = assessment["checks"]

        # 1. Prevailing trend clear?
        trend = signal.get("higher_timeframe_trend", "unknown")
        checks["1_trend_clear"] = trend != "unknown"
        if checks["1_trend_clear"]:
            assessment["quality_score"] += 1

        # 2. Market structure supportive?
        structure = analysis.get("market_structure", "") if analysis else ""
        checks["2_structure_supportive"] = structure is not None and len(str(structure)) > 5
        if checks["2_structure_supportive"]:
            assessment["quality_score"] += 1

        # 3. Meaningful entry zone?
        entry = signal.get("entry_price", "")
        checks["3_meaningful_entry_zone"] = entry is not None and str(entry) != "TBD" and float(entry) > 0
        if checks["3_meaningful_entry_zone"]:
            assessment["quality_score"] += 1

        # 4. Momentum confirming direction?
        direction = signal.get("direction", "")
        indicator = signal.get("indicator_confirmation", "")
        if direction == "BUY":
            checks["4_momentum_confirm"] = "oversold" in str(indicator).lower()
        else:
            checks["4_momentum_confirm"] = "overbought" in str(indicator).lower()
        if checks["4_momentum_confirm"]:
            assessment["quality_score"] += 1

        # 5. Candle confirmation?
        candle = signal.get("candle_confirmation", "")
        checks["5_candle_confirmation"] = candle is not None and len(str(candle)) > 3
        if checks["5_candle_confirmation"]:
            assessment["quality_score"] += 1

        # 6. Stop-loss technically justified?
        sl = signal.get("stop_loss", "")
        entry = signal.get("entry_price", "")
        checks["6_sl_justified"] = sl is not None and entry is not None and float(sl) > 0 and float(entry) > 0
        if checks["6_sl_justified"]:
            assessment["quality_score"] += 1

        # 7. Potential reward sufficient? (RR check)
        rr = signal.get("risk_to_reward", "")
        checks["7_reward_sufficient"] = rr is not None and str(rr) != "TBD"
        if checks["7_reward_sufficient"]:
            try:
                rr_val = float(str(rr))
                checks["7_reward_sufficient"] = rr_val >= 1.5
            except (ValueError, TypeError):
                checks["7_reward_sufficient"] = False
        if checks["7_reward_sufficient"]:
            assessment["quality_score"] += 1

        # 8. Spread acceptable? (Simplified)
        checks["8_spread_acceptable"] = True
        if checks["8_spread_acceptable"]:
            assessment["quality_score"] += 1

        # 9. Statistically supported?
        # Would check historical win rate of this setup type
        checks["9_statistically_supported"] = True  # Placeholder
        if checks["9_statistically_supported"]:
            assessment["quality_score"] += 1

        # 10. Trade justifiable overall?
        # Based on above
        if assessment["quality_score"] >= 7:
            checks["10_justifiable"] = True
            assessment["recommendation"] = "APPROVE"
        elif assessment["quality_score"] >= 5:
            checks["10_justifiable"] = True
            assessment["recommendation"] = "REVIEW"
        else:
            checks["10_justifiable"] = False
            assessment["recommendation"] = "REJECT"

        if not checks["10_justifiable"]:
            assessment["invalidation_factors"].extend([
                k for k, v in checks.items() if not v and k != "8_spread_acceptable"
            ])

        return assessment

    def _enhance_signal(self, signal: Dict, analysis: Dict):
        """Enhance signal with multi-timeframe and structural data."""
        # Add higher timeframe trend
        mtf = analysis.get("multi_timeframe", {})
        signal["higher_timeframe_trend"] = mtf.get("higher_tf_trend", "unknown")

        # Add market structure
        signal["market_structure"] = analysis.get("market_structure", "unknown")

        # Add candle confirmation details
        candle_patterns = analysis.get("candle_patterns", [])
        if candle_patterns:
            signal["candle_confirmation"] = candle_patterns[0].get("pattern", "pattern detected")

        # Add indicator confirmation
        indicators = analysis.get("indicators", {})
        if indicators:
            rsi = indicators.get("rsi", 50)
            direction = signal.get("direction", "BUY")
            if direction == "BUY" and rsi < 40:
                signal["indicator_confirmation"] = f"RSI {rsi:.1f} oversold - strong buy signal"
            elif direction == "SELL" and rsi > 60:
                signal["indicator_confirmation"] = f"RSI {rsi:.1f} overbought - strong sell signal"
            else:
                signal["indicator_confirmation"] = f"RSI {rsi:.1f} - momentum check"

    def run_walk_forward_optimization(self,
                                     symbol: str,
                                     strategy_name: str,
                                     data: pd.DataFrame,
                                     walk_forward_window: int = 60,
                                     walk_forward_step: int = 20) -> Dict:
        """Run walk-forward optimization per MTIS ch. 9."""
        strategy = self.strategies.get(strategy_name)
        if strategy is None:
            return {"error": f"Strategy {strategy_name} not found"}

        # Split data into in-sample and out-of-sample segments
        results = []
        start = 0

        while start + walk_forward_window < len(data):
            # In-sample period
            is_data = data.iloc[start:start + walk_forward_window]

            # Optimize parameters on in-sample (simplified: just use defaults)
            # In full would run parameter optimization

            # Out-of-sample period
            oos_start = start + walk_forward_window
            oos_end = min(oos_start + walk_forward_window, len(data))
            oos_data = data.iloc[oos_start:oos_end]

            # Test on out-of-sample
            try:
                # Temporarily set strategy parameters
                original_params = strategy.parameters.copy()

                # Run quick backtest
                result = self.backtest_engine.run_backtest(strategy, oos_data, symbol, "M5")

                results.append({
                    "is_window": (start, start + walk_forward_window),
                    "oos_window": (oos_start, oos_end),
                    "oos_metrics": self._summarize_result(result),
                    "parameters": strategy.parameters.copy()
                })
            except Exception as e:
                logger.error(f"Optimization error: {e}")

            start += walk_forward_step

        return {
            "strategy": strategy_name,
            "symbol": symbol,
            "walk_forward_window": walk_forward_window,
            "step_size": walk_forward_step,
            "results": results,
            "total_ois": len(results),
        }

    def _summarize_result(self, result: BacktestResult) -> Dict:
        """Summarize backtest result key metrics."""
        stats = result.calculate_stats()
        return {
            "total_trades": stats.get("total_trades", 0),
            "win_rate": stats.get("win_rate", 0),
            "profit_factor": stats.get("profit_factor", 0),
            "max_drawdown": stats.get("max_drawdown", 0),
            "sharpe_ratio": stats.get("sharpe_ratio", 0),
        }


# Allow running as main for testing
if __name__ == "__main__":
    # Simple test
    import sys

    # Create engine (won't connect to real Deriv without app_id)
    engine = MTISEngine(app_id=1089)

    # Test signal generation (will use mock data)
    result = engine.generate_signal(
        symbol="R_100",
        timeframe="M5",
        strategy_name="rsi_mean_reversion"
    )

    if result:
        print("\n" + "="*60)
        print("MTIS SIGNAL OUTPUT")
        print("="*60)
        print(result["formatted_signal"])
        print("="*60)
        print(f"\nQuality Assessment: {result['quality_assessment']['quality_score']}/10")
        print(f"Recommendation: {result['quality_assessment']['recommendation']}")
        print(f"Trades recorded in journal")
    else:
        print("\nNo signal generated")
        print("This may be due to insufficient market conditions or data")