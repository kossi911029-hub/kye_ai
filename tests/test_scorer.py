"""패턴 일치도 테스트."""

from test_stats import _prepared
from threads_booster.scorer import score_text
from threads_booster.stats import compare_groups, derive_patterns

PATTERNS = derive_patterns(compare_groups(_prepared()))


def test_matching_text_scores_higher():
    good = "5가지만 기억하세요\n\n1. 기록\n2. 운동\n3. 수면\n\n여러분은 뭘 더하고 싶나요?"
    bad = "오늘은 요즘 제가 생각하고 있는 것들에 대해서 길게 이야기를 좀 해보려고 합니다 그리고 다른 것도요."
    s_good, s_bad = score_text(good, PATTERNS), score_text(bad, PATTERNS)
    assert s_good["score"] > s_bad["score"]
    assert 0 <= s_bad["score"] <= 100
    failed = [c for c in s_bad["checks"] if not c["passed"]]
    assert failed and all(c["advice"] for c in failed)


def test_no_patterns_gives_none():
    assert score_text("아무 글", [])["score"] is None
