"""마크다운 → HTML 변환 테스트."""

from threads_booster.html_export import md_to_html_body, md_to_html_page


def test_escapes_html_in_user_text():
    # 게시물 본문이나 AI 응답에 태그가 있어도 실행되면 안 됨
    html = md_to_html_body("```\n<script>alert(1)</script> <3\n```\n\n| a |\n|---|\n| <b>x</b> |")
    assert "<script>alert" not in html and "&lt;script&gt;" in html
    assert "&lt;3" in html and "&lt;b&gt;x&lt;/b&gt;" in html


def test_blocks():
    md = "\n".join([
        "# 제목", "", "**한 줄 요약:** 좋음", "",
        "> ⚠️ **확인**", "> - 경고1", "",
        "| 특징 | 판정 |", "|---|---|", "| 줄 \\| 수 | 유의(보정 후) |", "| x | ❌ |", "",
        "- 항목 `코드`", "",
        "```", "본문 첫 줄", "둘째 줄", "```",
    ])
    html = md_to_html_body(md)
    assert "<h1>제목</h1>" in html
    assert "<strong>한 줄 요약:</strong> 좋음" in html
    assert '<aside class="callout">' in html and "<li>경고1</li>" in html
    assert "<td>줄 | 수</td>" in html                      # 이스케이프된 | 복원
    assert '<td class="good">유의(보정 후)</td>' in html
    assert '<td class="bad">❌</td>' in html
    assert "<code>코드</code>" in html
    assert "<pre>본문 첫 줄\n둘째 줄</pre>" in html


def test_image_embedded(tmp_path):
    (tmp_path / "chart.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
    html = md_to_html_body("![차트](chart.png)", base_dir=tmp_path)
    assert 'src="data:image/png;base64,' in html


def test_odd_lines_do_not_hang():
    # 블록처럼 보이지만 아닌 줄(예: 깨진 이미지 문법)도 문단으로 처리돼야 함
    html = md_to_html_body("![깨진 이미지\n#### 작은 제목")
    assert "<p>" in html


def test_full_page():
    page = md_to_html_page("# 리포트", title="리포트 <테스트>")
    assert page.startswith("<!doctype html>") and 'lang="ko"' in page
    assert "<title>리포트 &lt;테스트&gt;</title>" in page
    assert "prefers-color-scheme: dark" in page
