"""기간 시작일 기준 시총 상위 유니버스 선정 (생존 편향 방지).

데이터: FinanceData/marcap (제3자 일별 시총, KRX 공식 아님 — 보고서에 출처·한계 명시).
"""
from pathlib import Path

import pandas as pd


def load_marcap(raw_dir: Path, years) -> pd.DataFrame:
    df = pd.concat([pd.read_parquet(raw_dir / f"marcap-{y}.parquet") for y in years], ignore_index=True)
    df["Code"] = df["Code"].astype(str).str.zfill(6)
    return df


def select_universe(marcap: pd.DataFrame, date: str, n: int, market: str = "KOSPI") -> pd.DataFrame:
    """date 당일 market 시총 상위 n개 (우선주 제외: 종목코드 끝자리가 0이 아닌 종목)."""
    d = marcap[(marcap["Date"] == pd.Timestamp(date)) & (marcap["Market"] == market)]
    if d.empty:
        raise ValueError(f"{date} {market} 데이터 없음 (휴장일 또는 marcap 결측)")
    d = d[d["Code"].str.endswith("0")]
    top = d.sort_values("Marcap", ascending=False).head(n)
    return top[["Code", "Name", "Marcap", "Close", "Stocks"]].reset_index(drop=True).assign(
        cap_rank=lambda x: x.index + 1, base_date=date)
