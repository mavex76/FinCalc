"""Engine tests on synthetic data — no network required."""

import numpy as np
import pandas as pd
import pytest

from fincalc_engine.backtest import Backtester
from fincalc_engine.config import EngineConfig, RiskConfig
from fincalc_engine.risk import RiskManager
from fincalc_engine.strategy import RsiMeanRev, SmaCross, get_strategy


def make_df(prices: np.ndarray) -> pd.DataFrame:
    ts = pd.date_range("2024-01-01", periods=len(prices), freq="D", tz="UTC")
    return pd.DataFrame({
        "timestamp": ts, "open": prices, "high": prices * 1.01,
        "low": prices * 0.99, "close": prices, "volume": 1.0,
    })


def trending_up(n=400):
    rng = np.random.default_rng(7)
    return make_df(100 * np.cumprod(1 + 0.003 + rng.normal(0, 0.005, n)))


def crashing(n=200):
    return make_df(100 * np.cumprod(np.full(n, 0.97)))


def test_sma_cross_profits_in_uptrend():
    cfg = EngineConfig(strategy_params={"fast": 10, "slow": 30})
    result = Backtester(cfg, SmaCross(fast=10, slow=30)).run(trending_up())
    assert result.metrics["n_trades"] >= 1
    assert result.metrics["final_equity"] > cfg.initial_equity


def test_no_lookahead_signal_alignment():
    # signal at bar i must only depend on bars <= i
    df = trending_up()
    strat = SmaCross(fast=5, slow=20)
    full = strat.generate_signals(df)
    partial = strat.generate_signals(df.iloc[:100].copy())
    assert (full.iloc[:100].to_numpy() == partial.to_numpy()).all()


def test_stop_loss_caps_single_trade_loss():
    cfg = EngineConfig(
        risk=RiskConfig(risk_per_trade_pct=1.0, stop_loss_pct=5.0, max_leverage=1.0),
        strategy_params={"fast": 5, "slow": 20},
    )
    # uptrend then crash: stop must exit before losses exceed ~1% + costs per trade
    df = pd.concat([trending_up(120), crashing(60)], ignore_index=True)
    df["timestamp"] = pd.date_range("2024-01-01", periods=len(df), freq="D", tz="UTC")
    result = Backtester(cfg, SmaCross(fast=5, slow=20)).run(df)
    worst = result.trades["pnl"].min()
    assert worst > -cfg.initial_equity * 0.03  # 1% risk + slippage/fees margin


def test_kill_switch_halts_trading():
    risk = RiskManager(RiskConfig(max_drawdown_kill_pct=10.0))
    ts = pd.Timestamp("2024-01-01", tz="UTC")
    risk.update(ts, 1000.0)
    risk.update(ts + pd.Timedelta(days=1), 850.0)  # -15% drawdown
    assert risk.state.killed
    assert not risk.can_open()
    assert risk.must_liquidate()


def test_daily_loss_limit_resets_next_day():
    risk = RiskManager(RiskConfig(daily_loss_limit_pct=3.0, max_drawdown_kill_pct=50.0))
    day1 = pd.Timestamp("2024-01-01 00:00", tz="UTC")
    risk.update(day1, 1000.0)
    risk.update(day1 + pd.Timedelta(hours=4), 960.0)  # -4% intraday
    assert risk.state.halted_today and not risk.can_open()
    risk.update(day1 + pd.Timedelta(days=1), 960.0)   # new day
    assert risk.can_open()


def test_position_sizing_respects_leverage_cap():
    risk = RiskManager(RiskConfig(risk_per_trade_pct=5.0, stop_loss_pct=1.0, max_leverage=1.0))
    qty = risk.position_size(equity=1000.0, price=100.0)
    assert qty * 100.0 <= 1000.0 + 1e-9  # notional never exceeds equity at 1x


def test_rsi_strategy_outputs_valid_signals():
    sig = RsiMeanRev().generate_signals(trending_up())
    assert set(sig.unique()).issubset({0, 1})


def test_registry():
    assert get_strategy("sma_cross", fast=5, slow=10).name == "sma_cross"
    with pytest.raises(ValueError):
        get_strategy("nope")
