# Confidence-Gated Reflection (CGR)
### 신뢰도 게이팅 기반 적응형 자기교정 — 새로운 Agentic Design Pattern 제안 및 구현

> 한 줄 요약: 에이전트가 매 시도마다 **스스로 신뢰도를 추정**하고, 신뢰도가 임계값보다
> 낮을 때만 reflection을 수행하여 **문제 난이도에 비례해 연산을 적응적으로 배분**하는 메타 제어 패턴.

---

## 1. 문제 정의 (Motivation)

기존 자기교정 패턴인 **Reflection / Self-Refine**은 보통 *고정된 횟수*로 반복하거나,
단순한 종료 조건(예: "더 고칠 게 없을 때까지")만 사용합니다. 이 방식에는 두 가지 비효율이 있습니다.

- **쉬운 문제에 대한 낭비:** 첫 풀이에 이미 정답인데도 정해진 횟수만큼 reflection을 반복 → 불필요한 연산/비용/지연.
- **어려운 문제에 대한 부족:** 고정 횟수가 부족하면 충분히 교정하지 못하고 종료.

즉, "모든 문제에 같은 양의 reflection"을 쓰는 것이 근본적인 한계입니다.
실제로는 **문제 난이도에 따라 reflection 예산을 다르게 배분**해야 합니다.

## 2. 제안 패턴: Confidence-Gated Reflection (CGR)

CGR은 reflection 루프에 **신뢰도 게이트(confidence gate)** 와 **예산(budget)** 을 결합합니다.

매 풀이 후 모델은 답과 함께 0~1 범위의 **자기 신뢰도**를 산출합니다. 게이트는 이 값을 보고:

- 신뢰도 ≥ 임계값 → **종료** (이미 확신함, reflection 불필요)
- 반복 횟수 ≥ 예산 → **종료** (안전장치)
- 그 외 → **reflection 수행** 후 다시 게이트로

이로써 reflection 비용이 난이도에 적응합니다: 쉬운 문제는 1회로 끝나고, 불확실한 문제는
확신이 설 때까지(또는 예산이 다할 때까지) 계속 개선됩니다.

### 제어 흐름

```mermaid
flowchart TD
    A[SOLVE: 답 + 자기 신뢰도 생성] --> G{GATE}
    G -- "confidence ≥ threshold" --> S1[STOP: 확신함]
    G -- "iteration ≥ budget" --> S2[STOP: 예산 소진]
    G -- "그 외" --> R[REFLECT: 직전 답+자기비평으로 개선]
    R --> G
```

```
SOLVE ──► GATE ──(확신)──────────► STOP
            │
            ├──(예산 소진)────────► STOP
            │
            └──(불확실)──► REFLECT ──┐
                            ▲        │
                            └────────┘
```

## 3. 기존 패턴과의 차이 (Novelty)

CGR은 무(無)에서 나온 것이 아니라, Reflection 계열을 확장한 **메타 제어 패턴**입니다.
핵심 기여는 *"언제, 얼마나 reflection 할지를 모델의 자기 신뢰도로 동적으로 결정"* 하는 데 있습니다.

| 패턴 | Reflection 횟수 결정 방식 | 난이도 적응 | 종료 신호 |
|------|--------------------------|:----------:|----------|
| ReAct | 해당 없음(행동-관찰 루프) | ✗ | 작업 완료 |
| Reflection / Self-Refine | 고정 횟수 또는 "변화 없음" | ✗ (또는 약함) | 고정/수렴 |
| Plan-and-Execute | 계획 단계 수에 종속 | ✗ | 계획 소진 |
| **CGR (제안)** | **자기 신뢰도 ≥ 임계값** | **✓ (명시적)** | **신뢰도 게이트 + 예산** |

차별점 요약:
- **자기 신뢰도를 1급 제어 신호로 사용** — 단순 "변화 없음"이 아니라 정량적 confidence로 게이팅.
- **명시적 예산(budget)** 으로 최악의 경우 연산을 상한.
- 결과적으로 **연산을 난이도에 비례 배분**하는 적응적 동작.

## 4. 코드 구조

