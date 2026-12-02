"""통계 비교·패턴 도출 테스트 (합성 데이터 사용)."""

import pandas as pd

from synthetic import make_posts
from threads_booster.features import add_features
from threads_booster.loader import label_viral, standardize_columns, parse_count, NUMERIC_COLUMNS
from threads_booster.stats import compare_groups, derive_patterns, follower_check


def _prepared(n_viral=14, n_normal=26):
    df = standardize_columns(make_posts(n_viral, n_normal))
    for col in NUMERIC_COLUMNS:
        if col not in df:
            df[col] = float("nan")
        df[col] = df[col].map(parse_count)
    df["text"] = df["text"].astype(str)
    return add_features(label_viral(df))


def test_planted_patterns_are_found():
    comp = compare_groups(_prepared())
    by = comp.set_index("feature")
    # 합성 데이터에 심어 둔 패턴: 확산글은 목록형·숫자 훅·마무리 질문, 첫 줄은 더 짧음
    assert by.loc["has_list", "effect"] > 0.5
    assert by.loc["hook_has_number", "effect"] > 0.5
    assert by.loc["ends_with_question", "effect"] > 0.5
    assert by.loc["first_line_len", "effect"] < -0.5
    assert by.loc["has_list", "verdict"] == "유의(보정 후)"
    # BH 보정 q값은 원래 p값보다 작을 수 없음
    valid = comp.dropna(subset=["p_value"])
    assert (valid["q_value"] >= valid["p_value"] - 1e-12).all()


def test_small_sample_skips_tests():
    comp = compare_groups(_prepared(n_viral=2, n_normal=10))
    assert comp.attrs["can_test"] is False
    assert (comp["verdict"] == "검정 생략(표본 부족)").all()
    assert derive_patterns(comp) == []          # 검정 못 하면 패턴도 만들지 않음


def test_derive_patterns_fields():
    patterns = derive_patterns(compare_groups(_prepared()))
    assert patterns, "패턴이 하나 이상 나와야 함"
    p = next(x for x in patterns if x["feature"] == "has_list")
    assert p["direction"] == 1 and p["strength"] == "강함" and p["cutoff"] == 0.5
    q = next(x for x in patterns if x["feature"] == "first_line_len")
    assert q["direction"] == -1
    assert q["normal_value"] > q["cutoff"] > q["viral_value"]   # 중간점 기준


def test_follower_check():
    df = _prepared()
    res = follower_check(df)
    assert res is not None and res["warn"] is False   # 합성 데이터는 팔로워 분포가 같음
    df.loc[df["is_viral"] == True, "followers"] *= 10  # noqa: E712
    assert follower_check(df)["warn"] is True
