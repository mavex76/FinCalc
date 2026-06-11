"""Mean reversion: buy oversold (RSI below entry), exit overbought."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .base import Strategy


def rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / period, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / period, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - 100 / (1 + rs)


class RsiMeanRev(Strategy):
    name = "rsi_meanrev"

    def __init__(self, period: int = 14, entry: float = 30.0, exit: float = 55.0):
        super().__init__(period=period, entry=entry, exit=exit)
        self.period, self.entry, self.exit = period, entry, exit

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        r = rsi(df["close"], self.period)
        signal = pd.Series(np.nan, index=df.index)
        signal[r < self.entry] = 1
        signal[r > self.exit] = 0
        return signal.ffill().fillna(0).astype(int)
