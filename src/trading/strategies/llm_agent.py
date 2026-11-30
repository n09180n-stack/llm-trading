"""LLM 에이전트: 결정일·종목별로 시점 규칙을 지킨 공시만 모아 LLM에 묻는다.
입력이 없는 날은 호출하지 않고 HOLD(skip_no_info_days)."""
import pandas as pd
from tqdm import tqdm

from trading.features.pit_join import window_inputs
from trading.llm import prompts
from trading.llm.client import LLMClient


def decide(items: pd.DataFrame, names: dict, close: pd.DataFrame, dates, calendar: pd.DatetimeIndex,
           client: LLMClient, window_days: int, max_items: int, max_body_chars: int) -> pd.DataFrame:
    """items: [stock_code, available_date, rcept_dt, report_nm, body] / close: 종가(index=거래일, columns=코드).
    반환: [date, code, action, confidence, reason, attempts, parse_failed, n_items]"""
    rows = []
    for t in tqdm(dates, desc="LLM 결정"):
        i = calendar.get_loc(t)
        for code in close.columns:
            w = window_inputs(items, code, t, calendar, window_days).sort_values("rcept_dt").tail(max_items)
            if w.empty:
                continue
            ret_5d = close[code].iloc[i] / close[code].iloc[max(0, i - 5)] - 1
            user = prompts.user_prompt(names[code], code, t.strftime("%Y-%m-%d"), ret_5d, [
                {"date": r.rcept_dt, "title": r.report_nm, "body": (r.body or "")[:max_body_chars]}
                for r in w.itertuples()])
            d, meta = client.decide(user)
            rows.append({"date": t, "code": code, **d.model_dump(), "attempts": meta["attempts"],
                         "parse_failed": meta["parse_failed"], "n_items": len(w)})
    cols = ["date", "code", "action", "confidence", "reason", "attempts", "parse_failed", "n_items"]
    return pd.DataFrame(rows, columns=cols)
