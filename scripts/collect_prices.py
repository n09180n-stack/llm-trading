"""Phase 1: 유니버스 선정 + 일봉·지수 수집 + 커버리지 표."""
import logging
import sys
from pathlib import Path

import FinanceDataReader as fdr
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from trading.data.prices import coverage, fetch_ohlcv  # noqa: E402
from trading.data.universe import load_marcap, select_universe  # noqa: E402

START, END = "2025-01-02", "2026-11-26"   # END = marcap 최신 데이터일
N = 30
RAW, OUT = ROOT / "data/raw", ROOT / "data/processed"

logging.basicConfig(filename=ROOT / "logs/collect_prices.log", level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s", encoding="utf-8")
OUT.mkdir(parents=True, exist_ok=True)

# 1) 유니버스
uni = select_universe(load_marcap(RAW / "marcap", [2025]), START, N)
delist = fdr.StockListing("KRX-DELISTING")
delist = delist[(pd.to_datetime(delist["DelistingDate"]) >= START) & delist["Symbol"].isin(uni["Code"])]
uni["delisted"] = uni["Code"].isin(delist["Symbol"])
uni.to_csv(OUT / "universe_2025.csv", index=False, encoding="utf-8-sig")
logging.info("universe %d종목, 기간 중 상장폐지 %d", len(uni), uni["delisted"].sum())

# 2) 지수 + 종목 일봉 (실패는 숨기지 않고 기록)
kospi = fetch_ohlcv("KS11", START, END, RAW / "prices")
kospi.to_parquet(OUT / "kospi.parquet")
prices, failed = {}, []
for code in uni["Code"]:
    try:
        prices[code] = fetch_ohlcv(code, START, END, RAW / "prices")
    except Exception as e:
        failed.append(code)
        logging.error("%s 수집 실패: %s", code, e)
pd.concat(prices, names=["Code", "Date"]).to_parquet(OUT / "prices.parquet")

# 3) 커버리지
cov = uni[["Code", "Name"]].merge(coverage(prices, pd.DatetimeIndex(kospi.index)), on="Code", how="left")
cov.to_csv(OUT / "coverage_prices.csv", index=False, encoding="utf-8-sig")
print(cov.to_string())
print(f"\n지수 거래일 {len(kospi)} | 실패 {failed} | 기간 중 상장폐지 {uni['delisted'].sum()}")
