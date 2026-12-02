"""
분석 결과를 마크다운 리포트와 차트(PNG)로 저장합니다.

출력 규칙: 각 섹션은 "표 + 한 줄 요약" 형태.
"""

from __future__ import annotations

import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # 화면 없이 파일로만 그리기
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib import font_manager  # noqa: E402

from . import config  # noqa: E402
from .features import FEATURE_BY_KEY  # noqa: E402
from .textutil import md_table  # noqa: E402,F401

# ---------------------------------------------------------------------------
# 공통 도우미
# ---------------------------------------------------------------------------

# 차트 색상: 검증된 파랑/빨강 대비쌍(색각이상 구분 가능 여부를 검증함)
COLOR_MORE = "#257de0"   # 확산글에서 더 많음/높음
COLOR_LESS = "#ec4647"   # 확산글에서 더 적음/낮음
TEXT_PRIMARY = "#191919"
TEXT_SECONDARY = "#666666"
GRID = "#e6e6e6"

# 한글 폰트 후보(윈도우 → 맥 → 리눅스 순)
_KOREAN_FONTS = [
    "Malgun Gothic", "AppleGothic", "Apple SD Gothic Neo", "NanumGothic", "NanumBarunGothic",
    "Noto Sans CJK KR", "Noto Sans KR", "Noto Sans CJK JP",
]


