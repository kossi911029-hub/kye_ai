"""
게시물 데이터 불러오기 + 정리 + 확산글 판정.

지원 형식
- .csv  : 엑셀에서 "CSV UTF-8"로 저장한 파일 (헤더는 한글/영문 모두 가능)
- .xlsx : 엑셀 파일 그대로
- .txt  : 스레드에서 복사해 붙여넣기 쉬운 블록 형식 (data/threads_posts_template.txt 참고)

원칙
- 원본 파일은 절대 수정하지 않습니다. 읽어 온 뒤 복사본(DataFrame)으로만 작업합니다.
- 비어 있는 숫자는 0으로 채우지 않고 결측(NaN)으로 둡니다.
- 문제가 있는 행도 삭제하지 않고 issues 목록에 기록해 리포트에 보여 줍니다.
"""

from __future__ import annotations

import math
import re
from pathlib import Path

import numpy as np
import pandas as pd

from . import config

# ---------------------------------------------------------------------------
# 컬럼 이름 표준화
# ---------------------------------------------------------------------------

# 내부에서 쓰는 표준 컬럼 이름 → 허용하는 별칭들(소문자/공백 제거 후 비교)
COLUMN_ALIASES: dict[str, list[str]] = {
    "post_id": ["post_id", "id", "게시물id", "게시물번호", "번호", "글번호"],
    "author": ["author", "account", "작성자", "계정", "아이디"],
    "followers": ["followers", "follower_count", "팔로워수", "팔로워"],
    "posted_at": ["posted_at", "date", "datetime", "게시일시", "게시일", "작성일", "날짜"],
    "text": ["text", "body", "content", "본문", "내용", "글"],
    "views": ["views", "조회수", "조회"],
    "likes": ["likes", "좋아요", "좋아요수"],
    "replies": ["replies", "comments", "댓글", "댓글수", "답글"],
    "reposts": ["reposts", "repost", "리포스트", "리포스트수", "재게시"],
    "quotes": ["quotes", "quote", "인용", "인용수"],
    "shares": ["shares", "share", "공유", "공유수"],
    "source": ["source", "출처", "구분"],
    "note": ["note", "memo", "메모", "비고"],
}

# 숫자로 변환해야 하는 컬럼
NUMERIC_COLUMNS = ["followers", "views", "likes", "replies", "reposts", "quotes", "shares"]

# 반드시 있어야 하는 컬럼(본문과 확산 지표)
REQUIRED_COLUMNS = ["text", "reposts", "shares"]

# 한글 표시용 이름(리포트에 사용)
COLUMN_LABELS_KR = {
    "post_id": "게시물ID", "author": "작성자", "followers": "팔로워수", "posted_at": "게시일시",
    "text": "본문", "views": "조회수", "likes": "좋아요", "replies": "댓글",
    "reposts": "리포스트", "quotes": "인용", "shares": "공유", "source": "출처", "note": "메모",
}


def _normalize_header(name: str) -> str:
    """헤더 비교용: 소문자 + 공백/밑줄/하이픈 제거."""
    return re.sub(r"[\s_\-]", "", str(name).strip().lower())


# 별칭 → 표준 이름 역방향 사전
_ALIAS_LOOKUP = {
    _normalize_header(alias): canonical
    for canonical, aliases in COLUMN_ALIASES.items()
    for alias in aliases
}


def standardize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """한글/영문 헤더를 표준 컬럼 이름으로 바꿉니다. 모르는 컬럼은 그대로 둡니다."""
    rename = {}
    for col in df.columns:
        canonical = _ALIAS_LOOKUP.get(_normalize_header(col))
        if canonical and canonical not in rename.values():
            rename[col] = canonical
    return df.rename(columns=rename)


# ---------------------------------------------------------------------------
# 숫자 파싱 ("1.2만", "3,400", "1.5K" 같은 표기 처리)
# ---------------------------------------------------------------------------

_UNIT_MULTIPLIERS = {"억": 1e8, "만": 1e4, "천": 1e3, "k": 1e3, "m": 1e6}


def parse_count(value) -> float:
    """
    스레드 화면에 보이는 숫자 표기를 float로 바꿉니다.

    예) 1234 → 1234.0, "1,234" → 1234.0, "1.2만" → 12000.0, "3.4K" → 3400.0
    비어 있거나 해석할 수 없으면 NaN을 돌려줍니다(0으로 채우지 않음).
    """
    # 이미 숫자인 경우
    if value is None:
        return np.nan
    if isinstance(value, (int, float, np.integer, np.floating)):
        return float(value) if not (isinstance(value, float) and math.isnan(value)) else np.nan

    s = str(value).strip().lower()
    if s in {"", "-", "nan", "none", "null", "n/a", "na"}:
        return np.nan

    # 쉼표·공백·"개"/"회"/"명" 같은 단위 글자 제거
    s = re.sub(r"[,\s]", "", s)
    s = re.sub(r"(개|회|명|건)$", "", s)

    # 끝 글자가 만/천/억/k/m 이면 곱하기
    multiplier = 1.0
    if s and s[-1] in _UNIT_MULTIPLIERS:
        multiplier = _UNIT_MULTIPLIERS[s[-1]]
        s = s[:-1]

    try:
        return float(s) * multiplier
    except ValueError:
        return np.nan


