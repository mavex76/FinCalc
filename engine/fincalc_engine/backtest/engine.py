"""Event-loop backtester.

Execution model, chosen to avoid lookahead bias:
- the strategy decides on bar i (close), orders fill on bar i+1's open;
- fills pay slippage_bps against the trader plus fee_bps per side;
- stops are checked against each bar's low/high (close for close-only data);
- the RiskManager sizes every entry and can force liquidation (daily loss
  limit, kill switch) exactly as it would live.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from ..config import EngineConfig
from ..risk import RiskManager
from ..strategy import Strategy
from .metrics import bars_per_year, compute_metrics


@dataclass
class Position:
    side: int            # 1 long, -1 short
    qty: float
    entry_price: float
    entry_time: pd.Timestamp
    stop_price: float


@dataclass
class BacktestResult:
    equity: pd.Series
    trades: pd.DataFrame
    metrics: dict
    config: dict = field(default_factory=dict)


class Backtester:
    def __init__(self, config: EngineConfig, strategy: Strategy):
        self.cfg = config
        self.strategy = strategy

    def _fill_price(self, price: float, side: int) -> float:
        """Price after slippage: buys fill higher, sells fill lower."""
        return price * (1 + side * self.cfg.slippage_bps / 10_000)

    def run(self, df: pd.DataFrame) -> BacktestResult:
        cfg = self.cfg
        fee = cfg.fee_bps / 10_000
        signals = self.strategy.generate_signals(df).to_numpy()
        ts = df["timestamp"].to_numpy()
        opens = df["open"].to_numpy(dtype=float)
        highs = df["high"].to_numpy(dtype=float)
        lows = df["low"].to_numpy(dtype=float)
        closes = df["close"].to_numpy(dtype=float)

        risk = RiskManager(cfg.risk)
        cash = cfg.initial_equity
        pos: Position | None = None
        equity_curve: list[float] = []
        trades: list[dict] = []

        def equity_at(price: float) -> float:
            if pos is None:
                return cash
            return cash + pos.side * pos.qty * (price - pos.entry_price)

        def close_position(price: float, when, reason: str):
            nonlocal cash, pos
            fill = self._fill_price(price, -pos.side)
            pnl = pos.side * pos.qty * (fill - pos.entry_price)
            fees = (pos.entry_price + fill) * pos.qty * fee
            cash += pnl - fees
            trades.append({
                "entry_time": pos.entry_time, "exit_time": when,
                "side": "long" if pos.side == 1 else "short",
                "entry_price": pos.entry_price, "exit_price": fill,
                "qty": pos.qty, "pnl": pnl - fees, "reason": reason,
            })
            pos = None

        for i in range(len(df) - 1):
            # decisions made on bar i fill at bar i+1
            when = pd.Timestamp(ts[i + 1])
            open_px, high_px, low_px = opens[i + 1], highs[i + 1], lows[i + 1]

            # 1. stop loss check on the execution bar
            if pos is not None:
                stop_hit = low_px <= pos.stop_price if pos.side == 1 else high_px >= pos.stop_price
                if stop_hit:
                    close_position(pos.stop_price, when, "stop_loss")

            # 2. risk limits may force liquidation / block entries
            if pos is not None and risk.must_liquidate():
                close_position(open_px, when, "risk_limit")

            # 3. reconcile position with the strategy's target
            target = int(signals[i])
            if not cfg.allow_short and target == -1:
                target = 0
            current = pos.side if pos is not None else 0
            if target != current:
                if pos is not None:
                    close_position(open_px, when, "signal")
                if target != 0 and risk.can_open():
                    fill = self._fill_price(open_px, target)
                    qty = risk.position_size(cash, fill)
                    if qty > 0:
                        cash -= fill * qty * fee
                        pos = Position(
                            side=target, qty=qty, entry_price=fill, entry_time=when,
                            stop_price=risk.stop_price(fill, target),
                        )

            # 4. mark to market on the execution bar's close
            eq = equity_at(closes[i + 1])
            risk.update(when, eq)
            equity_curve.append(eq)

        equity = pd.Series(equity_curve, index=pd.DatetimeIndex(ts[1:]), name="equity")
        trades_df = pd.DataFrame(trades, columns=[
            "entry_time", "exit_time", "side", "entry_price", "exit_price", "qty", "pnl", "reason",
        ])
        metrics = compute_metrics(equity, trades_df, bars_per_year(cfg.interval))
        if risk.state.killed:
            metrics["kill_switch_triggered"] = True
        return BacktestResult(equity=equity, trades=trades_df, metrics=metrics, config=cfg.to_dict())
