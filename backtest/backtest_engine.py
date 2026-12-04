"""
MTIS Backtest Engine

Per MTIS ch. 9: Strategy Intelligence Engine.
Backtests strategies on historical data with walk-forward validation.
"""

import sys
import os
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any

# Add strategies parent directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'strategies'))
from base_strategy import BaseStrategy


class BacktestResult:
    """Container for backtest results."""

    def __init__(self, strategy_name: str):
        self.strategy_name = strategy_name
        self.total_trades = 0
        self.winning_trades = 0
        self.losing_trades = 0
        self.win_rate = 0.0
        self.profit_factor = 0.0
        self.total_pnl = 0.0
        self.max_drawdown = 0.0
        self.risk_reward_avg = 0.0
        self.average_win = 0.0
        self.average_loss = 0.0
        self.expected_value = 0.0
        self.trades = []  # List of trade dicts
        self.equity_curve = [10000.0]  # Starting capital

    def add_trade(self, trade: Dict):
        """Add a completed trade to the results."""
        self.total_trades += 1

        pnl = trade.get("pnl", 0)
        self.total_pnl += pnl

        if pnl > 0:
            self.winning_trades += 1
        elif pnl < 0:
            self.losing_trades += 1

        self.trades.append(trade)

        # Update equity curve
        prev_equity = self.equity_curve[-1]
        self.equity_curve.append(prev_equity + pnl)

    def calculate_stats(self) -> Dict:
        """Calculate comprehensive statistics."""
        if self.total_trades == 0:
            return {
                "total_trades": 0,
                "win_rate": 0.0,
                "profit_factor": 0.0,
                "max_drawdown": 0.0,
                "total_pnl": 0.0
            }

        # Win rate
        win_rate = self.winning_trades / self.total_trades

        # Profit factor
        gross_profit = sum(t.get("pnl", 0) for t in self.trades if t.get("pnl", 0) > 0)
        gross_loss = abs(sum(t.get("pnl", 0) for t in self.trades if t.get("pnl", 0) < 0))
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else float('inf')

        # Max drawdown
        peak = self.equity_curve[0]
        max_dd = 0.0
        for equity in self.equity_curve:
            if equity > peak:
                peak = equity
            dd = (peak - equity) / peak * 100
            max_dd = max(max_dd, dd)

        # Average win/loss
        wins = [t.get("pnl", 0) for t in self.trades if t.get("pnl", 0) > 0]
        losses = [t.get("pnl", 0) for t in self.trades if t.get("pnl", 0) < 0]

        avg_win = sum(wins) / len(wins) if wins else 0
        avg_loss = sum(losses) / len(losses) if losses else 0

        # Expected value
        expected_value = self.total_pnl / self.total_trades if self.total_trades > 0 else 0

        # Risk-reward average (from trade records)
        rr_ratios = [t.get("risk_reward_ratio", 0) for t in self.trades if t.get("risk_reward_ratio")]
        avg_rr = sum(rr_ratios) / len(rr_ratios) if rr_ratios else 0

        # Sharpe ratio
        sharpe = self._calculate_sharpe()

        # Recovery factor
        recovery = self._calculate_recovery_factor()

        return {
            "total_trades": self.total_trades,
            "win_rate": win_rate,
            "profit_factor": profit_factor,
            "max_drawdown": max_dd,
            "total_pnl": self.total_pnl,
            "average_win": avg_win,
            "average_loss": avg_loss,
            "expected_value": expected_value,
            "average_risk_reward": avg_rr,
            "sharpe_ratio": sharpe,
            "recovery_factor": recovery
        }

    def _calculate_sharpe(self, risk_free: float = 0.0) -> float:
        """Calculate Sharpe ratio (annualized assumption)."""
        if len(self.equity_curve) < 2:
            return 0.0

        # Calculate returns
        returns = [(self.equity_curve[i+1] - self.equity_curve[i])
                   for i in range(len(self.equity_curve) - 1)]

        if not returns or len(returns) < 2:
            return 0.0

        avg_return = sum(returns) / len(returns)
        std_return = (sum((r - avg_return) ** 2 for r in returns) / len(returns)) ** 0.5

        if std_return == 0:
            return 0.0

        # Annualized (assuming 252 trading days)
        sharpe = (avg_return / std_return) * (252 ** 0.5)
        return sharpe

    def _calculate_recovery_factor(self) -> float:
        """Calculate recovery factor (total return / max drawdown)."""
        if self.max_drawdown == 0:
            return 0.0
        total_return = (self.equity_curve[-1] - self.equity_curve[0]) / self.equity_curve[0] * 100
        return total_return / self.max_drawdown if self.max_drawdown > 0 else 0


class BacktestEngine:
    """Runs backtests for MTIS strategies."""

    def __init__(self, initial_capital: float = 10000.0):
        self.initial_capital = initial_capital

    def run_backtest(self, strategy: BaseStrategy,
                     data: pd.DataFrame,
                     symbol: str,
                     timeframe: str = "M5") -> BacktestResult:
        """Run a backtest for a strategy on given data."""
        result = BacktestResult(strategy.name)
        # Walk through data generating signals
        for i in range(len(data)):
            # Generate signal at each candle
            signal = strategy.generate_signal(
                data.iloc[:i+1], symbol, timeframe)

            if signal is not None:
                # Simulate trade execution
                if i < len(data) - 1:
                    exit_data = data.iloc[i+1]
                    exit_price = float(exit_data['close'])

                    # Calculate P&L based on direction
                    direction = signal.get("direction", "BUY")
                    entry_price = signal.get("entry_price", 0)

                    if direction == "BUY":
                        pnl = (exit_price - entry_price) * 1  # 1 unit size
                    else:  # SELL
                        pnl = (entry_price - exit_price) * 1  # 1 unit size

                    # Record the trade in strategy
                    strategy.record_trade(signal, pnl, "SIMULATED_EXIT")

                    # Add to result
                    trade_record = {
                        "entry_price": entry_price,
                        "exit_price": exit_price,
                        "direction": direction,
                        "pnl": pnl,
                        "signal": signal,
                        "exit_reason": "SIMULATED_EXIT"
                    }
                    result.add_trade(trade_record)

        # Calculate final stats
        result.calculate_stats()
        return result