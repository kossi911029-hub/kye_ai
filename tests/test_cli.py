"""analyze.py / rewrite.py 전체 흐름 테스트 (--no-ai, 합성 데이터)."""

import json
import subprocess
import sys
from pathlib import Path

from synthetic import make_posts

ROOT = Path(__file__).resolve().parents[1]


def run(*args, cwd=ROOT):
    return subprocess.run([sys.executable, *args], cwd=cwd, capture_output=True, text=True)


def test_analyze_then_rewrite(tmp_path):
    data = tmp_path / "posts.csv"
    make_posts().to_csv(data, index=False, encoding="utf-8-sig")
    out = tmp_path / "reports"

    r = run("analyze.py", str(data), "--no-ai", "--no-open", "--out", str(out))
    assert r.returncode == 0, r.stdout + r.stderr
    for name in ["analysis_report.html", "analysis_report.md", "patterns.json", "features.csv", "comparison.csv", "effect_sizes.png"]:
        assert (out / name).exists(), name

    analysis = json.loads((out / "patterns.json").read_text(encoding="utf-8"))
    assert analysis["n_viral"] == 14 and analysis["n_normal"] == 26
    assert len(analysis["examples"]) == 5
    report = (out / "analysis_report.md").read_text(encoding="utf-8")
    assert "한 줄 요약" in report and "목록형 구성" in report

    draft = tmp_path / "draft.txt"
    draft.write_text("오늘은 제가 요즘 느끼는 생각을 길게 써보려고 합니다. 별 내용은 없어요.", encoding="utf-8")
    r2 = run("rewrite.py", str(draft), "--no-ai", "--analysis", str(out / "patterns.json"),
             "--out", str(tmp_path / "rw"), "--no-open")
    assert r2.returncode == 0, r2.stdout + r2.stderr
    assert "패턴 일치도" in r2.stdout and "❌" in r2.stdout
    assert list((tmp_path / "rw").glob("rewrite_*.md"))
    html = next((tmp_path / "rw").glob("rewrite_*.html")).read_text(encoding="utf-8")
    assert 'class="copy"' in html and "패턴 일치도" in html
    report_html = (out / "analysis_report.html").read_text(encoding="utf-8")
    assert "data:image/png;base64," in report_html   # 차트가 파일 안에 포함됨


def test_rewrite_without_analysis_file(tmp_path):
    r = run("rewrite.py", "--text", "초안", "--analysis", str(tmp_path / "none.json"), "--no-ai", "--no-open")
    assert r.returncode == 1 and "analyze.py" in r.stdout


def test_analyze_empty_file_friendly_error(tmp_path):
    r = run("analyze.py", "data/threads_posts_template.csv", "--no-ai", "--no-open", "--out", str(tmp_path / "r"))
    assert r.returncode == 1 and "게시물이 없습니다" in r.stdout
