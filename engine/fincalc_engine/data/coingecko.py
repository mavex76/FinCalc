"""Recent OHLC from the CoinGecko free API (no key required).

Granularity is decided by CoinGecko: ~30min candles for days<=2,
4h for days<=30, 4-day candles beyond. Good for smoke tests only.
"""

from __future__ import annotations

import pandas as pd
import requests

from .store import normalize_ohlcv

_URL = "https://api.coingecko.com/api/v3/coins/{coin}/ohlc"


def fetch_ohlc(coin: str = "bitcoin", vs_currency: str = "usd", days: int = 30) -> pd.DataFrame:
    resp = requests.get(_URL.format(coin=coin), params={"vs_currency": vs_currency, "days": days}, timeout=60)
    resp.raise_for_status()
    df = pd.DataFrame(resp.json(), columns=["timestamp", "open", "high", "low", "close"])
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
    df["volume"] = 0.0
    return normalize_ohlcv(df)
