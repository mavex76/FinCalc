"""Daily close-only history from the Coin Metrics community dataset.

Free, no API key, goes back to 2010 for BTC. Close-only: open/high/low are
filled with the close, so it suits daily close-to-close backtests, not
intraday stop simulation.
"""

from __future__ import annotations

import io

import pandas as pd
import requests

from .store import normalize_ohlcv

_URL = "https://raw.githubusercontent.com/coinmetrics/data/master/csv/{asset}.csv"


def fetch_daily(asset: str = "btc") -> pd.DataFrame:
    resp = requests.get(_URL.format(asset=asset.lower()), timeout=60)
    resp.raise_for_status()
    raw = pd.read_csv(io.StringIO(resp.text), usecols=["time", "PriceUSD"])
    raw = raw.rename(columns={"time": "timestamp", "PriceUSD": "close"}).dropna()
    return normalize_ohlcv(raw)