# ---------------------------------------------------------------------------
# 파일 읽기
# ---------------------------------------------------------------------------

def _read_txt_blocks(path: Path) -> pd.DataFrame:
    """
    블록 형식 텍스트 파일을 읽습니다.

    ===               ← 게시물 구분선 (= 세 개 이상)
    작성자: @abc
    리포스트: 12
    공유: 3
    ---               ← 여기부터 본문
    본문 여러 줄...
    """
    raw = path.read_text(encoding="utf-8-sig")
    blocks = re.split(r"^\s*={3,}\s*$", raw, flags=re.MULTILINE)

    records = []
    for block_no, block in enumerate(blocks, start=1):
        if not block.strip():
            continue  # 빈 블록(파일 맨 앞 등)은 건너뜀
        # "---" 줄을 기준으로 머리말 / 본문 분리
        parts = re.split(r"^\s*-{3,}\s*$", block, maxsplit=1, flags=re.MULTILINE)
        if len(parts) < 2 and block_no == 1:
            continue  # 첫 === 앞의 안내문(머리말)은 건너뜀
        if len(parts) < 2:
            raise ValueError(
                f"{path.name}의 {block_no}번째 블록에 '---' 구분선이 없습니다. "
                "지표(작성자, 리포스트 등) 아래에 '---' 줄을 넣고 그 아래에 본문을 붙여 주세요."
            )
        header, body = parts
        record = {}
        for line in header.splitlines():
            if ":" in line:
                key, val = line.split(":", 1)
                record[key.strip()] = val.strip()
        record["본문"] = body.strip("\n").strip()
        records.append(record)

    return pd.DataFrame(records)


