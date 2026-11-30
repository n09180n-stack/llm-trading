"""롱 온리·종목당 동일 비중 백테스트.

- 자본을 종목 수 N개의 슬롯으로 1/N씩 나누고, 슬롯은 각자 복리로 굴러간다(재조정 없음).
- 결정일 t의 BUY/SELL은 t+1 시가에 체결. BUY→보유, SELL→청산, HOLD→유지. 보유 중 BUY·미보유 중 SELL은 무시.
- 가치는 매 거래일 시가 기준으로 평가(시가→시가 수익률).
- 체결일 거래량이 0(거래정지)이면 주문은 체결되지 않고 trades에 'blocked'로 남는다.
"""
from dataclasses import dataclass

import pandas as pd


@dataclass
class Costs:
    commission_buy: float
    commission_sell: float
    sell_tax: float | dict  # 단일 비율 또는 {연도: 비율} (세율이 연도별로 다름)
    slippage: float  # 비율 (bp/1e4)

    def tax(self, d) -> float:
        return self.sell_tax[d.year] if isinstance(self.sell_tax, dict) else self.sell_tax


def run(decisions: pd.DataFrame, open_px: pd.DataFrame, volume: pd.DataFrame, costs: Costs):
    """decisions: [date, code, action] / open_px, volume: index=거래일, columns=종목코드.
    반환: (equity: 시가 기준 일별 포트폴리오 가치 Series, 시작 1.0), trades DataFrame"""
    cal = open_px.index
    codes = list(open_px.columns)
    n = len(codes)
    slot = dict.fromkeys(codes, 1.0 / n)
    held = dict.fromkeys(codes, False)
    entry = {}
    # 결정일 → 체결일(다음 거래일)로 옮긴 주문표
    nxt = pd.Series(cal[1:], index=cal[:-1])
    orders = decisions[decisions["action"].isin(["BUY", "SELL"]) & decisions["date"].isin(nxt.index)].copy()
    orders["fill"] = orders["date"].map(nxt)
    by_fill = {d: g for d, g in orders.groupby("fill")}

    equity, trades = [], []
    for k, d in enumerate(cal):
        if k > 0:  # 전일 시가→오늘 시가 보유 수익
            prev = cal[k - 1]
            for c in codes:
                if held[c]:
                    slot[c] *= open_px.at[d, c] / open_px.at[prev, c]
        for _, o in by_fill.get(d, pd.DataFrame()).iterrows():
            c, a = o["code"], o["action"]
            if (a == "BUY") == held[c]:
                continue
            if volume.at[d, c] == 0:
                trades.append({"date": d, "code": c, "action": a, "status": "blocked"})
                continue
            if a == "BUY":
                slot[c] *= 1 - costs.commission_buy - costs.slippage
                entry[c] = slot[c]
            else:
                slot[c] *= 1 - costs.commission_sell - costs.tax(d) - costs.slippage
            held[c] = a == "BUY"
            t = {"date": d, "code": c, "action": a, "status": "filled", "price": open_px.at[d, c]}
            if a == "SELL":
                t["trade_return"] = slot[c] / entry.pop(c) - 1
            trades.append(t)
        equity.append(sum(slot.values()))
    return pd.Series(equity, index=cal, name="equity"), pd.DataFrame(trades)
