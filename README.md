# LLM 공시 기반 주식 추천 에이전트 (캡스톤)

로컬 LLM(qwen2.5:7b-instruct, Ollama)이 DART 공시를 읽고 KOSPI 대형주에 대해 BUY/SELL/HOLD를 판단하는 에이전트와, 그 판단을 검증하는 백테스트 엔진.

## 진행 현황
| 단계 | 상태 |
|---|---|
| 0. 환경 (Python 3.11, Ollama, Q4_K_M 7B) | 완료 |
| 1. 데이터: KOSPI 시총 상위 30종목(2025-01-02 기준) 주가 463거래일, DART 공시 목록 13,617건, 주요 공시 본문 2,365건 | 완료 (본문 11건은 DART 원문 없음) |
| 2. LLM 에이전트 + 백테스트 엔진, 테스트 9개, 3종목×1개월 E2E | 완료 |
| 남은 일 | 감성사전·무작위 베이스라인, 30종목×전체기간 실행, 뉴스 추가, 웹 화면, 보고서 |

## 구조
```
configs/base.yaml          설정(비용·시점 규칙·LLM 옵션). 미확인 값은 TODO
scripts/                   check_env, collect_prices, collect_dart, run_backtest
src/trading/data/          유니버스(marcap)·주가(FinanceDataReader)·DART 수집
src/trading/features/      시점 규칙 결합(pit_join)
src/trading/llm/           프롬프트·JSON 스키마·캐시 클라이언트
src/trading/strategies/    LLM 에이전트
src/trading/backtest/      엔진·지표
tests/                     엔진 손계산, 미래정보 혼입(look-ahead) 테스트
results/<run_id>/          실행별 설정·결정·체결·지표
```

## 핵심 규칙
- **시점 규칙:** t일 장 마감 후 결정 → t+1 시가 체결. DART 접수일은 날짜만 있어 접수일 *다음* 거래일부터 사용.
- **비용:** 수수료 0.0140527%(한국투자 뱅키스), 매도세 2025년 0.15%·2026년 0.20%, 슬리피지 5bp.
- 비밀값은 `.env`(커밋 제외), 원본 데이터·LLM 캐시도 커밋 제외.

## 실행
```bash
py -3.11 -m venv .venv && .venv/Scripts/pip install -r requirements.lock.txt
cp .env.example .env        # DART_API_KEY 등 입력
ollama pull qwen2.5:7b-instruct
python scripts/check_env.py
python scripts/collect_prices.py && python scripts/collect_dart.py
python scripts/run_backtest.py
pytest
```

## 첫 E2E 결과 (3종목 × 2025년 2월, 참고용)
LLM 호출 23회, JSON 파싱 실패 0. LLM −3.70% / 동일비중 보유 −0.29% / KOSPI +4.73%. 기간이 짧아 성과 판단용 아님.
알려진 문제: confidence가 대부분 0.7로 고정.

`docs/spec.md`는 방향 전환 이전 명세로, 지식 컷오프 누수 연구 부분은 현재 범위에서 제외됨.

## 최종 산출물
- 한 페이지 요약 보고서: `reports/LLM_trading_one_page_summary.docx`
- 최종 발표 PPT(Intro·Methods·Results·Conclusion): `reports/LLM_trading_final.pptx`
- 생성 스크립트: `reports/build_deliverables.py` (`results/20261130_155746` 수치를 읽어 생성, python-pptx·python-docx 필요)
