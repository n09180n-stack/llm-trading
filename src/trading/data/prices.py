"""일봉 OHLCV·KOSPI 지수 수집 (FinanceDataReader). 원천은 data/raw에 그대로 저장."""
from pathlib import Path

import FinanceDataReader as fdr
import pandas as pd


def fetch_ohlcv(code: str, start: str, end: str, raw_dir: Path) -> pd.DataFrame:
    """종목(또는 지수 심볼 'KS11') 일봉을 받아 원천 CSV로 저장 후 반환. 실패는 예외로 그대로 올림."""
    df = fdr.DataReader(code, start, end)
    raw_dir.mkdir(parents=True, exist_ok=True)
    df.to_csv(raw_dir / f"{code}.csv", encoding="utf-8-sig")
    return df


def coverage(prices: dict, calendar: pd.DatetimeIndex) -> pd.DataFrame:
    """종목별 거래일 수·결측일·거래량 0일(거래정지 의심) 집계. calendar = KOSPI 지수 거래일."""
    rows = []
    for code, df in prices.items():
        idx = pd.DatetimeIndex(df.index)
        rows.append({"Code": code, "rows": len(df),
                     "missing_days": len(calendar.difference(idx)),
                     "zero_volume_days": int((df["Volume"] == 0).sum()),
                     "first": idx.min().date() if len(idx) else None,
                     "last": idx.max().date() if len(idx) else None})
    out = pd.DataFrame(rows)
    out["missing_rate"] = out["missing_days"] / len(calendar)
    return out
