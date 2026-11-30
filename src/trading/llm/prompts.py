"""프롬프트 템플릿. 내용을 바꾸면 VERSION을 올린다(캐시 키에 포함)."""

VERSION = "v1"

SYSTEM = (
    "너는 한국 주식 애널리스트다. 주어진 기업 공시와 최근 주가 정보만 근거로 "
    "다음 거래일 매매 판단을 내린다. 주어지지 않은 정보를 지어내지 않는다. "
    'JSON 하나만 출력한다: {"action": "BUY|SELL|HOLD", "confidence": 0~1 숫자, "reason": "한두 문장"}'
)


def user_prompt(name: str, code: str, date: str, ret_5d: float, items: list[dict]) -> str:
    lines = [f"종목: {name} ({code})", f"기준일: {date} 장 마감 후", f"최근 5거래일 수익률: {ret_5d:+.2%}", "", "최근 공시:"]
    for k, it in enumerate(items, 1):
        lines.append(f"[{k}] {it['date']} {it['title']}")
        if it.get("body"):
            lines.append(f"    내용 발췌: {it['body']}")
    lines += ["", "내일 시가에 이 종목을 매수(BUY), 보유 중이면 매도(SELL), 아니면 유지(HOLD) 중 무엇을 할지 JSON으로 답하라."]
    return "\n".join(lines)
