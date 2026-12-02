"""
글 본문에서 "측정 가능한 특징"을 뽑아냅니다.

예) 첫 줄 길이, 줄 수, 숫자 사용, 질문형 훅, 목록형 구성, 행동 유도(CTA) 등.
이 특징들을 확산글 vs 일반글로 나눠 비교하면 어떤 글쓰기 습관이
확산과 함께 나타나는지 볼 수 있습니다(인과관계가 아니라 "함께 나타남"임에 주의).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class FeatureMeta:
    """특징 하나에 대한 설명 정보."""
    key: str          # 내부 이름
    label: str        # 한글 이름(리포트 표시용)
    label_en: str     # 영문 이름(한글 폰트가 없을 때 차트용)
    kind: str         # "numeric"(연속형) 또는 "binary"(있음/없음)
    advice_more: str  # 확산글에서 "더 많거나 있음"일 때 권장 행동
    advice_less: str  # 확산글에서 "더 적거나 없음"일 때 권장 행동


# 분석에 사용하는 특징 목록. 순서는 리포트 표시 순서와 같습니다.
FEATURES: list[FeatureMeta] = [
    # --- 연속형(숫자) 특징 ---
    FeatureMeta("char_count", "글자 수", "Characters", "numeric",
                "구체적 사례·근거를 더해 내용을 충실하게", "군더더기를 덜어 더 짧고 굵게"),
    FeatureMeta("line_count", "줄 수", "Lines", "numeric",
                "한 줄에 한 메시지씩 줄을 나눠 쓰기", "줄을 합쳐 더 압축적으로"),
    FeatureMeta("first_line_len", "첫 줄 길이", "First-line length", "numeric",
                "첫 줄에 맥락을 조금 더 담기", "첫 줄(훅)을 더 짧고 강하게"),
    FeatureMeta("avg_line_len", "평균 줄 길이", "Avg line length", "numeric",
                "문장을 덜 끊고 이어 쓰기", "문장을 짧게 끊어 호흡 빠르게"),
    FeatureMeta("blank_line_count", "빈 줄(여백) 수", "Blank lines", "numeric",
                "문단 사이에 빈 줄을 넣어 여백 만들기", "빈 줄을 줄여 밀도 있게"),
    FeatureMeta("number_count", "숫자 사용 횟수", "Numbers used", "numeric",
                "숫자(기간·횟수·금액 등)로 구체성 높이기", "숫자를 줄이고 이야기 중심으로"),
    FeatureMeta("emoji_count", "이모지 수", "Emojis", "numeric",
                "포인트에 이모지를 적절히 사용", "이모지를 줄이고 담백하게"),
    FeatureMeta("hashtag_count", "해시태그 수", "Hashtags", "numeric",
                "관련 해시태그(토픽) 추가", "해시태그를 줄이거나 빼기"),
    FeatureMeta("polite_ratio", "존댓말 비율", "Polite-ending ratio", "numeric",
                "존댓말(~요/~니다) 위주로", "반말·평서체(~다) 위주로"),
    # --- 있음/없음 특징 ---
    FeatureMeta("hook_has_number", "첫 줄에 숫자", "Number in hook", "binary",
                "첫 줄에 숫자 넣기(예: '3년 동안', '5가지')", "첫 줄에서 숫자 빼기"),
    FeatureMeta("hook_is_question", "첫 줄이 질문", "Question hook", "binary",
                "첫 줄을 질문으로 시작", "첫 줄을 단정·선언형으로 시작"),
    FeatureMeta("has_list", "목록형 구성", "List format", "binary",
                "1. 2. 3. 또는 • 로 핵심을 목록화", "목록 대신 이야기 흐름으로"),
    FeatureMeta("ends_with_question", "질문으로 마무리", "Ends with question", "binary",
                "마지막 줄을 독자에게 묻는 질문으로", "질문 없이 단정적으로 마무리"),
    FeatureMeta("has_cta", "행동 유도(CTA)", "Call to action", "binary",
                "공유·저장·댓글을 자연스럽게 요청", "직접적인 요청 문구 빼기"),
    FeatureMeta("uses_you", "2인칭(여러분/당신)", "Second person", "binary",
                "독자를 직접 부르기(여러분, 당신)", "독자 호칭 줄이기"),
    FeatureMeta("uses_i", "1인칭 경험(나/저)", "First-person story", "binary",
                "내 경험·실패담을 1인칭으로", "개인 이야기보다 일반론으로"),
    FeatureMeta("has_contrast", "반전·대비 표현", "Contrast / twist", "binary",
                "'하지만', '오히려' 같은 반전 구조 넣기", "반전 없이 직진형으로"),
    FeatureMeta("has_specific_number", "단위 있는 구체 수치", "Specific figures", "binary",
                "'3개월', '200만원', '40%'처럼 단위 있는 수치", "구체 수치 빼기"),
    FeatureMeta("has_link", "링크 포함", "Has link", "binary",
                "참고 링크 추가", "본문에서 링크 빼기(링크는 댓글로)"),
]

FEATURE_BY_KEY = {f.key: f for f in FEATURES}

# ---------------------------------------------------------------------------
# 정규식 패턴
# ---------------------------------------------------------------------------

_RE_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
_RE_EMOJI = re.compile(
    "[\U0001F300-\U0001FAFF\U0001F000-\U0001F2FF☀-➿⬀-⯿️]"
)
_RE_HASHTAG = re.compile(r"#[^\s#]+")
_RE_LIST_ITEM = re.compile(r"^\s*(\d+[.)]|[-•·▪▶✔✅☑]|[①-⑳]|\d️?⃣)")
_RE_QUESTION_END = re.compile(r"([?？]|(까|나요|가요|는지|을지|냐|니|죠|지요)[.~!]*)\s*$")
_RE_POLITE_END = re.compile(r"(요|니다|세요|까요|죠|지요|습니까)\s*[.!?~…]*\s*$")
_RE_KOREAN_END = re.compile(r"[가-힣]\s*[.!?~…]*\s*$")
_RE_CTA = re.compile(r"(공유|리포스트|저장해|저장\s*해|저장하|댓글|팔로우|알려\s*주|남겨\s*주|의견)")
_RE_YOU = re.compile(r"(여러분|당신|너희|님들|너는|너도|네가)")
_RE_I = re.compile(r"(나는|저는|내가|제가|나도|저도|저의|나의|제\s?경험|내\s?경험)")
_RE_CONTRAST = re.compile(r"(하지만|그런데|근데|그러나|오히려|사실은|반대로|그럼에도|반전|알고\s?보니)")
_RE_SPECIFIC = re.compile(
    r"\d+(?:[.,]\d+)?\s*(%|퍼센트|만\s?원|원|억|배|개월|달|년|주|일|시간|분|초|명|개|가지|번|회|kg|km)"
)
_RE_LINK = re.compile(r"(https?://|www\.)", re.IGNORECASE)
_RE_SENTENCE_SPLIT = re.compile(r"(?<=[.!?？~…])\s+|\n+")


def extract_features(text: str) -> dict[str, float]:
    """본문 하나에서 FEATURES에 정의된 모든 특징 값을 계산합니다."""
    text = text or ""
    lines = text.splitlines()
    nonempty = [ln.strip() for ln in lines if ln.strip()]
    first_line = nonempty[0] if nonempty else ""
    last_line = nonempty[-1] if nonempty else ""

    # 빈 줄 수: 본문 중간에 있는 빈 줄만 셈(앞뒤 공백 줄 제외)
    stripped_lines = text.strip().splitlines()
    blank_lines = sum(1 for ln in stripped_lines if not ln.strip())

    # 존댓말 비율: 한글로 끝나는 문장 중 존댓말 어미 비율
    # (링크·해시태그는 문장이 아니므로 먼저 제거)
    plain = _RE_HASHTAG.sub("", re.sub(r"(https?://|www\.)\S+", "", text))
    sentences = [s.strip() for s in _RE_SENTENCE_SPLIT.split(plain) if s and s.strip()]
    korean_sentences = [s for s in sentences if _RE_KOREAN_END.search(s)]
    polite = sum(1 for s in korean_sentences if _RE_POLITE_END.search(s))
    polite_ratio = polite / len(korean_sentences) if korean_sentences else 0.0

    list_items = sum(1 for ln in nonempty if _RE_LIST_ITEM.match(ln))

    return {
        "char_count": float(len(text)),
        "line_count": float(len(nonempty)),
        "first_line_len": float(len(first_line)),
        "avg_line_len": float(sum(map(len, nonempty)) / len(nonempty)) if nonempty else 0.0,
        "blank_line_count": float(blank_lines),
        "number_count": float(len(_RE_NUMBER.findall(text))),
        "emoji_count": float(len(_RE_EMOJI.findall(text))),
        "hashtag_count": float(len(_RE_HASHTAG.findall(text))),
        "polite_ratio": float(polite_ratio),
        "hook_has_number": float(bool(re.search(r"\d", first_line))),
        "hook_is_question": float(bool(_RE_QUESTION_END.search(first_line))),
        "has_list": float(list_items >= 2),
        # 한 줄짜리 글은 첫 줄 = 마지막 줄이므로 "마무리 질문"으로 보지 않음
        "ends_with_question": float(len(nonempty) >= 2 and bool(_RE_QUESTION_END.search(last_line))),
        "has_cta": float(bool(_RE_CTA.search(text))),
        "uses_you": float(bool(_RE_YOU.search(text))),
        "uses_i": float(bool(_RE_I.search(text))),
        "has_contrast": float(bool(_RE_CONTRAST.search(text))),
        "has_specific_number": float(bool(_RE_SPECIFIC.search(text))),
        "has_link": float(bool(_RE_LINK.search(text))),
    }


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    """DataFrame의 text 컬럼으로 특징을 계산해 컬럼으로 붙인 복사본을 돌려줍니다."""
    feats = pd.DataFrame([extract_features(t) for t in df["text"]], index=df.index,
                         columns=[f.key for f in FEATURES])  # 행이 0개여도 컬럼 유지
    out = pd.concat([df.copy(), feats], axis=1)
    out.attrs = dict(df.attrs)  # concat이 지우는 메타정보(확산 기준 등) 보존
    return out
