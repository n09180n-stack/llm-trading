"""Ollama 호출 + 스키마 검증 + 응답 캐시.

캐시 키 = sha256(모델 태그, 프롬프트 버전, 옵션, 입력). 원문 응답을 cache/llm/<key>.json에 저장해 재실행 시 재사용.
검증 실패 시 최대 max_retries회 재요청, 그래도 실패면 HOLD(parse_failed=True)로 반환해 실패율을 집계할 수 있게 한다.
"""
import hashlib
import json
from pathlib import Path

import ollama
from pydantic import ValidationError

from trading.llm import prompts
from trading.llm.schema import Decision


class LLMClient:
    def __init__(self, cfg: dict, cache_dir: Path):
        self.model = cfg["model_tag"]
        self.options = {"temperature": cfg["temperature"], "seed": cfg["seed"], "num_ctx": cfg["num_ctx"]}
        self.max_retries = cfg["max_retries"]
        self.cache_dir = cache_dir / "llm"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.client = ollama.Client(host=cfg["host"])

    def _raw(self, user: str, attempt: int) -> str:
        key = hashlib.sha256(json.dumps([self.model, prompts.VERSION, self.options, prompts.SYSTEM, user, attempt],
                                        ensure_ascii=False).encode()).hexdigest()
        path = self.cache_dir / f"{key}.json"
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))["response"]
        opts = {**self.options, "seed": self.options["seed"] + attempt}  # 재시도는 시드만 바꿔 결정적으로 다른 응답
        r = self.client.chat(model=self.model, format="json", options=opts,
                             messages=[{"role": "system", "content": prompts.SYSTEM}, {"role": "user", "content": user}])
        text = r.message.content
        path.write_text(json.dumps({"model": self.model, "prompt_version": prompts.VERSION, "user": user,
                                    "response": text}, ensure_ascii=False), encoding="utf-8")
        return text

    def decide(self, user: str) -> tuple[Decision, dict]:
        """(결정, 메타{attempts, parse_failed, raw})"""
        raw = ""
        for attempt in range(self.max_retries + 1):
            raw = self._raw(user, attempt)
            try:
                return Decision.model_validate_json(raw), {"attempts": attempt + 1, "parse_failed": False, "raw": raw}
            except ValidationError:
                continue
        return Decision(action="HOLD", confidence=0.0, reason="응답 검증 실패"), \
            {"attempts": self.max_retries + 1, "parse_failed": True, "raw": raw}
