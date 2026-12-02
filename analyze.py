"""
1단계: 스레드 게시물 분석

사용법
    python analyze.py data/my_posts.csv
    python analyze.py data/my_posts.txt --threshold 10 --include-quotes
    python analyze.py data/my_posts.xlsx --no-ai        # Claude 정성 분석 없이 통계만

결과물(기본 reports/ 폴더)
    analysis_report.html: 리포트(더블클릭하면 브라우저로 열림, 실행 후 자동으로 열림)
    analysis_report.md  : 같은 리포트의 마크다운 버전
    effect_sizes.png    : 특징별 차이 차트
    patterns.json       : 2단계 변환기(rewrite.py)가 읽는 분석 결과
    features.csv        : 게시물별 계산된 특징(검증용)
    comparison.csv      : 특징별 비교표(검증용)
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from threads_booster import config
from threads_booster.features import add_features
from threads_booster.html_export import open_in_browser, save_html
from threads_booster.loader import data_quality, label_viral, load_posts
from threads_booster.report import build_report, fmt_effect, one_line_summary, pattern_phrase, plot_effects
from threads_booster.stats import compare_groups, derive_patterns, follower_check


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="스레드 확산글(공유+리포스트 기준) 특징 분석")
    p.add_argument("data", help="게시물 데이터 파일(.csv / .xlsx / .txt)")
    p.add_argument("--threshold", type=int, default=config.VIRAL_THRESHOLD,
                   help=f"확산글 기준값(기본 {config.VIRAL_THRESHOLD})")
    p.add_argument("--include-quotes", action="store_true", help="인용 수도 확산 점수에 포함")
    p.add_argument("--no-ai", action="store_true", help="Claude 정성 분석을 건너뜀(통계 분석만)")
    p.add_argument("--out", default="reports", help="결과 저장 폴더(기본 reports)")
    p.add_argument("--no-open", action="store_true", help="끝난 뒤 리포트를 브라우저로 자동으로 열지 않음")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1) 불러오기 + 확산글 판정 + 특징 계산 (원본 파일은 읽기만 함)
    df, issues = load_posts(args.data)
    if df.empty:
        raise ValueError(f"{args.data}에 게시물이 없습니다. 템플릿에 게시물을 채운 뒤 다시 실행해 주세요.")
    df = label_viral(df, threshold=args.threshold, include_quotes=args.include_quotes)
    df = add_features(df)
    quality = data_quality(df)

    # 비교 대상: 판정 가능 + 본문이 있는 글 (원본 df는 그대로 두고 필터링한 사본 사용)
    analysis_df = df[df["is_viral"].notna() & (df["text"].str.len() > 0)].copy()
    analysis_df.attrs.update(df.attrs)

    # 2) 통계 비교 + 패턴 도출
    comparison = compare_groups(analysis_df)
    patterns = derive_patterns(comparison)
    follower = follower_check(analysis_df)

    # 3) 해석 경고 모음
    n_hi, n_lo = comparison.attrs["n_viral"], comparison.attrs["n_normal"]
    warnings = []
    if len(analysis_df) < 30:
        warnings.append(f"비교 가능한 게시물이 {len(analysis_df)}개로 30개 미만입니다. 결과가 불안정할 수 있습니다.")
    if min(n_hi, n_lo) < config.MIN_GROUP_SIZE_WARN:
        warnings.append(f"확산글 {n_hi}개 / 일반글 {n_lo}개로 한쪽 표본이 {config.MIN_GROUP_SIZE_WARN}개 미만입니다. "
                        "통계 결과는 '경향' 수준으로만 보세요.")
    if n_hi == 0:
        warnings.append(f"확산글(기준 {args.threshold} 이상)이 하나도 없습니다. --threshold 값을 낮춰 보거나 확산글을 더 모아 주세요.")
    if follower and follower["warn"]:
        warnings.append(f"확산글 계정의 팔로워 중앙값이 일반글의 {follower['ratio']:.1f}배입니다. "
                        "차이의 일부는 계정 규모 영향일 수 있습니다.")
    if quality["n_undetermined"]:
        warnings.append(f"공유/리포스트 값이 비어 판정하지 못한 글 {quality['n_undetermined']}개는 비교에서 제외했습니다.")

    # 4) Claude 정성 분석(선택)
    insights = None
    if args.no_ai:
        ai_status = "--no-ai 옵션으로 실행하지 않았습니다."
    elif n_hi == 0 or n_lo == 0:
        ai_status = "확산글 또는 일반글이 없어 비교 분석을 실행하지 않았습니다."
    else:
        from threads_booster.ai import AIError, extract_insights  # API를 쓸 때만 불러옴
        print("🤖 Claude로 확산글 장점을 분석하는 중... (1~3분 걸릴 수 있습니다)")
        try:
            insights = extract_insights(analysis_df, patterns).model_dump()
            ai_status = "완료"
        except AIError as e:
            ai_status = f"실행 실패: {e}"
            print(f"⚠️ AI 정성 분석을 건너뜁니다: {e}")

    # 5) 결과 저장
    chart = plot_effects(comparison, out_dir / "effect_sizes.png")
    feature_cols = [c for c in df.columns if c not in {"text"}]
    df[feature_cols + ["text"]].to_csv(out_dir / "features.csv", index=False, encoding="utf-8-sig")
    comparison.to_csv(out_dir / "comparison.csv", index=False, encoding="utf-8-sig")

    top_examples = (
        analysis_df[analysis_df["is_viral"] == True]  # noqa: E712
        .sort_values("viral_score_lower", ascending=False)
        .head(config.FEW_SHOT_EXAMPLES)
    )
    analysis = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "source_file": str(args.data),
        "threshold": args.threshold,
        "components": df.attrs["viral_components"],
        "n_viral": n_hi,
        "n_normal": n_lo,
        "warnings": warnings,
        "patterns": patterns,
        "insights": insights,
        "examples": [
            {"post_id": r["post_id"], "viral_score": int(r["viral_score_lower"]), "text": r["text"]}
            for _, r in top_examples.iterrows()
        ],
    }
    (out_dir / "patterns.json").write_text(json.dumps(analysis, ensure_ascii=False, indent=2), encoding="utf-8")

    report = build_report(
        source=str(args.data), df=df, quality=quality, issues=issues, comparison=comparison,
        patterns=patterns, follower=follower, warnings=warnings, insights=insights,
        ai_status=ai_status, chart_name=chart.name if chart else None,
    )
    (out_dir / "analysis_report.md").write_text(report, encoding="utf-8")
    html_path = save_html(report, out_dir / "analysis_report.html", title="스레드 확산글 분석 리포트")

    # 6) 터미널 요약 출력
    print()
    print(f"📊 분석 완료: 확산글 {n_hi}개 / 일반글 {n_lo}개 (기준: 공유+리포스트 ≥ {args.threshold})")
    print(f"한 줄 요약: {one_line_summary(patterns)}")
    if patterns:
        print("\n주요 패턴 (효과크기 순)")
        for p in patterns[:7]:
            print(f"  - {pattern_phrase(p)} ({fmt_effect(p['kind'], p['effect'])}, 근거 {p['strength']})")
    for w in warnings:
        print(f"⚠️ {w}")
    print(f"\n📄 리포트(더블클릭하면 브라우저로 열림): {html_path.resolve()}")
    print(f"변환기용 분석 파일: {out_dir / 'patterns.json'}")
    print("다음 단계: python rewrite.py 초안.txt")
    if not args.no_open:
        open_in_browser(html_path)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (FileNotFoundError, ValueError) as e:
        print(f"❌ {e}")
        sys.exit(1)
