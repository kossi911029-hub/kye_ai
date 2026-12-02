"""불러오기·결측 처리·확산글 판정 테스트."""

import hashlib

import numpy as np
import pandas as pd
import pytest

from threads_booster.loader import label_viral, load_posts, parse_count


@pytest.mark.parametrize("raw, expected", [
    ("1,234", 1234.0), ("1.2만", 12000.0), ("3.4K", 3400.0), ("2m", 2_000_000.0),
    ("15개", 15.0), (7, 7.0), ("0", 0.0),
])
def test_parse_count(raw, expected):
    assert parse_count(raw) == expected


@pytest.mark.parametrize("raw", ["", "-", None, "abc", float("nan")])
def test_parse_count_missing_is_nan_not_zero(raw):
    # 비어 있거나 해석 불가한 값은 0이 아니라 NaN이어야 함
    assert np.isnan(parse_count(raw))


def _write_csv(tmp_path, rows, name="posts.csv"):
    path = tmp_path / name
    pd.DataFrame(rows).to_csv(path, index=False, encoding="utf-8-sig")
    return path


def test_korean_headers_and_original_untouched(tmp_path):
    path = _write_csv(tmp_path, [
        {"본문": "글1", "리포스트": "8", "공유": "2", "조회수": "1.1만"},
        {"본문": "글2", "리포스트": "1", "공유": "", "조회수": "300"},
    ])
    before = hashlib.md5(path.read_bytes()).hexdigest()
    df, issues = load_posts(path)
    after = hashlib.md5(path.read_bytes()).hexdigest()

    assert before == after                      # 원본 파일 불변
    assert list(df["post_id"]) == ["P001", "P002"]
    assert df.loc[0, "views"] == 11000
    assert np.isnan(df.loc[1, "shares"])        # 빈 값은 NaN 유지
    assert issues == []


def test_unparseable_number_is_reported(tmp_path):
    path = _write_csv(tmp_path, [{"본문": "글", "리포스트": "많음", "공유": "1"}])
    df, issues = load_posts(path)
    assert np.isnan(df.loc[0, "reposts"])
    assert len(issues) == 1 and "많음" in issues[0]


def test_missing_required_column(tmp_path):
    path = _write_csv(tmp_path, [{"본문": "글", "리포스트": "1"}])
    with pytest.raises(ValueError, match="공유"):
        load_posts(path)


def test_label_viral_rules(tmp_path):
    path = _write_csv(tmp_path, [
        {"본문": "a", "리포스트": "6", "공유": "4"},    # 합계 10 → 확산글(경계값 포함)
        {"본문": "b", "리포스트": "5", "공유": "4"},    # 합계 9 → 일반글
        {"본문": "c", "리포스트": "15", "공유": ""},    # 공유 결측이지만 하한 15 ≥ 10 → 확산글
        {"본문": "d", "리포스트": "3", "공유": ""},     # 결측 + 하한 3 → 판정 불가
    ])
    df, _ = load_posts(path)
    out = label_viral(df, threshold=10)
    assert out["is_viral"].tolist()[:3] == [True, False, True]
    assert pd.isna(out["is_viral"].iloc[3])
    assert np.isnan(out.loc[2, "viral_score"])  # 확정 점수는 결측(하한만 있음)
    assert out.loc[2, "viral_score_lower"] == 15


def test_include_quotes(tmp_path):
    path = _write_csv(tmp_path, [{"본문": "a", "리포스트": "4", "공유": "3", "인용": "3"}])
    df, _ = load_posts(path)
    assert label_viral(df, include_quotes=False)["is_viral"].iloc[0] == False  # noqa: E712
    assert label_viral(df, include_quotes=True)["is_viral"].iloc[0] == True    # noqa: E712


def test_txt_block_format(tmp_path):
    path = tmp_path / "posts.txt"
    path.write_text(
        "안내문입니다. 이 부분은 무시돼야 합니다.\n\n"
        "===\n작성자: @a\n리포스트: 12\n공유: 1.2만\n---\n첫 줄\n\n#태그 둘째 줄\n"
        "===\n리포스트: 1\n공유: 0\n---\n짧은 글\n",
        encoding="utf-8",
    )
    df, _ = load_posts(path)
    assert len(df) == 2
    assert df.loc[0, "text"] == "첫 줄\n\n#태그 둘째 줄"   # 줄바꿈·해시태그 유지
    assert df.loc[0, "shares"] == 12000


def test_txt_block_without_separator_errors(tmp_path):
    path = tmp_path / "bad.txt"
    path.write_text("===\n리포스트: 1\n공유: 0\n본문인데 구분선 없음\n", encoding="utf-8")
    with pytest.raises(ValueError, match="---"):
        load_posts(path)
