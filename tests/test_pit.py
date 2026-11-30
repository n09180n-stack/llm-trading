"""시점 규칙 검증: 미래 정보 혼입 0, 체결은 결정 이후."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from trading.features.pit_join import available_dates, fill_date, window_inputs  # noqa: E402

CAL = pd.bdate_range("2025-01-01", "2025-06-30")


def test_available_is_strictly_after_receipt_and_trading_day():
    rcept = pd.Series(["20250103", "20250104", "20250105", "20250106"])  # 금, 토, 일, 월
    av = available_dates(rcept, CAL)
    assert list(av.dt.strftime("%Y%m%d")) == ["20250106", "20250106", "20250106", "20250107"]


def test_random_windows_never_contain_future():
    rng = np.random.default_rng(0)
    days = pd.date_range("2024-12-01", "2025-06-30")
    items = pd.DataFrame({"stock_code": rng.choice(["A", "B"], 2000),
                          "rcept_dt": rng.choice(days, 2000).astype("datetime64[D]").astype(str)})
    items["rcept_dt"] = items["rcept_dt"].str.replace("-", "")
    items["available_date"] = available_dates(items["rcept_dt"], CAL)
    for t in rng.choice(CAL[5:], 200):
        t = pd.Timestamp(t)
        w = window_inputs(items, "A", t, CAL, 3)
        received = pd.to_datetime(w["rcept_dt"], format="%Y%m%d")
        assert (received < t).all()            # 접수일 당일·이후 정보는 결정에 없음
        assert (w["available_date"] <= t).all()


def test_fill_after_decision():
    for t in CAL[:-1]:
        assert fill_date(t, CAL) > t
    assert fill_date(CAL[-1], CAL) is None