def fmt_value(feature: str, kind: str, value: float) -> str:
    """특징 값을 표시용 문자열로(있음/없음 특징과 존댓말 비율은 %로)."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return "-"
    if kind == "binary" or feature == "polite_ratio":
        return f"{value * 100:.0f}%"
    return f"{value:.1f}"


def fmt_p(p) -> str:
    """p값 표시(아주 작으면 <0.001)."""
    if p is None or (isinstance(p, float) and np.isnan(p)):
        return "-"
    return "<0.001" if p < 0.001 else f"{p:.3f}"


def fmt_effect(kind: str, effect: float) -> str:
    """효과크기 표시. 연속형은 r, 있음/없음은 %p."""
    if effect is None or np.isnan(effect):
        return "-"
    return f"{effect * 100:+.0f}%p" if kind == "binary" else f"r={effect:+.2f}"


def direction_phrase(kind: str, direction: int) -> str:
    """패턴 방향을 자연어로."""
    if kind == "binary":
        return "더 자주 나타남" if direction > 0 else "덜 나타남"
    return "더 큼" if direction > 0 else "더 작음"


def josa_i_ga(word: str) -> str:
    """단어 끝 받침에 맞춰 조사 '이'/'가'를 붙입니다. 예) 목록형 구성 → 이, 줄 수 → 가"""
    base = re.sub(r"\(.*?\)", "", word).strip()   # 괄호 설명은 빼고 판단
    last = base[-1] if base else ""
    if "가" <= last <= "힣":
        return word + ("이" if (ord(last) - 0xAC00) % 28 else "가")
    return word + "이(가)"


def pattern_phrase(p: dict) -> str:
    """패턴 하나를 '첫 줄 길이가 더 작음' 같은 문장으로."""
    return f"{josa_i_ga(p['label'])} {direction_phrase(p['kind'], p['direction'])}"


def one_line_summary(patterns: list[dict]) -> str:
    """패턴 목록으로 리포트 맨 위 한 줄 요약을 만듭니다."""
    if not patterns:
        return ("확산글과 일반글 사이에 뚜렷한 차이를 보인 측정 특징이 없습니다. "
                "데이터를 더 모으거나 AI 정성 분석 결과를 참고하세요.")
    top = patterns[:3]
    parts = [pattern_phrase(p) for p in top]
    strong = any(p["strength"] in ("강함", "중간") for p in top)
    tail = "" if strong else " (통계적으로 확정되지 않은 경향 수준)"
    return "확산글은 일반글보다 " + ", ".join(parts) + tail + "."


# ---------------------------------------------------------------------------
# 차트
# ---------------------------------------------------------------------------

def _pick_korean_font() -> str | None:
    """설치된 한글 폰트를 찾습니다. 없으면 None(차트를 영문 라벨로 그림)."""
    installed = {f.name for f in font_manager.fontManager.ttflist}
    for name in _KOREAN_FONTS:
        if name in installed:
            return name
    return None


def plot_effects(comparison: pd.DataFrame, path: Path) -> Path | None:
    """특징별 효과크기를 가로 막대(양방향)로 그립니다."""
    data = comparison.dropna(subset=["effect"]).copy()
    if data.empty:
        return None

    font = _pick_korean_font()
    if font:
        plt.rcParams["font.family"] = font
    plt.rcParams["axes.unicode_minus"] = False  # 한글 폰트에서 마이너스 기호 깨짐 방지

    # 라벨: 한글 폰트가 있으면 한글, 없으면 영문. 유의 표시(* p<α, ** q<α)
    def label(row) -> str:
        meta = FEATURE_BY_KEY[row["feature"]]
        name = meta.label if font else meta.label_en
        mark = "**" if row["q_value"] < config.ALPHA else ("*" if row["p_value"] < config.ALPHA else "")
        return f"{name}{mark}"

    data = data.sort_values("effect")  # 아래→위로 효과 커지게
    labels = data.apply(label, axis=1)
    colors = [COLOR_MORE if e > 0 else COLOR_LESS for e in data["effect"]]

    fig, ax = plt.subplots(figsize=(8, 0.38 * len(data) + 1.6), dpi=150)
    ax.barh(labels, data["effect"], color=colors, height=0.55, edgecolor="white", linewidth=1)

    ax.axvline(0, color=TEXT_SECONDARY, linewidth=0.8)
    lim = max(0.5, float(data["effect"].abs().max()) * 1.1)
    ax.set_xlim(-lim, lim)
    ax.grid(axis="x", color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=TEXT_SECONDARY, labelsize=9)
    ax.tick_params(axis="y", length=0, labelcolor=TEXT_PRIMARY)

    if font:
        title = "확산글 vs 일반글: 특징별 차이(효과크기)"
        xlabel = "효과크기  (연속형: rank-biserial r / 있음·없음: 비율 차이)"
        legend = ["확산글에서 더 많음/높음", "확산글에서 더 적음/낮음"]
        note = "* p<0.05, ** BH 보정 q<0.05"
    else:
        title = "Viral vs normal posts: effect size by feature"
        xlabel = "Effect size (numeric: rank-biserial r / binary: proportion diff)"
        legend = ["Higher in viral posts", "Lower in viral posts"]
        note = "* p<0.05, ** BH-adjusted q<0.05"

    ax.set_title(title, loc="left", fontsize=12, color=TEXT_PRIMARY, pad=12)
    ax.set_xlabel(xlabel, fontsize=9, color=TEXT_SECONDARY)
    handles = [plt.Rectangle((0, 0), 1, 1, color=COLOR_MORE), plt.Rectangle((0, 0), 1, 1, color=COLOR_LESS)]
    ax.legend(handles, legend, loc="lower right", frameon=False, fontsize=8, labelcolor=TEXT_PRIMARY)
    fig.text(0.01, 0.01, note, fontsize=7.5, color=TEXT_SECONDARY)

    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return path


# ---------------------------------------------------------------------------
# 마크다운 리포트
# ---------------------------------------------------------------------------

def build_report(
    *,
    source: str,
    df: pd.DataFrame,
    quality: dict,
    issues: list[str],
    comparison: pd.DataFrame,
    patterns: list[dict],
    follower: dict | None,
    warnings: list[str],
    insights: dict | None,
    ai_status: str,
    chart_name: str | None,
) -> str:
    """리포트 본문(마크다운 문자열)을 만듭니다."""
    threshold = df.attrs.get("threshold", config.VIRAL_THRESHOLD)
    comp_kr = {"reposts": "리포스트", "shares": "공유", "quotes": "인용"}
    metric = " + ".join(comp_kr[c] for c in df.attrs.get("viral_components", ["reposts", "shares"]))
    n_viral_used = comparison.attrs.get("n_viral", quality["n_viral"])
    n_normal_used = comparison.attrs.get("n_normal", quality["n_normal"])
    L: list[str] = []

    L += ["# 스레드 확산글 분석 리포트", "", f"**한 줄 요약:** {one_line_summary(patterns)}", ""]
    if warnings:
        L += ["> ⚠️ **해석 전에 확인하세요**"] + [f"> - {w}" for w in warnings] + [""]

    # 1. 데이터 개요
    L += ["## 1. 데이터 개요", "", md_table(
        ["항목", "값"],
        [["원본 파일", f"`{source}`"],
         ["확산글 기준", f"{metric} ≥ {threshold}"],
         ["전체 게시물", quality["n_rows"]],
         ["확산글(비교 사용)", n_viral_used],
         ["일반글(비교 사용)", n_normal_used],
         ["판정 불가(지표 결측)", quality["n_undetermined"]],
         ["본문 없음", len(quality["empty_text_ids"])]],
    ), "", f"요약: 전체 {quality['n_rows']}개 중 확산글 {n_viral_used}개, "
       f"일반글 {n_normal_used}개를 비교했습니다.", ""]

    # 2. 데이터 품질
    q_rows = []
    if quality["absent_columns"]:
        q_rows.append(["입력하지 않은 컬럼", ", ".join(quality["absent_columns"])])
    if quality["missing_counts"]:
        q_rows.append(["결측값(0으로 채우지 않음)", ", ".join(f"{k} {v}개" for k, v in quality["missing_counts"].items())])
    if quality["undetermined_ids"]:
        q_rows.append(["판정 불가 → 비교 제외", ", ".join(quality["undetermined_ids"])])
    if quality["empty_text_ids"]:
        q_rows.append(["본문 없음 → 비교 제외", ", ".join(quality["empty_text_ids"])])
    if quality["duplicate_text_ids"]:
        q_rows.append(["본문 중복(삭제 안 함, 확인 필요)", ", ".join(quality["duplicate_text_ids"])])
    if quality["outlier_ids"]:
        q_rows.append([f"확산 점수 이상치(Tukey {config.OUTLIER_IQR_K}×IQR, 표시만)", ", ".join(quality["outlier_ids"])])
    for msg in issues:
        q_rows.append(["숫자 해석 실패", msg])
    L += ["## 2. 데이터 품질", ""]
    if q_rows:
        L += [md_table(["점검 항목", "내용"], q_rows), "",
              "요약: 원본은 수정하지 않았고, 문제가 있는 행은 위와 같이 표시하거나 비교에서만 제외했습니다.", ""]
    else:
        L += ["요약: 결측·중복·이상치 등 특이사항이 없습니다.", ""]

    # 3. 계정 규모
    if follower:
        L += ["## 3. 계정 규모(팔로워) 점검", "", md_table(
            ["확산글 팔로워 중앙값", "일반글 팔로워 중앙값", "배율", "p값"],
            [[f"{follower['median_viral']:,.0f}", f"{follower['median_normal']:,.0f}",
              f"{follower['ratio']:.1f}배", fmt_p(follower["p_value"])]],
        ), "", ("요약: 팔로워 규모 차이가 커서, 아래 차이 중 일부는 글쓰기보다 계정 규모 영향일 수 있습니다."
               if follower["warn"] else "요약: 두 그룹의 팔로워 규모가 비슷해 글쓰기 특징 비교에 큰 왜곡은 없어 보입니다."), ""]
    else:
        L += ["## 3. 계정 규모(팔로워) 점검", "",
              "요약: 팔로워 수 데이터가 부족해 점검하지 못했습니다. 다른 계정 글을 섞어 분석한다면 팔로워 수를 입력하는 것을 권장합니다.", ""]

    # 4. 특징 비교
    can_test = comparison.attrs.get("can_test", True)
    rows = []
    for _, r in comparison.iterrows():
        rows.append([r["label"], fmt_value(r["feature"], r["kind"], r["viral_value"]),
                     fmt_value(r["feature"], r["kind"], r["normal_value"]), r["direction"],
                     f"{fmt_effect(r['kind'], r['effect'])} ({r['effect_label']})",
                     fmt_p(r["p_value"]), fmt_p(r["q_value"]), r["verdict"]])
    L += ["## 4. 특징별 비교 (확산글 vs 일반글)", "",
          "연속형은 중앙값과 Mann-Whitney U 검정, 있음/없음은 비율과 Fisher 정확검정. "
          f"여러 특징을 동시에 검정하므로 BH 보정 q값을 함께 표시(유의수준 {config.ALPHA}).", "",
          md_table(["특징", "확산글", "일반글", "방향", "효과크기", "p", "q(BH)", "판정"], rows), ""]
    n_sig = int((comparison["verdict"] == "유의(보정 후)").sum())
    n_trend = int((comparison["verdict"] == "경향(보정 전만 유의)").sum())
    L += [("요약: 표본이 너무 작아 통계 검정을 생략했습니다. 값 비교만 참고하세요." if not can_test else
           f"요약: 보정 후 유의한 특징 {n_sig}개, 보정 전만 유의한 경향 {n_trend}개입니다."), ""]
    if chart_name:
        L += [f"![특징별 효과크기]({chart_name})", ""]

    # 5. 변환기 패턴
    L += ["## 5. 변환기가 사용할 패턴", ""]
    if patterns:
        L += [md_table(["특징", "확산글에서", "효과크기", "근거 강도", "적용 방법"],
                       [[p["label"], direction_phrase(p["kind"], p["direction"]),
                         fmt_effect(p["kind"], p["effect"]), p["strength"], p["advice"]] for p in patterns]), "",
              f"요약: 효과크기 {config.PATTERN_MIN_EFFECT} 이상인 {len(patterns)}개 패턴을 변환에 사용합니다. "
              "'약함(참고)'은 확정 규칙이 아니라 참고용입니다.", ""]
    else:
        L += ["요약: 사용할 만한 측정 패턴이 없습니다. 변환은 AI 정성 분석 결과 위주로 진행됩니다.", ""]

    # 6. AI 정성 분석
    L += ["## 6. AI 정성 분석 (Claude)", ""]
    if insights:
        L += [f"**요약:** {insights['summary']}", "",
              md_table(["장점", "설명", "근거 게시물", "적용 방법"],
                       [[s["title"], s["description"], ", ".join(s["evidence_post_ids"]), s["how_to_apply"]]
                        for s in insights["strengths"]]), ""]
        for title, key in [("첫 줄(훅) 패턴", "hook_patterns"), ("공유·리포스트 동기", "share_motives"),
                           ("일반글의 아쉬운 점", "what_normal_posts_lack"), ("분석의 한계", "caveats")]:
            L += [f"**{title}**", ""] + [f"- {x}" for x in insights[key]] + [""]
    else:
        L += [f"요약: {ai_status}", ""]

    # 7. 상위 확산글
    top = df[df["is_viral"] == True].sort_values("viral_score_lower", ascending=False).head(5)  # noqa: E712
    if len(top):
        L += ["## 7. 확산 점수 상위 글", "", md_table(
            ["게시물ID", "확산 점수", "첫 줄"],
            [[r["post_id"], int(r["viral_score_lower"]),
              (r["text"].strip().splitlines() or [""])[0][:60]] for _, r in top.iterrows()]), "",
            "요약: 변환기는 이 글들을 형식 참고 예시로 사용합니다(내용은 베끼지 않음).", ""]

    # 8. 해석 주의
    L += ["## 8. 해석할 때 주의할 점", "",
          "- 이 분석은 **함께 나타나는 경향**을 보여 줄 뿐, 해당 특징이 확산의 **원인**이라는 증거는 아닙니다.",
          "- 확산은 팔로워 규모, 게시 시간, 알고리즘, 주제 시의성에도 크게 좌우됩니다.",
          "- 변환기의 '패턴 일치도'는 이 데이터에서 찾은 패턴과 얼마나 맞는지이며, 공유·리포스트 수 예측값이 아닙니다.",
          "- 데이터가 쌓일수록(특히 확산글 수) 결과가 안정됩니다. 새 글의 성과를 추가해 주기적으로 다시 분석하세요.", ""]
    return "\n".join(L)
