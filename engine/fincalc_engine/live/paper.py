"""Paper trading loop against the Bybit DEMO environment.

Safety first:
- connects with demo=True (api-demo.bybit.com): demo funds only;
- refuses real-account keys unless FINCALC_I_UNDERSTAND_LIVE_RISK=yes is set
  AND live=True is passed explicitly — and even then you should not do it
  until the strategy has months of profitable demo history;
- API keys are read from the environment (BYBIT_API_KEY / BYBIT_API_SECRET),
  never from files in the repository.

The loop polls the latest klines once per bar, feeds them to the same
Strategy and RiskManager used in backtests, and reconciles the live
position with the strategy target using market orders.
"""

from __future__ import annotations

import logging
import os
import time
from datetime import datetime, timezone

import pandas as pd
from pybit.unified_trading import HTTP

from ..config import EngineConfig
from ..data.store import normalize_ohlcv
from ..risk import RiskManager
from ..strategy import Strategy, get_strategy

log = logging.getLogger("fincalc.paper")

_INTERVAL_SECONDS = {
    "1": 60, "5": 300, "15": 900, "60": 3600, "240": 14400, "D": 86400,
}


class PaperTrader:
    def __init__(self, config: EngineConfig, strategy: Strategy | None = None, live: bool = False):
        if live and os.environ.get("FINCALC_I_UNDERSTAND_LIVE_RISK") != "yes":
            raise RuntimeError(
                "Live trading is disabled. Run on the demo environment, and only "
                "consider live after a long profitable demo period."
            )
        api_key = os.environ.get("BYBIT_API_KEY")
        api_secret = os.environ.get("BYBIT_API_SECRET")
        if not api_key or not api_secret:
            raise RuntimeError("Set BYBIT_API_KEY and BYBIT_API_SECRET in the environment.")

        self.cfg = config
        self.strategy = strategy or get_strategy(config.strategy, **config.strategy_params)
        self.risk = RiskManager(config.risk)
        self.session = HTTP(demo=not live, api_key=api_key, api_secret=api_secret)
        self.live = live

    # --- exchange helpers ---------------------------------------------------
    def _klines(self, limit: int = 400) -> pd.DataFrame:
        resp = self.session.get_kline(
            category=self.cfg.category, symbol=self.cfg.symbol,
            interval=self.cfg.interval, limit=limit,
        )
        df = pd.DataFrame(
            resp["result"]["list"],
            columns=["timestamp", "open", "high", "low", "close", "volume", "turnover"],
        )
        df["timestamp"] = pd.to_datetime(df["timestamp"].astype("int64"), unit="ms", utc=True)
        return normalize_ohlcv(df)

    def _equity(self) -> float:
        resp = self.session.get_wallet_balance(accountType="UNIFIED")
        return float(resp["result"]["list"][0]["totalEquity"])

    def _position_qty(self) -> float:
        """Signed position size; spot uses the base-coin balance."""
        if self.cfg.category == "spot":
            coin = self.cfg.symbol.replace("USDT", "")
            resp = self.session.get_wallet_balance(accountType="UNIFIED", coin=coin)
            rows = resp["result"]["list"][0]["coin"]
            return float(rows[0]["walletBalance"]) if rows else 0.0
        resp = self.session.get_positions(category=self.cfg.category, symbol=self.cfg.symbol)
        rows = resp["result"]["list"]
        if not rows or float(rows[0]["size"]) == 0:
            return 0.0
        size = float(rows[0]["size"])
        return size if rows[0]["side"] == "Buy" else -size

    def _market_order(self, side: str, qty: float) -> None:
        log.info("order: %s %.6f %s", side, qty, self.cfg.symbol)
        self.session.place_order(
            category=self.cfg.category, symbol=self.cfg.symbol,
            side=side, orderType="Market", qty=str(round(qty, 6)),
        )

    # --- main loop ------------------------------------------------------------
    def step(self) -> dict:
        """One reconciliation pass; returns a status dict for logging/UI."""
        df = self._klines()
        target = int(self.strategy.generate_signals(df).iloc[-1])
        if not self.cfg.allow_short:
            target = max(target, 0)

        equity = self._equity()
        now = datetime.now(timezone.utc)
        self.risk.update(pd.Timestamp(now), equity)

        qty = self._position_qty()
        current = 1 if qty > 1e-9 else -1 if qty < -1e-9 else 0
        price = float(df["close"].iloc[-1])

        if self.risk.must_liquidate() and current != 0:
            self._market_order("Sell" if current == 1 else "Buy", abs(qty))
            current = 0
        elif target != current:
            if current != 0:
                self._market_order("Sell" if current == 1 else "Buy", abs(qty))
            if target != 0 and self.risk.can_open():
                size = self.risk.position_size(equity, price)
                if size > 0:
                    self._market_order("Buy" if target == 1 else "Sell", size)

        status = {
            "time": now.isoformat(), "price": price, "equity": equity,
            "target": target, "killed": self.risk.state.killed,
            "halted_today": self.risk.state.halted_today,
        }
        log.info("status: %s", status)
        return status

    def run_forever(self) -> None:
        period = _INTERVAL_SECONDS.get(self.cfg.interval, 3600)
        log.info("paper trader started: %s %s every %ss (demo=%s)",
                 self.cfg.symbol, self.strategy, period, not self.live)
        while True:
            try:
                status = self.step()
                if status["killed"]:
                    log.error("kill switch triggered — stopping the engine")
                    return
            except Exception:
                log.exception("step failed; retrying next cycle")
            time.sleep(period)
