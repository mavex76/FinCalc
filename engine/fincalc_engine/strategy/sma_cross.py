"""Trend following: long while the fast SMA is above the slow SMA."""

from __future__ import annotations

import pandas as pd

from .base import Strategy


class SmaCross(Strategy):
    name = "sma_cross"

    def __init__(self, fast: int = 20, slow: int = 100, allow_short: bool = False):
        super().__init__(fast=fast, slow=slow, allow_short=allow_short)
        if fast >= slow:
            raise ValueError("fast period must be shorter than slow period")
        self.fast, self.slow, self.allow_short = fast, slow, allow_short

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        fast = df["close"].rolling(self.fast).mean()
        slow = df["close"].rolling(self.slow).mean()
        signal = (fast > slow).astype(int)
        if self.allow_short:
            signal = signal.where(fast >= slow, -1)
        signal[slow.isna()] = 0  # warm-up period: stay flat
        return signal
