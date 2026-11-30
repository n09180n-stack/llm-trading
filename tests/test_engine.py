"""손으로 계산 가능한 예제로 엔진·지표 검증."""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from trading.backtest.engine import Costs, run  # noqa: E402
from trading.backtest.metrics import mdd  # noqa: E402

CAL = pd.bdate_range("2025-01-06", periods=5)
OPEN = pd.DataFrame({"A": [100, 110, 121, 100, 100], "B": [50, 50, 50, 50, 50]}, index=CAL, dtype=float)
VOL = pd.DataFrame(1, index=CAL, columns=["A", "B"])
ZERO = Costs(0, 0, 0, 0)


def dec(rows):
    return pd.DataFrame(rows, columns=["date", "code", "action"])


def test_buy_fills_next_open_and_sell():
    # day0 BUY A → day1 시가 110 매수, day2 SELL → day3 시가 100 매도
    eq, tr = run(dec([(CAL[0], "A", "BUY"), (CAL[2], "A", "SELL")]), OPEN, VOL, ZERO)
    # 슬롯 A: 0.5 → day2 0.5*121/110=0.55 → day3 0.5*100/110
    assert eq.iloc[0] == pytest.approx(1.0)
    assert eq.iloc[1] == pytest.approx(1.0)        # 매수 당일엔 아직 수익 없음
    assert eq.iloc[2] == pytest.approx(0.5 * 121 / 110 + 0.5)
    assert eq.iloc[4] == pytest.approx(0.5 * 100 / 110 + 0.5)
    assert tr.loc[tr.action == "BUY", "date"].iloc[0] == CAL[1]
    assert tr["trade_return"].dropna().iloc[0] == pytest.approx(100 / 110 - 1)


def test_costs():
    c = Costs(commission_buy=0.01, commission_sell=0.01, sell_tax=0.02, slippage=0.0)
    eq, tr = run(dec([(CAL[0], "B", "BUY"), (CAL[1], "B", "SELL")]), OPEN, VOL, c)
    # 가격 불변: 0.5 * 0.99 * (1-0.03)
    assert eq.iloc[-1] == pytest.approx(0.5 + 0.5 * 0.99 * 0.97)


def test_tax_by_year():
    c = Costs(0, 0, {2025: 0.0015, 2026: 0.002}, 0)
    eq, _ = run(dec([(CAL[0], "B", "BUY"), (CAL[1], "B", "SELL")]), OPEN, VOL, c)
    assert eq.iloc[-1] == pytest.approx(0.5 + 0.5 * (1 - 0.0015))


def test_blocked_when_suspended_and_redundant_orders_ignored():
    vol = VOL.copy()
    vol.loc[CAL[1], "A"] = 0
    eq, tr = run(dec([(CAL[0], "A", "BUY"), (CAL[0], "B", "SELL")]), OPEN, vol, ZERO)
    assert list(tr["status"]) == ["blocked"]       # A는 정지로 미체결, 미보유 B의 SELL은 무시
    assert eq.iloc[-1] == pytest.approx(1.0)


def test_decision_on_last_day_not_filled():
    eq, tr = run(dec([(CAL[-1], "A", "BUY")]), OPEN, VOL, ZERO)
    assert tr.empty


def test_mdd():
    assert mdd(pd.Series([1.0, 1.2, 0.9, 1.3])) == pytest.approx(0.9 / 1.2 - 1)
