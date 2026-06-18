"""
demo.py — CGR 패턴의 효과를 수치로 보여주는 벤치마크.

세 전략을 동일한 문제 집합에서 비교합니다.
  (1) Single-shot           : reflection 없음 (1 pass)
  (2) Fixed Reflection      : 신뢰도 무시, 항상 3 pass
  (3) CGR (제안)            : 신뢰도 게이팅, 적응적으로 1~3 pass

측정 지표:
  - Accuracy   : 정답률
  - Avg passes : 문제당 평균 풀이 횟수 = 연산 비용

핵심 가설:
  CGR은 Fixed Reflection과 비슷한 정확도를 '훨씬 적은 평균 연산'으로 달성한다.
  (쉬운 문제엔 1 pass, 어려운 문제엔 더 많은 pass를 적응적으로 배분)

실행:  python demo.py
"""

import random

from cgr import (
    ConfidenceGatedReflection,
    FixedReflection,
    MockReasoner,
    Task,
)


def make_tasks(n=400, seed=42):
    rng = random.Random(seed)
    tasks = []
    for i in range(n):
        difficulty = rng.random()           # 0~1 균등 분포
        answer = rng.randint(10, 99)
        tasks.append(Task(id=i, difficulty=difficulty, answer=answer))
    return tasks


def evaluate(strategy, tasks):
    correct = 0
    total_passes = 0
    # 난이도 구간별 평균 pass 수 추적 (적응성 확인용)
    buckets = {"쉬움(0.0-0.33)": [], "보통(0.33-0.66)": [], "어려움(0.66-1.0)": []}

    for t in tasks:
        result = strategy.run(t)
        if result.final_answer == t.answer:
            correct += 1
        total_passes += result.num_iterations

        if t.difficulty < 0.33:
            buckets["쉬움(0.0-0.33)"].append(result.num_iterations)
        elif t.difficulty < 0.66:
            buckets["보통(0.33-0.66)"].append(result.num_iterations)
        else:
            buckets["어려움(0.66-1.0)"].append(result.num_iterations)

    accuracy = correct / len(tasks)
    avg_passes = total_passes / len(tasks)
    bucket_avg = {
        k: (sum(v) / len(v) if v else 0.0) for k, v in buckets.items()
    }
    return accuracy, avg_passes, bucket_avg


def main():
    tasks = make_tasks()

    # 전략마다 동일 seed의 reasoner 사용 (무작위성은 (task,iteration)에 고정되어
    # 있으므로 호출 순서와 무관하게 공정 비교됨)
    strategies = {
        "Single-shot (no reflection)": FixedReflection(MockReasoner(seed=7), iterations=1),
        "Fixed Reflection (always 3x)": FixedReflection(MockReasoner(seed=7), iterations=3),
        "CGR — Confidence-Gated (ours)": ConfidenceGatedReflection(
            MockReasoner(seed=7), confidence_threshold=0.8, max_iterations=3
        ),
    }

    print("=" * 70)
    print(f"  Agentic Pattern Benchmark   (n = {len(tasks)} tasks)")
    print("=" * 70)
    print(f"{'Strategy':<34}{'Accuracy':>10}{'Avg passes':>12}{'Cost vs 3x':>14}")
    print("-" * 70)

    results = {}
    fixed_cost = None
    for name, strat in strategies.items():
        acc, passes, buckets = evaluate(strat, tasks)
        results[name] = (acc, passes, buckets)
        if "Fixed" in name:
            fixed_cost = passes

    for name, (acc, passes, _) in results.items():
        saving = f"{passes / fixed_cost * 100:>5.0f}%" if fixed_cost else "  -  "
        print(f"{name:<34}{acc * 100:>9.1f}%{passes:>12.2f}{saving:>14}")

    print("=" * 70)

    # CGR의 적응성: 난이도 구간별 평균 pass 수
    cgr_name = "CGR — Confidence-Gated (ours)"
    _, _, cgr_buckets = results[cgr_name]
    print("\n[CGR의 적응성] 난이도 구간별 평균 풀이 횟수")
    print("-" * 70)
    for bucket, avg in cgr_buckets.items():
        bar = "█" * int(avg * 14)
        print(f"  {bucket:<18} {avg:>5.2f} passes  {bar}")

    print("\n해석:")
    cgr_acc, cgr_pass, _ = results[cgr_name]
    fix_acc, fix_pass, _ = results["Fixed Reflection (always 3x)"]
    single_acc, single_pass, _ = results["Single-shot (no reflection)"]
    print(
        f"  • CGR 정확도 {cgr_acc*100:.1f}% vs 고정 3회 {fix_acc*100:.1f}% "
        f"→ 정확도는 거의 동일"
    )
    print(
        f"  • CGR 평균 {cgr_pass:.2f} pass vs 고정 3회 {fix_pass:.2f} pass "
        f"→ 연산 약 {(1 - cgr_pass/fix_pass)*100:.0f}% 절감"
    )
    print(
        f"  • 단일 풀이({single_acc*100:.1f}%)보다는 정확도 향상, "
        f"고정 3회보다는 비용 절감 → 둘의 장점을 절충"
    )
    print("  • 위 막대그래프: 쉬운 문제엔 적은 pass, 어려운 문제엔 더 많은 pass를 자동 배분")


if __name__ == "__main__":
    main()
