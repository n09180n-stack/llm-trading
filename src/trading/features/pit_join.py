"""시점 규칙(Point-in-Time) 결합.

- 결정: 거래일 t 장 마감 후. 체결: t+1 시가.
- DART 접수일(rcept_dt)은 날짜만 있으므로 보수적으로 '접수일 다음 거래일'부터 사용 가능(available_date).
  → 장 마감 후 공시가 당일 결정에 섞이는 일을 원천 차단 (반영이 최대 하루 늦어지는 대가).
"""
import pandas as pd


def available_dates(rcept_dt: pd.Series, calendar: pd.DatetimeIndex) -> pd.Series:
    """각 공시가 처음 결정에 쓰일 수 있는 거래일 = 접수일보다 '엄격히' 뒤인 첫 거래일."""
    d = pd.to_datetime(rcept_dt.astype(str), format="%Y%m%d")
    pos = calendar.searchsorted(d, side="right")
    out = pd.Series(pd.NaT, index=rcept_dt.index, dtype="datetime64[ns]")
    ok = pos < len(calendar)
    out[ok] = calendar[pos[ok]]
    return out


def window_inputs(items: pd.DataFrame, code: str, t: pd.Timestamp, calendar: pd.DatetimeIndex,
                  window_days: int) -> pd.DataFrame:
    """결정일 t에 종목 code가 볼 수 있는 항목: available_date ∈ [t-(window-1)거래일, t]."""
    i = calendar.get_loc(t)
    start = calendar[max(0, i - window_days + 1)]
    m = (items["stock_code"] == code) & (items["available_date"] >= start) & (items["available_date"] <= t)
    return items[m]


def fill_date(t: pd.Timestamp, calendar: pd.DatetimeIndex):
    """결정일 t의 체결일 = 다음 거래일 (마지막 날이면 None)."""
    i = calendar.get_loc(t)
    return calendar[i + 1] if i + 1 < len(calendar) else None
