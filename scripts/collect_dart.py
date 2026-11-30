"""Phase 1: 유니버스 30종목의 DART 공시 목록 수집 (+ BODY=True면 선별 유형 본문).
중단 후 재실행하면 저장된 원천 파일은 건너뛴다."""
import logging
import sys
from pathlib import Path

import pandas as pd
import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from trading.data.dart import corp_codes, document_text, filing_list  # noqa: E402

BGN, END = "20241201", "20261130"  # 백테스트 시작 전 1개월 여유(입력 창용) 포함
BODY = True                        # 선별 유형 본문 수집 (configs/base.yaml dart.body_report_keywords)
RAW, OUT = ROOT / "data/raw/dart", ROOT / "data/processed"

load_dotenv(ROOT / ".env")
logging.basicConfig(filename=ROOT / "logs/collect_dart.log", level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s %(message)s", encoding="utf-8")
log = logging.getLogger("collect_dart")

uni = pd.read_csv(OUT / "universe_2025.csv", dtype={"Code": str})
cc = corp_codes(RAW).set_index("stock_code")
missing = sorted(set(uni["Code"]) - set(cc.index))
if missing:
    log.error("corp_code 매핑 실패: %s", missing)

frames = []
for code in uni["Code"]:
    if code in missing:
        continue
    try:
        df = filing_list(cc.loc[code, "corp_code"], BGN, END, RAW)
        frames.append(df.assign(stock_code_univ=code))
        log.info("%s 공시 %d건", code, len(df))
    except Exception as e:
        log.error("%s 목록 실패: %s", code, e)
filings = pd.concat(frames, ignore_index=True)
filings.to_parquet(OUT / "dart_list.parquet")
print(f"공시 목록 {len(filings)}건, 종목 {filings['stock_code_univ'].nunique()}, 매핑 실패 {missing}")

if BODY:
    cfg = yaml.safe_load((ROOT / "configs/base.yaml").read_text(encoding="utf-8"))["dart"]
    pat = "|".join(cfg["body_report_keywords"])
    sel = filings[filings["report_nm"].str.contains(pat, regex=True)]
    bodies, n_fail = {}, 0
    for no in sel["rcept_no"]:
        try:
            bodies[no] = document_text(no, RAW, cfg["max_body_chars"])
        except Exception as e:
            n_fail += 1
            log.error("%s 본문 실패: %s", no, e)
    sel.assign(body=sel["rcept_no"].map(bodies)).to_parquet(OUT / "dart_bodies.parquet")
    print(f"본문 대상 {len(sel)}건, 성공 {len(bodies)}, 실패 {n_fail}")
