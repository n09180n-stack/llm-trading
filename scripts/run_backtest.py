"""LLM 에이전트 백테스트 + 베이스라인(KOSPI 보유, 유니버스 동일비중 보유).
결과: results/<run_id>/ 에 config 사본·git 해시·라이브러리 버전·결정·체결·지표 저장."""
import json
import shutil
import subprocess
import sys
from datetime import datetime
from importlib.metadata import version
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from trading.backtest.engine import Costs, run  # noqa: E402
from trading.backtest.metrics import summary  # noqa: E402
from trading.features.pit_join import available_dates  # noqa: E402
from trading.llm.client import LLMClient  # noqa: E402
from trading.strategies.llm_agent import decide  # noqa: E402

# ── 실행 범위 (작은 E2E 확인: 종목 3개 × 1개월) ──
START, END = "2025-02-03", "2025-02-28"
CODES = ["005930", "000660", "055550"]   # None이면 유니버스 전체
MAX_ITEMS, MAX_BODY_CHARS = 5, 1500

cfg = yaml.safe_load((ROOT / "configs/base.yaml").read_text(encoding="utf-8"))
P = ROOT / "data/processed"
uni = pd.read_csv(P / "universe_2025.csv", dtype={"Code": str})
codes = CODES or list(uni["Code"])
names = dict(zip(uni["Code"], uni["Name"], strict=True))

px = pd.read_parquet(P / "prices.parquet").reset_index()
wide = {f: px.pivot(index="Date", columns="Code", values=f)[codes] for f in ("Open", "Close", "Volume")}
cal = wide["Open"].index
dates = cal[(cal >= START) & (cal <= END)]
sl = slice(dates[0], dates[-1])

items = pd.read_parquet(P / "dart_bodies.parquet")
items["stock_code"] = items["stock_code_univ"]  # DART 응답에도 stock_code 열이 있어 rename하면 열 이름이 중복됨
items["available_date"] = available_dates(items["rcept_dt"], cal)

client = LLMClient(cfg["llm"], ROOT / "cache")
dec = decide(items, names, wide["Close"], dates, cal, client, cfg["pit"]["window_days"], MAX_ITEMS, MAX_BODY_CHARS)

c = cfg["costs"]
costs = Costs(c["commission_buy"], c["commission_sell"], {int(k): v for k, v in c["sell_tax"].items()},
              c["slippage_bp"] / 1e4)
o, v = wide["Open"].loc[sl], wide["Volume"].loc[sl]
eq_llm, tr_llm = run(dec, o, v, costs)
bh = pd.DataFrame({"date": dates[0], "code": codes, "action": "BUY"})
eq_bh, tr_bh = run(bh, o, v, costs)
kospi = pd.read_parquet(P / "kospi.parquet")["Open"].loc[sl]

rf = cfg["risk_free_rate"] if isinstance(cfg["risk_free_rate"], float) else 0.0
res = pd.DataFrame({
    "llm_agent": summary(eq_llm, tr_llm, rf, kospi),
    "equal_weight_bh": summary(eq_bh, tr_bh, rf, kospi),
    "kospi_bh": summary(kospi / kospi.iloc[0], pd.DataFrame(columns=["status"]), rf),
}).T

run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
out = ROOT / "results" / run_id
out.mkdir(parents=True)
shutil.copy(ROOT / "configs/base.yaml", out / "config.yaml")
meta = {"start": START, "end": END, "codes": codes, "max_items": MAX_ITEMS, "max_body_chars": MAX_BODY_CHARS,
        "git": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip(),
        "versions": {p: version(p) for p in ("pandas", "numpy", "ollama", "pydantic")},
        "n_calls": len(dec), "parse_fail_rate": float(dec["parse_failed"].mean()) if len(dec) else None,
        "risk_free_rate_note": "config TODO → 0으로 계산" if rf == 0.0 else ""}
(out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
dec.to_csv(out / "decisions.csv", index=False, encoding="utf-8-sig")
tr_llm.to_csv(out / "trades.csv", index=False, encoding="utf-8-sig")
pd.DataFrame({"llm_agent": eq_llm, "equal_weight_bh": eq_bh, "kospi_bh": kospi / kospi.iloc[0]}).to_csv(
    out / "equity.csv", encoding="utf-8-sig")
res.to_csv(out / "metrics.csv", encoding="utf-8-sig")
print(res.round(4).to_string())
print(f"\nrun_id={run_id} | LLM 호출 {len(dec)} | 파싱 실패율 {meta['parse_fail_rate']} | rf: {meta['risk_free_rate_note']}")
print(dec["action"].value_counts().to_string() if len(dec) else "결정 없음")
