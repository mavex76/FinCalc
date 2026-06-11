"""Strategy interface: turn an OHLCV frame into a target-position series."""

from __future__ import annotations

from abc import ABC, abstractmethod

import pandas as pd


class Strategy(ABC):
    """A strategy maps each bar to a target direction: 1 long, 0 flat, -1 short.

    Signals are evaluated on bar close and executed by the backtester/trader
    on the NEXT bar, so implementations must only use information available
    up to and including the current bar (no lookahead).
    """

    name: str = "base"

    def __init__(self, **params):
        self.params = params

    @abstractmethod
    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        """Return a series aligned with df.index containing -1/0/1."""

    def __repr__(self) -> str:
        args = ", ".join(f"{k}={v}" for k, v in self.params.items())
        return f"{self.name}({args})"
