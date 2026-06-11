"""Historical klines from the Bybit v5 API (the production data source).

Requires outbound access to api.bybit.com / api-demo.bybit.com, so this
module is meant for the deployment host (VPS); development environments
behind a restricted proxy can use the coinmetrics/coingecko sources.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone

import pandas as pd
from pybit.unified_trading import HTTP

from .store import normalize_ohlcv

_MAX_LIMIT = 1000  # bybit hard cap per request

_INTERVAL_MS = {
    "1": 60_000, "3": 180_000, "5": 300_000, "15": 900_000, "30": 1_800_000,
    "60": 3_600_000, "120": 7_200_000, "240": 14_400_000, "360": 21_600_000,
    "720": 43_200_000, "D": 86_400_000, "W": 604_800_000,
}


def fetch_klines(
    symbol: str,
    interval: str = "D",
    category: str = "spot",
    start: datetime | None = None,
    end: datetime | None = None,
    testnet: bool = False,
) -> pd.DataFrame:
    """Download klines, paginating past the 1000-candle limit."""
    session = HTTP(testnet=testnet)
    step = _INTERVAL_MS[interval]
    end_ms = int((end or datetime.now(timezone.utc)).timestamp() * 1000)
    start_ms = int(start.timestamp() * 1000) if start else end_ms - step * _MAX_LIMIT

    rows: list[list] = []
    cursor = start_ms
    while cursor < end_ms:
        resp = session.get_kline(
            category=category, symbol=symbol, interval=interval,
            start=cursor, end=end_ms, limit=_MAX_LIMIT,
        )
        batch = resp["result"]["list"]  # newest first
        if not batch:
            break
        rows.extend(batch)
        oldest = min(int(r[0]) for r in batch)
        newest = max(int(r[0]) for r in batch)
        if len(batch) < _MAX_LIMIT:
            break
        cursor = newest + step
        time.sleep(0.25)  # stay well under the public rate limit

    df = pd.DataFrame(rows, columns=["timestamp", "open", "high", "low", "close", "volume", "turnover"])
    df["timestamp"] = pd.to_datetime(df["timestamp"].astype("int64"), unit="ms", utc=True)
    return normalize_ohlcv(df)
