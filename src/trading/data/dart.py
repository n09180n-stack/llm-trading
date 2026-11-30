"""DART OpenAPI 수집: corp_code 매핑, 공시 목록, 선별 본문.

원천 응답은 data/raw/dart/ 아래에 그대로 저장하고, 파일이 있으면 재호출하지 않는다(체크포인트).
접수일(rcept_dt)은 날짜만 제공 → 시점 규칙상 '다음 거래일 결정부터 반영'은 pit_join에서 처리.
"""
import html
import io
import json
import logging
import os
import re
import time
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import pandas as pd
import requests

BASE = "https://opendart.fss.or.kr/api"
SLEEP = 0.5  # 호출 간격(초) — 분당 요청 제한 회피용 보수값
log = logging.getLogger(__name__)


def _get(endpoint: str, params: dict) -> requests.Response:
    for attempt in range(3):
        try:
            time.sleep(SLEEP)
            r = requests.get(f"{BASE}/{endpoint}", params={"crtfc_key": os.environ["DART_API_KEY"], **params},
                             timeout=30)
            r.raise_for_status()
            return r
        except requests.RequestException as e:  # 키가 URL에 있으므로 예외 메시지는 남기지 않고 유형만 기록
            log.warning("%s 재시도 %d: %s", endpoint, attempt + 1, type(e).__name__)
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"{endpoint} 3회 실패")


def corp_codes(raw_dir: Path) -> pd.DataFrame:
    """상장사 stock_code → corp_code 매핑."""
    path = raw_dir / "corpCode.xml"
    if not path.exists():
        raw_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(io.BytesIO(_get("corpCode.xml", {}).content)) as z:
            path.write_bytes(z.read("CORPCODE.xml"))
    rows = [{c.tag: (c.text or "").strip() for c in el} for el in ElementTree.parse(path).getroot()]
    df = pd.DataFrame(rows)
    return df[df["stock_code"] != ""][["corp_code", "corp_name", "stock_code"]]


def filing_list(corp_code: str, bgn: str, end: str, raw_dir: Path) -> pd.DataFrame:
    """기간 내 공시 목록(전 페이지). bgn/end = YYYYMMDD."""
    out, page = [], 1
    while True:
        path = raw_dir / "list" / f"{corp_code}_{bgn}_{end}_p{page}.json"
        if path.exists():
            j = json.loads(path.read_text(encoding="utf-8"))
        else:
            j = _get("list.json", {"corp_code": corp_code, "bgn_de": bgn, "end_de": end,
                                   "page_no": page, "page_count": 100}).json()
            if j.get("status") not in ("000", "013"):  # 013 = 조회 데이터 없음
                raise RuntimeError(f"{corp_code} list status={j.get('status')} {j.get('message')}")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(j, ensure_ascii=False), encoding="utf-8")
        out += j.get("list", [])
        if page >= int(j.get("total_page", 1) or 1):
            return pd.DataFrame(out)
        page += 1


def document_text(rcept_no: str, raw_dir: Path, max_chars: int) -> str:
    """공시 원문(zip 내 XML)을 저장하고 태그를 제거한 텍스트 앞부분 반환."""
    path = raw_dir / "doc" / f"{rcept_no}.zip"
    if not path.exists():
        r = _get("document.xml", {"rcept_no": rcept_no})
        if not r.content.startswith(b"PK"):  # 오류 시 zip 대신 XML 상태 메시지가 옴
            raise RuntimeError(f"{rcept_no} document 응답 오류: {r.content[:200]!r}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(r.content)
    texts = []
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            raw = z.read(name).decode("utf-8", errors="replace")
            # DART 원문은 규격에 맞지 않는 XML이 많아 파서 대신 태그만 제거
            texts.append(html.unescape(re.sub(r"<[^>]+>", " ", raw)))
    return " ".join(" ".join(texts).split())[:max_chars]
