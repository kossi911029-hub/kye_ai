"""본문 특징 추출 테스트."""

from threads_booster.features import FEATURES, extract_features


def test_all_features_present():
    feats = extract_features("안녕하세요")
    assert set(feats) == {f.key for f in FEATURES}


def test_list_hook_question_post():
    text = "3년 동안 배운 것\n\n1. 기록하기\n2. 거절하기\n\n여러분은 어떤가요?"
    f = extract_features(text)
    assert f["first_line_len"] == len("3년 동안 배운 것")
    assert f["line_count"] == 4
    assert f["blank_line_count"] == 2
    assert f["hook_has_number"] == 1
    assert f["has_list"] == 1
    assert f["ends_with_question"] == 1
    assert f["uses_you"] == 1
    assert f["has_specific_number"] == 1   # "3년"
    assert f["hook_is_question"] == 0


def test_plain_post():
    text = "오늘은 그냥 평범한 하루였다. 별일 없었다."
    f = extract_features(text)
    assert f["has_list"] == 0
    assert f["ends_with_question"] == 0    # 한 줄짜리는 마무리 질문으로 보지 않음
    assert f["polite_ratio"] == 0
    assert f["has_link"] == 0


def test_polite_ratio_and_misc():
    text = "저는 이렇게 했어요.\n하지만 결과는 달랐습니다.\n그래서 다시 했다.\nhttps://example.com #성장 #습관"
    f = extract_features(text)
    assert abs(f["polite_ratio"] - 2 / 3) < 1e-9
    assert f["uses_i"] == 1
    assert f["has_contrast"] == 1
    assert f["has_link"] == 1
    assert f["hashtag_count"] == 2


def test_empty_text():
    f = extract_features("")
    assert f["char_count"] == 0 and f["line_count"] == 0
