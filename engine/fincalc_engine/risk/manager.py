"""Risk management: position sizing and hard loss limits.

This is the one component the strategy can never override. The same object
is used by the backtester and the live/paper trader so that limits behave
identically in simulation and in production.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from ..config import RiskConfig


@dataclass
class RiskState:
    day: date | None = None
    day_start_equity: float = 0.0
    peak_equity: float = 0.0
    halted_today: bool = False
    killed: bool = False


class RiskManager:
    def __init__(self, config: RiskConfig):
        self.cfg = config
        self.state = RiskState()

    # --- sizing -----------------------------------------------------------
    def position_size(self, equity: float, price: float) -> float:
        """Quantity such that hitting the stop loses risk_per_trade_pct of equity,
        capped by max_leverage."""
        if price <= 0 or equity <= 0:
            return 0.0
        risk_capital = equity * self.cfg.risk_per_trade_pct / 100
        stop_distance = price * self.cfg.stop_loss_pct / 100
        qty = risk_capital / stop_distance
        max_qty = equity * self.cfg.max_leverage / price
        return min(qty, max_qty)

    def stop_price(self, entry_price: float, side: int) -> float:
        return entry_price * (1 - side * self.cfg.stop_loss_pct / 100)

    # --- limits -----------------------------------------------------------
    def update(self, timestamp, equity: float) -> None:
        """Mark-to-market update; trips the daily limit and the kill switch."""
        s = self.state
        day = timestamp.date()
        if s.day != day:
            s.day = day
            s.day_start_equity = equity
            s.halted_today = False
        s.peak_equity = max(s.peak_equity, equity)

        daily_loss_pct = (s.day_start_equity - equity) / s.day_start_equity * 100 if s.day_start_equity else 0.0
        if daily_loss_pct >= self.cfg.daily_loss_limit_pct:
            s.halted_today = True

        drawdown_pct = (s.peak_equity - equity) / s.peak_equity * 100 if s.peak_equity else 0.0
        if drawdown_pct >= self.cfg.max_drawdown_kill_pct:
            s.killed = True

    def can_open(self) -> bool:
        return not (self.state.killed or self.state.halted_today)

    def must_liquidate(self) -> bool:
        return self.state.killed or self.state.halted_today
