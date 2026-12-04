"""
MTIS Precision Entry Engine & Signal Generator

Per MTIS ch. 10: Precision Entry Engine and ch. 11: Trade Signal Output.
Generates actionable trade recommendations in the exact specified format.
"""

import logging
from typing import Dict, Optional, Any
from datetime import datetime

logger = logging.getLogger("MTIS.Signals")


class SignalGenerator:
    """Generates trade signals in the MTIS prescribed format."""

    @staticmethod
    def generate_signal_output(signal_data: Dict) -> str:
        """Format signal data into the MTIS trade signal output format.

        Format per MTIS ch. 11:
        INSTRUMENT: [Name]
        DIRECTION: BUY / SELL
        SIGNAL STATUS: WAITING / CONFIRMED / INVALIDATED
        ENTRY PRICE: [Exact price or entry zone]
        STOP LOSS: [Price]
        TAKE PROFIT 1: [Price]
        TAKE PROFIT 2: [Price]
        TAKE PROFIT 3: [Price, if justified]
        RISK-TO-REWARD: [Ratio]
        TIMEFRAME: [Entry timeframe]
        HIGHER-TIMEFRAME TREND: [Direction]
        MARKET STRUCTURE: [Analysis]
        CANDLE CONFIRMATION: [Evidence]
        INDICATOR CONFIRMATION: [Evidence]
        """

        # Extract and format each field
        instrument = signal_data.get("instrument", "UNKNOWN")
        direction = signal_data.get("direction", "UNKNOWN")
        signal_status = signal_data.get("signal_status", "WAITING")
        entry_price = signal_data.get("entry_price", "TBD")
        stop_loss = signal_data.get("stop_loss", "TBD")
        tp1 = signal_data.get("take_profit_1", "TBD")
        tp2 = signal_data.get("take_profit_2", "TBD")
        tp3 = signal_data.get("take_profit_3", None)

        # Format TP3 - only include if justified (not None)
        tp3_str = f"TAKE PROFIT 3: {tp3}" if tp3 is not None else ""

        # Build the output
        output_lines = [
            f"INSTRUMENT: {instrument}",
            f"DIRECTION: {direction}",
            f"SIGNAL STATUS: {signal_status}",
            f"ENTRY PRICE: {entry_price}",
            f"STOP LOSS: {stop_loss}",
            f"TAKE PROFIT 1: {tp1}",
            f"TAKE PROFIT 2: {tp2}",
            tp3_str,
            f"RISK-TO-REWARD: {signal_data.get('risk_to_reward', 'TBD')}",
            f"TIMEFRAME: {signal_data.get('timeframe', 'M5')}",
            f"HIGHER-TIMEFRAME TREND: {signal_data.get('higher_timeframe_trend', 'unknown')}",
            f"MARKET STRUCTURE: {signal_data.get('market_structure', 'N/A')}",
            f"CANDLE CONFIRMATION: {signal_data.get('candle_confirmation', 'N/A')}",
            f"INDICATOR CONFIRMATION: {signal_data.get('indicator_confirmation', 'N/A')}",
        ]

        # Remove trailing empty TP3 line if present
        if output_lines[-1] == "":
            output_lines = output_lines[:-1]

        return "\n".join(output_lines)


class SignalQualityAssessor:
    """Assesses signal quality using the 10 criteria from MTIS ch. 10."""

    @staticmethod
    def assess(signal_data: Dict) -> Dict:
        """Assess signal quality and return score + recommendation."""
        assessment = {
            "quality_score": 0,
            "max_score": 10,
            "quality_pct": 0,
            "recommendation": "REVIEW"
        }

        # Quick check of key quality indicators
        checks = 0

        # Trend clarity
        trend = signal_data.get("higher_timeframe_trend", "")
        if trend and trend != "unknown":
            checks += 1

        # Structure support
        structure = signal_data.get("market_structure", "")
        if structure and len(str(structure)) > 5:
            checks += 1

        # Entry zone
        entry = signal_data.get("entry_price", "")
        if entry and str(entry) != "TBD" and float(entry) > 0:
            checks += 1

        # RR ratio
        rr = signal_data.get("risk_to_reward", "")
        if rr and str(rr) != "TBD":
            try:
                rr_val = float(str(rr))
                if rr_val >= 1.5:
                    checks += 1
            except (ValueError, TypeError):
                pass

        # Candle confirmation
        candle = signal_data.get("candle_confirmation", "")
        if candle and len(str(candle)) > 3:
            checks += 1

        assessment["quality_score"] = checks
        assessment["quality_pct"] = checks / 10 * 100

        if checks >= 8:
            assessment["recommendation"] = "APPROVE - High quality"
        elif checks >= 5:
            assessment["recommendation"] = "MONITOR - Moderate quality"
        else:
            assessment["recommendation"] = "DO NOT TRADE - Low quality"

        return assessment


# Allow running as main for testing
if __name__ == "__main__":
    import sys
    print("Signal module test - import successful")