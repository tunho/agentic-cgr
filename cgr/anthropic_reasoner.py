"""
anthropic_reasoner.py — (선택) 실제 LLM 백엔드.

CGR 패턴이 Mock뿐 아니라 진짜 LLM에도 그대로 동작함을 보이기 위한 어댑터입니다.
기본 데모(demo.py)는 이 파일 없이도 돌아갑니다. 실제 LLM로 돌려보고 싶을 때만 사용하세요.

준비물:
    pip install anthropic
    export ANTHROPIC_API_KEY=sk-...    (Windows: set ANTHROPIC_API_KEY=...)

모델에게 (1) 답, (2) 0~1 자기 신뢰도, (3) 짧은 자기비평을 JSON으로 요구합니다.
게이트는 이 JSON의 confidence 값을 읽어 reflection 여부를 결정합니다.
reflection 시에는 직전 답과 비평을 다시 입력으로 넣습니다.
"""

import json
import re
from typing import Any

from .base import Attempt, Reasoner


class AnthropicReasoner(Reasoner):
    def __init__(self, model: str = "claude-sonnet-4-6"):
        from anthropic import Anthropic  # 지연 import (미설치 환경에서도 다른 코드 동작)

        self.client = Anthropic()  # ANTHROPIC_API_KEY 환경변수를 자동으로 읽음
        self.model = model

    def solve(self, task: Any, prior: Attempt = None) -> Attempt:
        if prior is None:
            user = (
                f"다음 문제를 풀어라.\n\n문제: {task}\n\n"
                "반드시 JSON만 출력하라: "
                '{"answer": <답>, "confidence": <0~1 사이 자기 신뢰도>, '
                '"critique": "<짧은 자기검토>"}'
            )
        else:
            user = (
                f"문제: {task}\n\n"
                f"너의 이전 답: {prior.answer}\n"
                f"너의 이전 자기비평: {prior.critique}\n\n"
                "다시 신중히 검토하고 필요하면 답을 개선하라. "
                "반드시 JSON만 출력하라: "
                '{"answer": <답>, "confidence": <0~1>, "critique": "<짧은 자기검토>"}'
            )

        msg = self.client.messages.create(
            model=self.model,
            max_tokens=1024,
            messages=[{"role": "user", "content": user}],
        )
        text = "".join(b.text for b in msg.content if b.type == "text")
        data = self._parse_json(text)

        iteration = 0 if prior is None else prior.iteration + 1
        return Attempt(
            answer=data.get("answer"),
            confidence=float(data.get("confidence", 0.5)),
            critique=str(data.get("critique", "")),
            iteration=iteration,
        )

    @staticmethod
    def _parse_json(text: str) -> dict:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            return {}
        try:
            return json.loads(match.group(0))
        except Exception:
            return {}
