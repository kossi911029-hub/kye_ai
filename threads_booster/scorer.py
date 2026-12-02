"""
글 하나가 "확산글 패턴"과 얼마나 맞는지 점검합니다.

주의: 여기서 나오는 점수는 "패턴 일치도"입니다.
리포스트/공유가 몇 개 나올지 예측하는 값이 아니며, 확정값으로 해석하면 안 됩니다.
"""

from __future__ import annotations

from .features import extract_features

# 근거 강도별 가중치(근거가 약한 패턴은 점수에 덜 반영)
STRENGTH_WEIGHT = {"강함": 1.0, "중간": 0.75, "약함(참고)": 0.5}


def _fmt(feature: str, kind: str, value: float) -> str:
    """특징 값을 사람이 읽기 좋은 문자열로 바꿉니다."""
    if kind == "binary":
        return "있음" if value >= 0.5 else "없음"
    if feature == "polite_ratio":
        return f"{value * 100:.0f}%"
    return f"{value:.0f}" if float(value).is_integer() else f"{value:.1f}"


def _fmt_group(feature: str, kind: str, value: float) -> str:
    """그룹 대표값(중앙값 또는 비율)을 문자열로 바꿉니다."""
    if kind == "binary":
        return f"{value * 100:.0f}%가 있음"
    return f"중앙값 {_fmt(feature, kind, value)}"


def score_text(text: str, patterns: list[dict]) -> dict:
    """
    본문을 패턴 목록과 비교합니다.

    반환값
    - score: 0~100 패턴 일치도(패턴이 하나도 없으면 None)
    - checks: 패턴별 통과 여부와 개선 제안 목록
    - features: 계산된 특징 값 전체
    """
    feats = extract_features(text)
    checks = []
    total_w = passed_w = 0.0

    for p in patterns:
        value = feats[p["feature"]]
        if p["kind"] == "numeric":
            passed = value >= p["cutoff"] if p["direction"] > 0 else value <= p["cutoff"]
        else:
            passed = (value >= 0.5) if p["direction"] > 0 else (value < 0.5)

        weight = abs(p["effect"]) * STRENGTH_WEIGHT.get(p["strength"], 0.5)
        total_w += weight
        passed_w += weight if passed else 0.0

        checks.append({
            "label": p["label"],
            "passed": bool(passed),
            "current": _fmt(p["feature"], p["kind"], value),
            "viral": _fmt_group(p["feature"], p["kind"], p["viral_value"]),
            "normal": _fmt_group(p["feature"], p["kind"], p["normal_value"]),
            "advice": p["advice"],
            "strength": p["strength"],
        })

    score = round(100 * passed_w / total_w) if total_w > 0 else None
    return {"score": score, "checks": checks, "features": feats}
