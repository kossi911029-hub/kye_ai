"""
2단계: 내 초안을 확산글 패턴에 맞게 변환

사용법
    python rewrite.py draft.txt                    # 파일로 초안 전달
    python rewrite.py --text "초안 내용..."         # 직접 입력
    python rewrite.py draft.txt --versions 5       # 버전 수 변경
    python rewrite.py draft.txt --no-ai            # Claude 없이 체크리스트만

먼저 analyze.py를 실행해 reports/patterns.json을 만들어 두어야 합니다.
결과는 화면에 출력되고 reports/rewrites/ 폴더에 HTML(브라우저용, 자동으로 열림)과
마크다운으로 저장됩니다. HTML에서는 버전마다 '복사' 버튼으로 본문을 바로 복사할 수 있습니다.

※ '패턴 일치도'는 분석 데이터에서 찾은 패턴과 얼마나 맞는지를 나타낼 뿐,
  공유·리포스트 수를 예측하거나 보장하는 값이 아닙니다.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from threads_booster.html_export import open_in_browser, save_html
from threads_booster.textutil import md_table
from threads_booster.scorer import score_text

THREADS_CHAR_LIMIT = 500  # 스레드 글 1개 글자 수 제한


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="스레드 초안을 확산글 패턴에 맞게 다시 쓰기")
    p.add_argument("draft", nargs="?", help="초안 텍스트 파일 경로('-'이면 표준입력)")
    p.add_argument("--text", help="초안을 파일 대신 직접 입력")
    p.add_argument("--analysis", default="reports/patterns.json", help="analyze.py가 만든 분석 파일")
    p.add_argument("--versions", type=int, default=3, help="만들 버전 수(기본 3)")
    p.add_argument("--no-ai", action="store_true", help="Claude 변환 없이 패턴 체크리스트만 출력")
    p.add_argument("--out", default="reports/rewrites", help="결과 저장 폴더")
    p.add_argument("--no-open", action="store_true", help="끝난 뒤 결과를 브라우저로 자동으로 열지 않음")
    return p.parse_args()


def read_draft(args: argparse.Namespace) -> str:
    """초안을 --text, 파일, 표준입력 중 하나에서 읽습니다."""
    if args.text:
        return args.text
    if args.draft == "-":
        return sys.stdin.read()
    if args.draft:
        return Path(args.draft).read_text(encoding="utf-8-sig")
    raise ValueError("초안을 입력해 주세요. 예) python rewrite.py draft.txt  또는  --text \"초안\"")


def checklist_lines(result: dict) -> list[str]:
    """패턴 점검 결과를 마크다운 표로."""
    if not result["checks"]:
        return ["(분석에서 도출된 측정 패턴이 없어 체크리스트를 만들 수 없습니다)"]
    rows = [["✅" if c["passed"] else "❌", c["label"], c["current"], c["viral"], c["normal"],
             c["strength"], "" if c["passed"] else c["advice"]] for c in result["checks"]]
    return [md_table(["", "패턴", "현재 글", "확산글", "일반글", "근거", "개선 제안"], rows)]


def score_label(score) -> str:
    return "-" if score is None else f"{score}점"


def main() -> int:
    args = parse_args()
    draft = read_draft(args).strip()
    if not draft:
        raise ValueError("초안이 비어 있습니다.")

    analysis_path = Path(args.analysis)
    if not analysis_path.exists():
        raise FileNotFoundError(
            f"분석 파일이 없습니다: {analysis_path}\n먼저 'python analyze.py 데이터파일'을 실행해 주세요."
        )
    analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
    patterns = analysis.get("patterns", [])

    out: list[str] = ["# 스레드 초안 변환 결과", "",
                      f"- 생성 시각: {datetime.now():%Y-%m-%d %H:%M}",
                      f"- 분석 데이터: `{analysis.get('source_file')}` "
                      f"(확산글 {analysis.get('n_viral')}개 / 일반글 {analysis.get('n_normal')}개)",
                      "- ※ 패턴 일치도는 공유·리포스트 수 예측값이 아닙니다.", ""]
    for w in analysis.get("warnings", []):
        out.append(f"> ⚠️ {w}")
    out.append("")

    # 1) 원문 진단
    original = score_text(draft, patterns)
    out += ["## 원문", "", "```", draft, "```", "",
            f"**패턴 일치도: {score_label(original['score'])}** · {len(draft)}자", ""]
    out += checklist_lines(original) + [""]

    exit_code = 0
    if args.no_ai:
        out += ["(--no-ai: Claude 변환은 실행하지 않았습니다. ❌ 항목의 개선 제안을 참고해 직접 고쳐 보세요.)", ""]
    else:
        from threads_booster.ai import AIError, rewrite_draft  # API를 쓸 때만 불러옴
        print("🤖 Claude가 초안을 다시 쓰는 중... (30초~2분)")
        try:
            result = rewrite_draft(draft, analysis, n_versions=args.versions)
        except AIError as e:
            print(f"⚠️ AI 변환 실패: {e}")
            out += [f"(AI 변환 실패: {e}) — 아래 체크리스트로 직접 수정해 보세요.", ""]
            result = None
            exit_code = 1

        if result:
            out += ["## 원문 진단 (Claude)", ""] + [f"- {d}" for d in result.draft_diagnosis] + [""]

            # 버전별 패턴 일치도 비교표
            scored = [(v, score_text(v.text, patterns)) for v in result.versions]
            out += ["## 버전 비교", "", md_table(
                ["버전", "전략", "패턴 일치도", "글자 수"],
                [["원문", "-", score_label(original["score"]), len(draft)]]
                + [[f"버전 {i}", v.strategy, score_label(s["score"]),
                    f"{len(v.text)}" + (" ⚠️500자 초과" if len(v.text) > THREADS_CHAR_LIMIT else "")]
                   for i, (v, s) in enumerate(scored, start=1)],
            ), "", "요약: 점수는 이 데이터의 확산글 패턴과 얼마나 맞는지이며, 최종 선택은 내용과 말투를 보고 판단하세요.", ""]

            for i, (v, s) in enumerate(scored, start=1):
                out += [f"## 버전 {i} — {v.strategy}", "", "```", v.text, "```", "",
                        f"**패턴 일치도: {score_label(s['score'])}** · {len(v.text)}자", "",
                        "**바꾼 점**", ""] + [f"- {c}" for c in v.changes] + [""]
                out += checklist_lines(s) + [""]

            if result.placeholders_to_fill:
                out += ["## 직접 채워야 할 부분", ""] + [f"- {p}" for p in result.placeholders_to_fill] + [
                    "", "※ 없는 경험이나 수치를 지어내지 않도록 [자리표시자]로 남겼습니다. 실제 내용으로 채워 주세요.", ""]

    # 2) 저장 + 출력
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"rewrite_{datetime.now():%Y%m%d_%H%M%S}.md"
    text = "\n".join(out)
    out_path.write_text(text, encoding="utf-8")
    html_path = save_html(text, out_path.with_suffix(".html"), title="스레드 초안 변환 결과")
    print(text)
    print(f"\n📄 결과(더블클릭하면 브라우저로 열림): {html_path.resolve()}")
    if not args.no_open:
        open_in_browser(html_path)
    return exit_code


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (FileNotFoundError, ValueError) as e:
        print(f"❌ {e}")
        sys.exit(1)
