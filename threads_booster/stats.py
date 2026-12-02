"""
확산글 vs 일반글 통계 비교.

- 연속형 특징: Mann-Whitney U 검정(평균 대신 순위를 쓰므로 표본이 작거나
  몇몇 대박 글처럼 극단값이 있어도 비교적 안정적). 효과크기는 rank-biserial r.
- 있음/없음 특징: Fisher 정확검정(표본이 작을 때 카이제곱보다 적합).
  효과크기는 비율 차이(%p).
- 특징을 여러 개 동시에 검정하므로 Benjamini-Hochberg(BH) 방식으로 보정한 q값도 함께 표시.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats as sps

from . import config
from .features import FEATURES, FEATURE_BY_KEY


def _effect_size_label(effect: float) -> str:
    """효과크기 절댓값을 말로 표현합니다(관행적 기준)."""
    a = abs(effect)
    if np.isnan(a):
        return "-"
    if a < 0.1:
        return "거의 없음"
    if a < 0.3:
        return "작음"
    if a < 0.5:
        return "중간"
    return "큼"


def _bh_adjust(pvalues: pd.Series) -> pd.Series:
    """BH 보정. NaN인 p값은 보정 대상에서 빼고 NaN으로 남깁니다."""
    q = pd.Series(np.nan, index=pvalues.index)
    valid = pvalues.dropna()
    if len(valid):
        q[valid.index] = sps.false_discovery_control(valid.to_numpy(), method="bh")
    return q


def compare_groups(df: pd.DataFrame, alpha: float = config.ALPHA) -> pd.DataFrame:
    """
    특징별로 확산글/일반글을 비교한 표를 만듭니다.

    df에는 is_viral(True/False/NA) 컬럼과 FEATURES의 특징 컬럼이 있어야 합니다.
    is_viral이 NA(판정 불가)인 행은 자동으로 제외됩니다.
    """
    hi_df = df[df["is_viral"] == True]    # noqa: E712 (nullable boolean 비교)
    lo_df = df[df["is_viral"] == False]   # noqa: E712
    n_hi, n_lo = len(hi_df), len(lo_df)
    can_test = n_hi >= config.MIN_GROUP_SIZE_TEST and n_lo >= config.MIN_GROUP_SIZE_TEST

    rows = []
    for f in FEATURES:
        hi = hi_df[f.key].astype(float)
        lo = lo_df[f.key].astype(float)
        p = np.nan
        effect = np.nan

        if f.kind == "numeric":
            hi_val, lo_val = hi.median(), lo.median()
            if can_test:
                if pd.concat([hi, lo]).nunique() <= 1:
                    effect = 0.0                       # 모든 값이 같으면 차이 없음
                else:
                    u, p = sps.mannwhitneyu(hi, lo, alternative="two-sided")
                    # rank-biserial r: +1이면 확산글 값이 항상 큼, -1이면 항상 작음
                    effect = 2 * u / (n_hi * n_lo) - 1
        else:
            hi_val, lo_val = hi.mean(), lo.mean()      # "있음" 비율
            if can_test:
                hi_yes, lo_yes = int(hi.sum()), int(lo.sum())
                table = [[hi_yes, n_hi - hi_yes], [lo_yes, n_lo - lo_yes]]
                _, p = sps.fisher_exact(table, alternative="two-sided")
                effect = hi_val - lo_val               # 비율 차이(+면 확산글에 더 자주 등장)

        rows.append({
            "feature": f.key,
            "label": f.label,
            "kind": f.kind,
            "viral_value": hi_val,
            "normal_value": lo_val,
            "effect": effect,
            "effect_label": _effect_size_label(effect),
            "p_value": p,
        })

    result = pd.DataFrame(rows)
    result["q_value"] = _bh_adjust(result["p_value"])

    def verdict(row) -> str:
        if not can_test:
            return "검정 생략(표본 부족)"
        if np.isnan(row["p_value"]):
            return "차이 없음(값 동일)"
        if row["q_value"] < alpha:
            return "유의(보정 후)"
        if row["p_value"] < alpha:
            return "경향(보정 전만 유의)"
        return "차이 불명확"

    result["verdict"] = result.apply(verdict, axis=1)
    result["direction"] = np.select(
        [result["effect"] > 0, result["effect"] < 0], ["확산글에서 더 많음", "확산글에서 더 적음"], default="차이 없음"
    )

    # 효과크기 큰 순서로 정렬(NaN은 뒤로)
    result = result.reindex(result["effect"].abs().sort_values(ascending=False, na_position="last").index)
    result.attrs.update({"n_viral": n_hi, "n_normal": n_lo, "can_test": can_test})
    return result.reset_index(drop=True)


def follower_check(df: pd.DataFrame) -> dict | None:
    """
    계정 규모(팔로워 수) 차이 점검.

    확산글이 대부분 팔로워 많은 계정의 글이라면, 글쓰기 특징이 아니라
    계정 규모 때문에 확산됐을 가능성이 큽니다. 그 경우 경고를 띄웁니다.
    """
    hi = df.loc[df["is_viral"] == True, "followers"].dropna()   # noqa: E712
    lo = df.loc[df["is_viral"] == False, "followers"].dropna()  # noqa: E712
    if len(hi) < config.MIN_GROUP_SIZE_TEST or len(lo) < config.MIN_GROUP_SIZE_TEST:
        return None

    med_hi, med_lo = float(hi.median()), float(lo.median())
    ratio = med_hi / med_lo if med_lo > 0 else np.inf
    _, p = sps.mannwhitneyu(hi, lo, alternative="two-sided")
    warn = ratio >= config.FOLLOWER_RATIO_WARN or ratio <= 1 / config.FOLLOWER_RATIO_WARN
    return {"median_viral": med_hi, "median_normal": med_lo, "ratio": ratio, "p_value": float(p), "warn": bool(warn)}


def derive_patterns(comparison: pd.DataFrame, alpha: float = config.ALPHA) -> list[dict]:
    """
    비교표에서 "변환기가 참고할 패턴"을 뽑습니다.

    표본이 작으면 유의한 특징이 거의 없을 수 있으므로, 효과크기가
    PATTERN_MIN_EFFECT 이상인 특징을 고르고 근거 강도를 함께 붙입니다.
    (근거가 약한 패턴은 '참고'로 표시되어 확정 규칙처럼 쓰이지 않게 합니다.)
    """
    patterns = []
    for _, row in comparison.iterrows():
        if np.isnan(row["effect"]) or abs(row["effect"]) < config.PATTERN_MIN_EFFECT:
            continue
        meta = FEATURE_BY_KEY[row["feature"]]
        direction = 1 if row["effect"] > 0 else -1

        if row["q_value"] < alpha:
            strength = "강함"
        elif row["p_value"] < alpha:
            strength = "중간"
        else:
            strength = "약함(참고)"

        # 통과 기준: 연속형은 두 그룹 중앙값의 중간점, 있음/없음은 0.5
        if meta.kind == "numeric":
            cutoff = (row["viral_value"] + row["normal_value"]) / 2
        else:
            cutoff = 0.5

        patterns.append({
            "feature": meta.key,
            "label": meta.label,
            "kind": meta.kind,
            "direction": direction,
            "effect": round(float(row["effect"]), 3),
            "p_value": None if np.isnan(row["p_value"]) else round(float(row["p_value"]), 4),
            "q_value": None if np.isnan(row["q_value"]) else round(float(row["q_value"]), 4),
            "strength": strength,
            "viral_value": round(float(row["viral_value"]), 3),
            "normal_value": round(float(row["normal_value"]), 3),
            "cutoff": round(float(cutoff), 3),
            "advice": meta.advice_more if direction > 0 else meta.advice_less,
        })
    return patterns
