"""
mock_reasoner.py — API 키 없이 즉시 실행 가능한 '시뮬레이션 추론기'.

이 Mock은 실제 LLM 에이전트의 두 가지 현실적 성질을 모델링합니다.

  1) 난이도에 따른 정확도 + reflection으로 개선:
     난이도가 높을수록 첫 풀이 정답 확률이 낮지만, reflection을 거칠수록
     정답 확률이 올라갑니다(체감 효과 = 점점 줄어드는 개선폭).

  2) 보정되지 않은(miscalibrated) 자기 신뢰도:
     신뢰도는 정답 여부와 상관은 있지만 노이즈가 있습니다. 그래서 게이트는
     '틀렸는데 확신함' / '맞았는데 불안함' 같은 불완전한 신호를 다뤄야 합니다.

모든 무작위성은 (seed, task.id, iteration)으로 결정론적으로 고정됩니다.
따라서 어떤 전략(single-shot / fixed / CGR)으로 호출하든 '같은 문제의 같은
시도'는 항상 같은 결과를 내므로, 전략 간 비교가 공정하고 재현 가능합니다.
"""

import random
from dataclasses import dataclass

from .base import Attempt, Reasoner


@dataclass
class Task:
    id: int
    difficulty: float   # 0.0(쉬움) ~ 1.0(어려움)
    answer: int         # 정답 (평가용으로만 사용)


class MockReasoner(Reasoner):
    def __init__(
        self,
        seed: int = 7,
        base_skill: float = 0.92,
        difficulty_slope: float = 0.75,
        reflection_gain: float = 0.20,
        max_probe: int = 12,
    ):
        self.seed = seed
        self.base_skill = base_skill
        self.difficulty_slope = difficulty_slope
        self.reflection_gain = reflection_gain
        self.max_probe = max_probe
        self._solved_at_cache = {}

    def _p_correct(self, difficulty: float, iteration: int) -> float:
        """해당 난이도/시도에서의 정답 확률.
        쉬운 문제는 첫 시도에 거의 풀리고, 어려운 문제는 reflection을 거쳐야 풀린다."""
        p = (
            self.base_skill
            - self.difficulty_slope * difficulty
            + self.reflection_gain * iteration
        )
        return max(0.02, min(0.98, p))

    def _solved_at(self, task: Task):
        """이 문제가 '처음으로 풀리는' 시도 번호. 한 번 풀리면 이후엔 계속 정답.
        budget 안에서 못 풀면 None."""
        if task.id in self._solved_at_cache:
            return self._solved_at_cache[task.id]

        solved = None
        for k in range(self.max_probe):
            draw = random.Random(f"{self.seed}-correct-{task.id}-{k}").random()
            if draw < self._p_correct(task.difficulty, k):
                solved = k
                break
        self._solved_at_cache[task.id] = solved
        return solved

    def solve(self, task: Task, prior: Attempt = None) -> Attempt:
        iteration = 0 if prior is None else prior.iteration + 1
        solved_at = self._solved_at(task)
        correct = solved_at is not None and iteration >= solved_at

        crng = random.Random(f"{self.seed}-conf-{task.id}-{iteration}")
        if correct:
            answer = task.answer
            # 맞았을 때: 잘 보정된 높은 신뢰도 (대부분 임계값 0.8 위) → 보통 여기서 멈춤
            confidence = self._clip(crng.gauss(0.88, 0.05))
            critique = "검증 통과: 중간 단계들이 서로 일관됩니다."
        else:
            # 틀렸을 때: 대체로 낮은 신뢰도 (대부분 임계값 아래) → reflection 유발
            #   단, 가끔 과신(false confidence)이 발생해 잘못 멈추기도 함 → 패턴의 trade-off
            answer = task.answer + crng.choice([-3, -2, -1, 1, 2, 3])
            confidence = self._clip(crng.gauss(0.55, 0.12))
            critique = "중간 단계 중 하나에서 오류 가능성이 감지됩니다."

        return Attempt(answer, confidence, critique, iteration)

    @staticmethod
    def _clip(x: float) -> float:
        return max(0.0, min(1.0, x))
