"""CSV persistence for OHLCV frames with a single normalized schema:
columns = [timestamp (UTC), open, high, low, close, volume], sorted ascending.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

COLUMNS = ["timestamp", "open", "high", "low", "close", "volume"]


def normalize_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["timestamp"] = pd.to_datetime(out["timestamp"], utc=True)
    for col in ["open", "high", "low", "close", "volume"]:
        if col not in out:
            out[col] = out["close"] if col != "volume" else 0.0
        out[col] = pd.to_numeric(out[col], errors="coerce")
    out = out[COLUMNS].dropna(subset=["close"])
    out = out.sort_values("timestamp").drop_duplicates("timestamp")
    return out.reset_index(drop=True)


def save_csv(df: pd.DataFrame, path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    normalize_ohlcv(df).to_csv(path, index=False)
    return path


def load_csv(path: str | Path) -> pd.DataFrame:
    return normalize_ohlcv(pd.read_csv(path))
