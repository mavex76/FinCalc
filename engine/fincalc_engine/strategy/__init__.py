from .base import Strategy
from .rsi_meanrev import RsiMeanRev
from .sma_cross import SmaCross

REGISTRY: dict[str, type[Strategy]] = {
    SmaCross.name: SmaCross,
    RsiMeanRev.name: RsiMeanRev,
}


def get_strategy(name: str, **params) -> Strategy:
    try:
        cls = REGISTRY[name]
    except KeyError:
        raise ValueError(f"unknown strategy {name!r}; available: {sorted(REGISTRY)}") from None
    return cls(**params)


__all__ = ["Strategy", "SmaCross", "RsiMeanRev", "REGISTRY", "get_strategy"]
