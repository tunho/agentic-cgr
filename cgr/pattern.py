"""
pattern.py — 이 프로젝트의 핵심 기여(Contribution).

Confidence-Gated Reflection (CGR)
=================================
자기교정(self-correction)을 '적응적'으로 만드는 메타 제어 패턴.

제어 루프:

    ┌─────────────┐
    │   SOLVE     │  답 + 자기추정 신뢰도(confidence) 생성
    └──────┬──────┘
           ▼
    ┌─────────────┐   confidence >= threshold  ─► STOP (확신함)
    │    GATE     │   iteration >= budget       ─► STOP (예산 소진)
    └──────┬──────┘   그 외                      ─► REFLECT
           ▼
    ┌─────────────┐
    │   REFLECT   │  직전 시도 + 자기비평을 입력으로 개선된 답 생성
    └──────┬──────┘
           └──────────────► (다시 GATE 로)

고정 횟수 Reflection(항상 N회 반복)과 달리, CGR은 reflection 비용을
'문제 난이도에 비례'해 사용합니다. 쉬운 문제는 1회로 멈추고, 불확실한
문제는 확신이 서거나 예산이 바닥날 때까지 계속 개선합니다.
"""

from typing import Any

from .base import Attempt, CGRResult, Reasoner


class ConfidenceGatedReflection:
    """신뢰도 게이팅 기반 적응형 자기교정 패턴."""

    def __init__(
        self,
        reasoner: Reasoner,
        confidence_threshold: float = 0.8,
        max_iterations: int = 4,
    ):
        self.reasoner = reasoner
        self.threshold = confidence_threshold
        self.max_iterations = max_iterations  # 안전장치: reflection 무한루프 방지

    def run(self, task: Any) -> CGRResult:
        attempts = []

        # 1) 첫 풀이
        attempt = self.reasoner.solve(task)
        attempt.iteration = 0
        attempts.append(attempt)

        while True:
            # 2) GATE: 멈출지 / 더 reflection 할지 결정
            if attempt.confidence >= self.threshold:
                return CGRResult(
                    attempt.answer, attempt.confidence, attempts, "confident"
                )
            if len(attempts) >= self.max_iterations:
                return CGRResult(
                    attempt.answer, attempt.confidence, attempts, "budget_exhausted"
                )

            # 3) REFLECT: 직전 시도를 개선
            attempt = self.reasoner.solve(task, prior=attempt)
            attempt.iteration = len(attempts)
            attempts.append(attempt)


class FixedReflection:
    """
    비교용 베이스라인: 신뢰도와 무관하게 '항상 정확히 N회' 반복.

    - iterations=1 이면 reflection 없는 단일 풀이(single-shot)
    - iterations=3 이면 전통적인 고정 횟수 reflection
    """

    def __init__(self, reasoner: Reasoner, iterations: int = 3):
        self.reasoner = reasoner
        self.iterations = iterations

    def run(self, task: Any) -> CGRResult:
        attempts = []
        attempt = self.reasoner.solve(task)
        attempt.iteration = 0
        attempts.append(attempt)

        while len(attempts) < self.iterations:
            attempt = self.reasoner.solve(task, prior=attempt)
            attempt.iteration = len(attempts)
            attempts.append(attempt)

        return CGRResult(attempt.answer, attempt.confidence, attempts, "fixed")
