"""Command line interface: fetch data, run backtests, start paper trading."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from .backtest import Backtester
from .config import EngineConfig
from .data.store import load_csv, save_csv
from .strategy import REGISTRY, get_strategy


def _parse_params(pairs: list[str]) -> dict:
    """Turn ['fast=20', 'slow=100'] into a typed dict."""
    out = {}
    for pair in pairs:
        key, _, value = pair.partition("=")
        try:
            out[key] = json.loads(value)
        except json.JSONDecodeError:
            out[key] = value
    return out


def cmd_fetch(args) -> int:
    if args.source == "bybit":
        from .data.bybit import fetch_klines
        df = fetch_klines(args.symbol, interval=args.interval, category=args.category)
    elif args.source == "coingecko":
        from .data.coingecko import fetch_ohlc
        df = fetch_ohlc(days=args.days)
    else:
        from .data.coinmetrics import fetch_daily
        df = fetch_daily(args.asset)
    path = save_csv(df, args.out)
    print(f"saved {len(df)} bars -> {path}")
    return 0


def cmd_backtest(args) -> int:
    cfg = EngineConfig.from_yaml(args.config) if args.config else EngineConfig()
    if args.strategy:
        cfg.strategy = args.strategy
    if args.param:
        cfg.strategy_params = {**cfg.strategy_params, **_parse_params(args.param)}
    if args.equity:
        cfg.initial_equity = args.equity
    if args.interval:
        cfg.interval = args.interval

    df = load_csv(args.data)
    if args.since:
        import pandas as pd
        df = df[df["timestamp"] >= pd.Timestamp(args.since, tz="UTC")].reset_index(drop=True)

    strategy = get_strategy(cfg.strategy, **cfg.strategy_params)
    result = Backtester(cfg, strategy).run(df)

    print(f"strategy : {strategy}")
    print(f"bars     : {len(df)}  ({df['timestamp'].iloc[0].date()} -> {df['timestamp'].iloc[-1].date()})")
    for key, value in result.metrics.items():
        print(f"{key:18s}: {value}")
    if args.trades_out:
        result.trades.to_csv(args.trades_out, index=False)
        print(f"trades saved -> {args.trades_out}")
    if args.equity_out:
        result.equity.to_csv(args.equity_out)
        print(f"equity curve saved -> {args.equity_out}")
    return 0


def cmd_paper(args) -> int:
    from .live import PaperTrader

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    cfg = EngineConfig.from_yaml(args.config)
    trader = PaperTrader(cfg)
    if args.once:
        print(json.dumps(trader.step(), indent=2))
    else:
        trader.run_forever()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="fincalc-engine", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("fetch", help="download OHLCV data to CSV")
    p.add_argument("--source", choices=["bybit", "coingecko", "coinmetrics"], default="coinmetrics")
    p.add_argument("--symbol", default="BTCUSDT")
    p.add_argument("--asset", default="btc", help="coinmetrics asset id")
    p.add_argument("--interval", default="D")
    p.add_argument("--category", default="spot")
    p.add_argument("--days", type=int, default=30, help="coingecko lookback")
    p.add_argument("--out", default="data/ohlcv.csv")
    p.set_defaults(func=cmd_fetch)

    p = sub.add_parser("backtest", help="run a backtest on a CSV dataset")
    p.add_argument("--data", required=True)
    p.add_argument("--config", help="YAML config (optional)")
    p.add_argument("--strategy", choices=sorted(REGISTRY))
    p.add_argument("--param", action="append", default=[], metavar="KEY=VALUE")
    p.add_argument("--equity", type=float, help="initial equity override")
    p.add_argument("--interval", help="bar interval for annualization (default D)")
    p.add_argument("--since", help="only use bars from this date (YYYY-MM-DD)")
    p.add_argument("--trades-out")
    p.add_argument("--equity-out")
    p.set_defaults(func=cmd_backtest)

    p = sub.add_parser("paper", help="run the paper trader on Bybit demo")
    p.add_argument("--config", required=True)
    p.add_argument("--once", action="store_true", help="single reconciliation pass, then exit")
    p.set_defaults(func=cmd_paper)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
