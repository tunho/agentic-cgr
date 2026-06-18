"""
base.py — CGR 패턴의 핵심 자료구조와 인터페이스.

CGR(Confidence-Gated Reflection)은 '추론 백엔드(Reasoner)'와 '제어 루프(pattern)'를
분리한 구조입니다. Reasoner는 Mock(시뮬레이션)이든 실제 LLM이든 동일한 인터페이스만
구현하면 패턴에 그대로 끼울 수 있습니다.
"""

from dataclasses import dataclass, field
from typing import Any, List, Optional


@dataclass
class Attempt:
    """한 번의 풀이 시도 결과."""
    answer: Any                      # 모델이 내놓은 답
    confidence: float                # 모델이 스스로 추정한 신뢰도 (0.0 ~ 1.0)
    critique: Optional[str] = None   # 모델의 자기 비평(다음 reflection의 입력이 됨)
    iteration: int = 0               # 0 = 첫 풀이, 1,2,... = reflection 횟수


@dataclass
class CGRResult:
    """CGR 루프 전체 실행 결과."""
    final_answer: Any
    final_confidence: float
    attempts: List[Attempt] = field(default_factory=list)
    stopped_reason: str = ""         # "confident" | "budget_exhausted" | "fixed"

    @property
    def num_iterations(self) -> int:
        """총 몇 번의 풀이(pass)를 수행했는지 = 연산 비용의 척도."""
        return len(self.attempts)


class Reasoner:
    """
    추론 백엔드 인터페이스.

    solve() 하나만 구현하면 됩니다. prior가 None이면 '첫 풀이',
    prior가 주어지면 '이전 시도를 개선하는 reflection 풀이'입니다.
    """

    def solve(self, task: Any, prior: Optional[Attempt] = None) -> Attempt:
        raise NotImplementedError
