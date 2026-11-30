import numpy as np
import pandas as pd

DAYS = 252


def mdd(equity: pd.Series) -> float:
    return float((equity / equity.cummax() - 1).min())


def summary(equity: pd.Series, trades: pd.DataFrame, rf: float, bench: pd.Series | None = None) -> dict:
    r = equity.pct_change().dropna()
    years = len(r) / DAYS
    cum = equity.iloc[-1] / equity.iloc[0] - 1
    filled = trades[trades["status"] == "filled"] if len(trades) else trades
    closed = filled["trade_return"].dropna() if "trade_return" in filled else pd.Series(dtype=float)
    out = {
        "cum_return": cum,
        "ann_return": (1 + cum) ** (1 / years) - 1 if years > 0 else np.nan,
        "sharpe": (r.mean() - rf / DAYS) / r.std() * np.sqrt(DAYS) if r.std() > 0 else np.nan,
        "mdd": mdd(equity),
        "n_trades": len(filled),
        "trades_per_year": len(filled) / years if years > 0 else np.nan,
        "win_rate": float((closed > 0).mean()) if len(closed) else np.nan,
    }
    if bench is not None:
        out["excess_vs_bench"] = cum - (bench.iloc[-1] / bench.iloc[0] - 1)
    return out