```
agentic-cgr/
├── cgr/
│   ├── base.py               # Attempt, CGRResult, Reasoner 인터페이스
│   ├── pattern.py            # ★ CGR 제어 루프 (핵심 기여) + FixedReflection(비교용)
│   ├── mock_reasoner.py      # API 키 불필요한 시뮬레이션 추론기 (재현 가능)
│   └── anthropic_reasoner.py # (선택) 실제 LLM 백엔드 어댑터
├── demo.py                   # 세 전략 벤치마크 (single-shot / fixed / CGR)
├── requirements.txt          # 핵심: 외부 의존성 없음 (표준 라이브러리만)
└── requirements-llm.txt      # (선택) 실제 LLM용: anthropic
```

설계 포인트: **추론 백엔드(Reasoner)와 제어 루프(pattern)를 분리**했습니다.
`Reasoner`의 `solve()`만 구현하면 Mock이든 실제 LLM이든 동일한 패턴에 그대로 끼울 수 있습니다.

## 5. 실행 방법

### 핵심 데모 (외부 라이브러리 불필요, 즉시 실행)

```bash
cd agentic-cgr
python demo.py
```

### (선택) 실제 LLM로 실행

```bash
pip install -r requirements-llm.txt
export ANTHROPIC_API_KEY=sk-...        # Windows: set ANTHROPIC_API_KEY=...
```

```python
from cgr.pattern import ConfidenceGatedReflection
from cgr.anthropic_reasoner import AnthropicReasoner

agent = ConfidenceGatedReflection(
    AnthropicReasoner(model="claude-sonnet-4-6"),
    confidence_threshold=0.8,
    max_iterations=4,
)
result = agent.run("어떤 수에 7을 곱하고 5를 더했더니 54가 되었다. 그 수는?")
print(result.final_answer, result.final_confidence, result.num_iterations)
```

## 6. 실험 결과 (demo.py 출력)

400개 문제(난이도 0~1 균등 분포)에서 세 전략 비교:

| 전략 | 정확도 | 평균 pass | 고정3회 대비 비용 |
|------|:------:|:---------:|:----------------:|
| Single-shot (reflection 없음) | 51.2% | 1.00 | 33% |
| Fixed Reflection (항상 3회) | 96.8% | 3.00 | 100% |
| **CGR (제안)** | **95.5%** | **1.67** | **56%** |

**CGR의 적응성** — 난이도 구간별 평균 풀이 횟수:

| 난이도 | 평균 pass |
|--------|:---------:|
| 쉬움 (0.0–0.33) | 1.27 |
| 보통 (0.33–0.66) | 1.76 |
| 어려움 (0.66–1.0) | 1.95 |

해석:
- CGR은 고정 3회 reflection과 **거의 같은 정확도(95.5% vs 96.8%)** 를 **약 44% 적은 연산**으로 달성.
- 난이도가 올라갈수록 평균 pass가 자동으로 증가 → **연산을 난이도에 비례해 배분**함을 확인.
- 정확도가 고정 3회보다 1.3%p 낮은 것은, 드물게 발생하는 *과신(false confidence)* 으로 인한 조기 종료 때문 — 패턴의 본질적 trade-off이며, 임계값을 높이면 정확도↑·비용↑로 조절 가능.

> 참고: 위 결과는 LLM 에이전트의 동작(난이도별 정답률, 보정되지 않은 신뢰도)을 모사한
> 결정론적 시뮬레이션 기반입니다. 무작위성이 (문제, 시도) 단위로 고정되어 전략 간 비교가
> 공정하며 `python demo.py`로 항상 동일하게 재현됩니다.

## 7. 언제 쓰면 좋은가 / 한계

**적합한 상황**
- LLM 호출 비용/지연이 중요하고, 문제 난이도가 섞여 있는 워크로드.
- 모델이 비교적 쓸 만한 자기 신뢰도 신호를 낼 수 있는 작업(수학/코딩/추론 등).

**한계**
- 신뢰도 보정이 매우 나쁘면(항상 과신) 게이트가 오작동 → 임계값 보정 또는 외부 검증기 결합 필요.
- 임계값/예산은 도메인별 튜닝이 필요한 하이퍼파라미터.

**확장 아이디어**
- 자기 신뢰도 대신 외부 검증기(테스트 실행, 도구 호출 결과)를 게이트 신호로 사용.
- 임계값을 난이도 추정치에 따라 동적으로 조정.
