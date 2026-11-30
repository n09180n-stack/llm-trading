"""Phase 0 환경 점검. 키 값은 절대 출력하지 않는다(존재 여부만)."""
import importlib
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
results = []  # (항목, PASS/FAIL, 비고)


def check(name, fn):
    try:
        results.append((name, "PASS", fn() or ""))
    except Exception as e:  # 실패 원인을 그대로 보고 (절대 규칙 3)
        results.append((name, "FAIL", f"{type(e).__name__}: {e}"[:120]))


def py_version():
    assert sys.version_info[:2] == (3, 11), sys.version
    return sys.version.split()[0]


check("python 3.11", py_version)

for mod in ["pykrx", "FinanceDataReader", "pandas", "numpy", "pyarrow", "requests", "dotenv",
            "ollama", "pydantic", "kiwipiepy", "scipy", "statsmodels", "tqdm", "yaml", "matplotlib"]:
    check(f"import {mod}", lambda m=mod: getattr(importlib.import_module(m), "__version__", ""))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")
for key in ["DART_API_KEY", "KRX_ID", "KRX_PW", "KIS_APP_KEY", "KIS_APP_SECRET", "KIS_ACCOUNT"]:
    def has_key(k=key):
        assert os.getenv(k), "미설정"
        return "설정됨"
    check(f".env {key}", has_key)


def ollama_gpu():
    import ollama
    import yaml
    tag = yaml.safe_load((ROOT / "configs/base.yaml").read_text(encoding="utf-8"))["llm"]["model_tag"]
    ollama.generate(model=tag, prompt="1+1=", options={"num_predict": 1})
    loaded = [m for m in ollama.ps().models if m.model.startswith(tag)]
    assert loaded, f"{tag} 로드 안 됨"
    m = loaded[0]
    assert m.size_vram > 0, "GPU(VRAM) 미사용"
    return f"{tag} VRAM {m.size_vram / 1e9:.1f}GB / 전체 {m.size / 1e9:.1f}GB"


check("ollama 연결·GPU", ollama_gpu)


def pykrx_call():
    from pykrx import stock
    df = stock.get_market_ohlcv("20250102", "20250110", "005930")
    assert len(df) > 0, "빈 응답"
    return f"005930 {len(df)}행"


check("pykrx 1회 호출", pykrx_call)


def dart_call():
    import requests
    r = requests.get("https://opendart.fss.or.kr/api/list.json", timeout=15, params={
        "crtfc_key": os.getenv("DART_API_KEY", ""), "corp_code": "00126380",
        "bgn_de": "20250101", "end_de": "20250131", "page_count": 1})
    j = r.json()
    assert j.get("status") == "000", f"status={j.get('status')} {j.get('message')}"
    return f"삼성전자 공시 total={j.get('total_count')}"


check("DART 1회 호출", dart_call)

w = max(len(n) for n, _, _ in results)
for name, status, note in results:
    print(f"{name:<{w}}  {status:<4}  {note}")
n_fail = sum(s == "FAIL" for _, s, _ in results)
print(f"\n{len(results) - n_fail}/{len(results)} PASS")
sys.exit(1 if n_fail else 0)
