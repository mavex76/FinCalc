"""Performance metrics computed from an equity curve and a trade list."""

from __future__ import annotations

import numpy as np
import pandas as pd


def compute_metrics(equity: pd.Series, trades: pd.DataFrame, bars_per_year: float) -> dict:
    """equity: indexed by timestamp; trades: one row per closed trade with 'pnl'."""
    eq = equity.astype(float)
    total_return = eq.iloc[-1] / eq.iloc[0] - 1

    n_bars = len(eq)
    years = n_bars / bars_per_year if bars_per_year else np.nan
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (1 / years) - 1 if years and years > 0 else np.nan

    returns = eq.pct_change().dropna()
    sharpe = np.nan
    if len(returns) > 1 and returns.std() > 0:
        sharpe = returns.mean() / returns.std() * np.sqrt(bars_per_year)

    running_max = eq.cummax()
    drawdown = eq / running_max - 1
    max_drawdown = drawdown.min()

    n_trades = len(trades)
    wins = trades[trades["pnl"] > 0] if n_trades else trades
    losses = trades[trades["pnl"] <= 0] if n_trades else trades
    win_rate = len(wins) / n_trades if n_trades else np.nan
    gross_profit = wins["pnl"].sum() if n_trades else 0.0
    gross_loss = -losses["pnl"].sum() if n_trades else 0.0
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else np.inf if gross_profit > 0 else np.nan

    return {
        "total_return_pct": round(total_return * 100, 2),
        "cagr_pct": round(cagr * 100, 2) if not np.isnan(cagr) else None,
        "sharpe": round(sharpe, 2) if not np.isnan(sharpe) else None,
        "max_drawdown_pct": round(max_drawdown * 100, 2),
        "n_trades": int(n_trades),
        "win_rate_pct": round(win_rate * 100, 1) if n_trades else None,
        "profit_factor": round(profit_factor, 2) if np.isfinite(profit_factor) else None,
        "final_equity": round(float(eq.iloc[-1]), 2),
    }


def bars_per_year(interval: str) -> float:
    """Approximate bar count per year for a bybit-style interval string."""
    minutes = {"D": 1440, "W": 10080}.get(interval)
    if minutes is None:
        minutes = int(interval)
    return 365 * 24 * 60 / minutes
