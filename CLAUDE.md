# CLAUDE.md — llm-trading (캡스톤, 마감 2026-12-23)

한국 공시·뉴스를 LLM이 자율 판단해 종목·매수 추천하는 에이전트. (2026-11-30 방향 전환: 컷오프 누수 연구는 제외)
원문 명세 `docs/spec.md`는 전환 이전 버전 — 누수 관련 부분(RQ2·RQ3, §6)은 무시.
환경: `.venv` (Python 3.11) — EEG 환경과 분리. LLM은 Ollama(qwen2.5:7b-instruct), PyTorch 설치 금지(필요 시 먼저 질문).

## 절대 규칙
1. **실거래 금지.** KIS는 모의투자 base URL만. 실전 도메인 설정 시 즉시 예외. 주문은 `--confirm` 없이는 실행 안 됨.
2. **비밀값은 `.env`만.** 로그·출력·커밋에 키 노출 금지(마스킹). 키 값을 사용자에게 다시 출력하지 않음.
3. **날조 금지.** API 실패·결측·수집 불가는 로그와 보고서에 그대로. 수치 추정으로 채우지 않음.
4. **미확인 사실 금지.** 라이브러리 API, 세율·수수료, 컷오프 날짜, KIS 사양은 공식 문서/실호출로 확인. 못 하면 config에 `TODO` + 사용자에게 알림.
5. **Look-ahead bias 0.** 아래 시점 규칙을 모든 결합에 강제, `tests/test_pit.py`로 검증.
6. **Phase 끝마다 멈추고 보고 → 승인 후 다음 Phase.**

## 시점 규칙 (Point-in-Time)
- 결정 시각: 거래일 t 15:30 이후. 입력은 `발행·접수 시각 ≤ t 15:30`만.
- 체결: t+1 시가. 수익률도 t+1 시가 기준.
- 15:30 이후·휴장일 정보는 다음 결정 시점으로 이월.
- 입력 창: 최근 N거래일(기본 3, config) + 최대 토큰 제한.

## 디렉터리 규약
- `configs/base.yaml` 공통 설정, `configs/experiments/*.yaml` 조건별
- `src/trading/{data,features,llm,strategies,backtest,live,analysis}` 라이브러리 코드
- `scripts/` 실행 진입점, `tests/` pytest
- `data/raw` 원천 응답 그대로(수정 금지) → `data/interim` → `data/processed`(parquet)
- `cache/` LLM 응답 캐시 (키: 모델 태그, 프롬프트 버전, 입력 해시)
- `results/<run_id>/` config 사본·git 해시·라이브러리 버전 포함, `logs/` 실행 로그
- 긴 수집·실험: 백그라운드 + 로그 + 체크포인트(재개 가능)

## 작업 방식
- 작은 단위 커밋, 한국어 메시지(무엇을/왜)
- 애매한 설계(기간, 유니버스, 비용, 뉴스 소스)는 선택지·트레이드오프 제시 후 사용자 결정