def read_raw(path: str | Path) -> pd.DataFrame:
    """확장자에 따라 파일을 읽어 원본 그대로의 DataFrame을 돌려줍니다."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"파일을 찾을 수 없습니다: {path}")

    suffix = path.suffix.lower()
    if suffix == ".csv":
        # utf-8-sig: 엑셀이 붙이는 BOM 처리. 실패하면 한국어 윈도우 기본 인코딩(cp949) 시도
        try:
            return pd.read_csv(path, encoding="utf-8-sig", dtype=str, keep_default_na=False)
        except UnicodeDecodeError:
            return pd.read_csv(path, encoding="cp949", dtype=str, keep_default_na=False)
    if suffix in {".xlsx", ".xlsm", ".xls"}:
        return pd.read_excel(path, dtype=str).fillna("")
    if suffix in {".txt", ".md"}:
        return _read_txt_blocks(path)
    raise ValueError(f"지원하지 않는 파일 형식입니다: {suffix} (csv, xlsx, txt만 가능)")


def load_posts(path: str | Path) -> tuple[pd.DataFrame, list[str]]:
    """
    파일을 읽고 표준 형태로 정리합니다.

    반환값
    - df: 표준 컬럼 + 숫자 변환이 끝난 DataFrame (원본 파일은 그대로)
    - issues: 데이터 품질 관련 메모 목록(리포트에 표시)
    """
    issues: list[str] = []
    df = standardize_columns(read_raw(path)).copy()

    # 필수 컬럼 확인
    missing_cols = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing_cols:
        kr = ", ".join(COLUMN_LABELS_KR[c] for c in missing_cols)
        raise ValueError(f"필수 컬럼이 없습니다: {kr}. 템플릿(data/threads_posts_template.csv)의 헤더를 확인해 주세요.")

    # 원래 파일에서 몇 번째 행이었는지 기록(문제 행을 찾아가기 쉽게)
    df.insert(0, "row_no", range(1, len(df) + 1))

    # 없는 선택 컬럼은 빈 값으로 추가
    for col in COLUMN_ALIASES:
        if col not in df.columns:
            df[col] = np.nan if col in NUMERIC_COLUMNS else ""

    # 게시물ID가 비어 있으면 P001 형식으로 채움(식별용일 뿐 원본 수정 아님)
    df["post_id"] = [
        str(pid).strip() if str(pid).strip() not in {"", "nan"} else f"P{row:03d}"
        for pid, row in zip(df["post_id"], df["row_no"])
    ]

    # 숫자 컬럼 변환. 원래 값이 있었는데 숫자로 못 바꾼 경우는 issues에 기록
    empty_tokens = {"", "nan", "none", "-", "null", "n/a", "na"}
    for col in NUMERIC_COLUMNS:
        # (pandas 3에서는 astype(str)이 NaN을 그대로 두므로 직접 문자열로 변환)
        original = df[col].map(lambda v: "" if v is None or (isinstance(v, float) and math.isnan(v)) else str(v).strip())
        parsed = df[col].map(parse_count)
        bad = parsed.isna() & ~original.str.lower().isin(empty_tokens)
        for pid, val in zip(df.loc[bad, "post_id"], original[bad]):
            issues.append(f"{pid}: '{COLUMN_LABELS_KR[col]}' 값 '{val}'을(를) 숫자로 읽지 못해 결측으로 처리")
        df[col] = parsed

    # 본문 정리(앞뒤 공백 제거, 문자열로 통일)
    df["text"] = df["text"].fillna("").astype(str).str.strip()

    return df, issues


# ---------------------------------------------------------------------------
# 확산글 판정
# ---------------------------------------------------------------------------

def label_viral(
    df: pd.DataFrame,
    threshold: int = config.VIRAL_THRESHOLD,
    include_quotes: bool = config.INCLUDE_QUOTES_DEFAULT,
) -> pd.DataFrame:
    """
    확산 점수(공유 + 리포스트 [+ 인용])를 계산하고 확산글 여부를 판정합니다.

    결측 처리 규칙
    - 구성 요소가 모두 있으면: 합계 >= threshold → 확산글
    - 일부가 비어 있어도 "알려진 값의 합"만으로 이미 threshold 이상이면 → 확산글
      (비어 있는 값은 0 이상이므로 실제 합계도 반드시 threshold 이상)
    - 그 외 결측이 있으면 → 판정 불가(NaN). 비교 분석에서 제외하고 리포트에 표시
    """
    out = df.copy()
    components = ["reposts", "shares"] + (["quotes"] if include_quotes else [])

    known_sum = out[components].sum(axis=1, skipna=True)   # 알려진 값만 더한 하한값
    all_known = out[components].notna().all(axis=1)

    out["viral_score"] = known_sum.where(all_known)         # 완전한 값만 확정 점수로
    out["viral_score_lower"] = known_sum                      # 하한값(참고용)

    label = pd.Series(pd.NA, index=out.index, dtype="boolean")
    label[all_known] = known_sum[all_known] >= threshold
    label[~all_known & (known_sum >= threshold)] = True      # 하한만으로 충분한 경우
    out["is_viral"] = label

    # 조회수 대비 확산 비율(조회수와 점수가 모두 있을 때만)
    views = out["views"].where(out["views"] > 0)
    out["viral_rate"] = out["viral_score"] / views

    out.attrs["viral_components"] = components
    out.attrs["threshold"] = threshold
    return out


def tukey_outliers(series: pd.Series, k: float = config.OUTLIER_IQR_K) -> pd.Series:
    """Tukey IQR 기준 이상치 여부(True/False). 결측은 False. 표시용이며 삭제하지 않습니다."""
    s = series.dropna()
    if len(s) < 4:
        return pd.Series(False, index=series.index)
    q1, q3 = s.quantile([0.25, 0.75])
    iqr = q3 - q1
    low, high = q1 - k * iqr, q3 + k * iqr
    return series.notna() & ((series < low) | (series > high))


def data_quality(df: pd.DataFrame) -> dict:
    """리포트용 데이터 품질 요약을 만듭니다."""
    text_empty = df["text"].str.len() == 0
    dup_mask = df["text"].duplicated(keep=False) & ~text_empty
    outlier_mask = tukey_outliers(df["viral_score"])

    # 값이 전부 비어 있으면 "입력하지 않은 컬럼", 일부만 비어 있으면 "결측"으로 구분
    absent = [COLUMN_LABELS_KR[c] for c in NUMERIC_COLUMNS if df[c].isna().all()]
    missing = {
        COLUMN_LABELS_KR[c]: int(df[c].isna().sum())
        for c in NUMERIC_COLUMNS
        if df[c].isna().any() and not df[c].isna().all()
    }
    return {
        "n_rows": len(df),
        "n_viral": int((df["is_viral"] == True).sum()),          # noqa: E712 (nullable boolean)
        "n_normal": int((df["is_viral"] == False).sum()),        # noqa: E712
        "n_undetermined": int(df["is_viral"].isna().sum()),
        "undetermined_ids": df.loc[df["is_viral"].isna(), "post_id"].tolist(),
        "empty_text_ids": df.loc[text_empty, "post_id"].tolist(),
        "duplicate_text_ids": df.loc[dup_mask, "post_id"].tolist(),
        "outlier_ids": df.loc[outlier_mask, "post_id"].tolist(),
        "missing_counts": missing,
        "absent_columns": absent,
    }
