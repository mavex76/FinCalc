"""Engine configuration loaded from YAML with safe defaults."""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from pathlib import Path

import yaml


@dataclass
class RiskConfig:
    risk_per_trade_pct: float = 1.0      # % of equity risked on a single trade
    stop_loss_pct: float = 5.0           # stop distance from entry price
    max_leverage: float = 1.0            # notional / equity cap
    daily_loss_limit_pct: float = 3.0    # stop trading for the day past this loss
    max_drawdown_kill_pct: float = 20.0  # kill switch: halt the engine entirely


@dataclass
class EngineConfig:
    symbol: str = "BTCUSDT"
    category: str = "spot"               # bybit category: spot | linear
    interval: str = "D"                  # bybit kline interval: 1 5 15 60 240 D W
    initial_equity: float = 1000.0
    fee_bps: float = 10.0                # taker fee, basis points per side
    slippage_bps: float = 5.0            # execution slippage, basis points
    allow_short: bool = False
    strategy: str = "sma_cross"
    strategy_params: dict = field(default_factory=dict)
    risk: RiskConfig = field(default_factory=RiskConfig)

    @classmethod
    def from_yaml(cls, path: str | Path) -> "EngineConfig":
        raw = yaml.safe_load(Path(path).read_text()) or {}
        risk = RiskConfig(**raw.pop("risk", {}))
        return cls(risk=risk, **raw)

    def to_dict(self) -> dict:
        return asdict(self)
