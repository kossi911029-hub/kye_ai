"""
마크다운 리포트를 "더블클릭하면 브라우저로 열리는" HTML 파일로 저장합니다.

- 별도 프로그램 설치 없이 크롬/엣지/사파리로 볼 수 있습니다.
- 차트 이미지는 HTML 안에 넣어(base64) 파일 하나만 있어도 보이고, 그대로 공유할 수 있습니다.
- 이 프로그램이 만드는 마크다운 형식(제목, 표, 목록, 인용, 코드 블록, 이미지)만 변환합니다.
- 게시물 본문이나 AI 응답에 HTML 태그가 섞여 있어도 실행되지 않도록 모두 이스케이프합니다.
"""

from __future__ import annotations

import base64
import html
import mimetypes
import re
import webbrowser
from pathlib import Path

# ---------------------------------------------------------------------------
# 인라인 서식 (**굵게**, `코드`)
# ---------------------------------------------------------------------------

_RE_CODE = re.compile(r"`([^`]+)`")
_RE_BOLD = re.compile(r"\*\*(.+?)\*\*")
_RE_IMAGE = re.compile(r"^!\[([^\]]*)\]\(([^)]+)\)$")
_RE_CELL_SPLIT = re.compile(r"(?<!\\)\|")


def _inline(text: str) -> str:
    """한 줄 텍스트를 이스케이프한 뒤 굵게/코드 서식만 적용합니다."""
    out = html.escape(text, quote=False)
    out = _RE_CODE.sub(r"<code>\1</code>", out)
    out = _RE_BOLD.sub(r"<strong>\1</strong>", out)
    return out


def _cell_class(text: str) -> str:
    """판정·체크 셀에 색을 입히기 위한 CSS 클래스."""
    t = text.strip()
    if t == "✅" or t.startswith("유의"):
        return ' class="good"'
    if t == "❌":
        return ' class="bad"'
    if t.startswith("경향"):
        return ' class="warn"'
    return ""


def _table(lines: list[str]) -> str:
    """마크다운 표 줄들을 HTML 표로 바꿉니다(가로로 넓으면 스크롤)."""
    def cells(line: str) -> list[str]:
        parts = _RE_CELL_SPLIT.split(line.strip())[1:-1]   # 양끝 | 바깥의 빈 조각 제거
        return [p.strip().replace("\\|", "|") for p in parts]

    header = cells(lines[0])
    body = [cells(ln) for ln in lines[2:]]                  # lines[1]은 |---| 구분선
    out = ['<div class="table-wrap"><table>', "<thead><tr>"]
    out += [f"<th>{_inline(h)}</th>" for h in header]
    out.append("</tr></thead><tbody>")
    for row in body:
        out.append("<tr>" + "".join(f"<td{_cell_class(c)}>{_inline(c)}</td>" for c in row) + "</tr>")
    out.append("</tbody></table></div>")
    return "\n".join(out)


def _image(alt: str, src: str, base_dir: Path | None) -> str:
    """이미지를 base64로 HTML에 넣습니다. 파일이 없으면 원래 경로를 그대로 둡니다."""
    path = (base_dir / src) if base_dir else Path(src)
    if path.exists():
        mime = mimetypes.guess_type(path.name)[0] or "image/png"
        data = base64.b64encode(path.read_bytes()).decode("ascii")
        src_attr = f"data:{mime};base64,{data}"
    else:
        src_attr = html.escape(src)
    return f'<figure><img src="{src_attr}" alt="{html.escape(alt)}"></figure>'


# ---------------------------------------------------------------------------
# 블록 단위 변환
# ---------------------------------------------------------------------------

def md_to_html_body(md: str, base_dir: Path | None = None) -> str:
    """마크다운 문자열을 HTML 본문 조각으로 바꿉니다."""
    lines = md.splitlines()
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if not stripped:                                   # 빈 줄
            i += 1
            continue

        if stripped.startswith("```"):                     # 코드 블록(게시물 본문)
            j = i + 1
            while j < len(lines) and not lines[j].strip().startswith("```"):
                j += 1
            code = "\n".join(lines[i + 1:j])
            out.append(f'<div class="post"><button class="copy" type="button">복사</button>'
                       f"<pre>{html.escape(code, quote=False)}</pre></div>")
            i = j + 1
            continue

        if stripped.startswith("|"):                       # 표
            j = i
            while j < len(lines) and lines[j].strip().startswith("|"):
                j += 1
            out.append(_table(lines[i:j]))
            i = j
            continue

        if stripped.startswith(">"):                       # 인용(경고 상자)
            j = i
            inner = []
            while j < len(lines) and lines[j].strip().startswith(">"):
                inner.append(re.sub(r"^\s*>\s?", "", lines[j]))
                j += 1
            out.append(f'<aside class="callout">{md_to_html_body(chr(10).join(inner), base_dir)}</aside>')
            i = j
            continue

        if re.match(r"^- ", stripped):                     # 목록
            j = i
            items = []
            while j < len(lines) and re.match(r"^- ", lines[j].strip()):
                items.append(f"<li>{_inline(lines[j].strip()[2:])}</li>")
                j += 1
            out.append("<ul>" + "".join(items) + "</ul>")
            i = j
            continue

        m = re.match(r"^(#{1,3}) (.+)$", stripped)        # 제목
        if m:
            level = len(m.group(1))
            out.append(f"<h{level}>{_inline(m.group(2))}</h{level}>")
            i += 1
            continue

        m = _RE_IMAGE.match(stripped)                      # 이미지
        if m:
            out.append(_image(m.group(1), m.group(2), base_dir))
            i += 1
            continue

        # 일반 문단: 다음 빈 줄이나 다른 블록 전까지 이어 붙임
        # (첫 줄은 무조건 포함해 무한 반복을 막음)
        para = [stripped]
        j = i + 1
        while j < len(lines) and lines[j].strip() and not re.match(r"^(```|\||>|- |#{1,3} |!\[)", lines[j].strip()):
            para.append(lines[j].strip())
            j += 1
        out.append(f"<p>{'<br>'.join(_inline(p) for p in para)}</p>")
        i = j

    return "\n".join(out)


# ---------------------------------------------------------------------------
# 페이지 틀(스타일 + 복사 버튼)
# ---------------------------------------------------------------------------

_CSS = """
:root {
  --bg: #ffffff; --text: #191919; --muted: #666666; --line: #e3e3e3;
  --head: #f5f6f8; --stripe: #fafafa; --accent: #257de0;
  --callout-bg: #fff8e6; --callout-line: #f2a600;
  --good: #0a7d1e; --bad: #c62d2e; --warn: #9a6400; --post-bg: #f6f8fa;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #191919; --text: #efefef; --muted: #9c9c9c; --line: #383838;
    --head: #242424; --stripe: #1f1f1f; --accent: #338ced;
    --callout-bg: #2b2414; --callout-line: #d28e05;
    --good: #3ccf55; --bad: #f07576; --warn: #e2a93a; --post-bg: #222222;
  }
  figure img { background: #ffffff; }
}
* { box-sizing: border-box; }
body {
  margin: 0; background: var(--bg); color: var(--text);
  font-family: "Malgun Gothic", "Apple SD Gothic Neo", "Noto Sans KR", "Nanum Gothic", system-ui, sans-serif;
  line-height: 1.65; font-size: 15px;
}
main { max-width: 980px; margin: 0 auto; padding: 32px 16px 64px; }
h1 { font-size: 26px; margin: 0 0 16px; }
h2 { font-size: 19px; margin: 40px 0 12px; padding-bottom: 6px; border-bottom: 1px solid var(--line); }
h3 { font-size: 16px; margin: 24px 0 8px; }
p, ul { margin: 8px 0 12px; }
code { background: var(--head); padding: 1px 5px; border-radius: 4px; font-size: 0.92em; word-break: break-all; }
.table-wrap { overflow-x: auto; margin: 8px 0 12px; border: 1px solid var(--line); border-radius: 8px; }
table { border-collapse: collapse; width: 100%; font-size: 14px; }
th, td { padding: 8px 10px; text-align: left; vertical-align: top; border-bottom: 1px solid var(--line);
         word-break: keep-all; overflow-wrap: break-word; }  /* 한글 단어 중간에서 줄바꿈하지 않음 */
p, li { word-break: keep-all; overflow-wrap: break-word; }
th { background: var(--head); font-weight: 600; white-space: nowrap; }
tbody tr:nth-child(even) { background: var(--stripe); }
tbody tr:last-child td { border-bottom: none; }
td.good { color: var(--good); font-weight: 600; }
td.bad { color: var(--bad); font-weight: 600; }
td.warn { color: var(--warn); font-weight: 600; }
.callout { background: var(--callout-bg); border-left: 4px solid var(--callout-line);
           border-radius: 6px; padding: 4px 16px; margin: 12px 0 20px; }
.post { position: relative; margin: 8px 0 12px; }
.post pre { background: var(--post-bg); border: 1px solid var(--line); border-radius: 8px;
            padding: 16px; padding-right: 72px; margin: 0; white-space: pre-wrap; word-break: break-word;
            font-family: inherit; font-size: 15px; line-height: 1.7; }
.copy { position: absolute; top: 8px; right: 8px; border: 1px solid var(--line); background: var(--bg);
        color: var(--text); border-radius: 6px; padding: 4px 10px; font-size: 13px; cursor: pointer; }
.copy:hover { border-color: var(--accent); color: var(--accent); }
figure { margin: 12px 0 20px; }
figure img { max-width: 100%; height: auto; border: 1px solid var(--line); border-radius: 8px; }
"""

# 본문 복사 버튼: 클립보드 API가 막힌 환경(file://)에서는 예전 방식으로 복사
_JS = """
document.querySelectorAll('.post .copy').forEach(function (btn) {
  btn.addEventListener('click', function () {
    var text = btn.parentElement.querySelector('pre').innerText;
    function done() { btn.textContent = '복사됨'; setTimeout(function () { btn.textContent = '복사'; }, 1500); }
    function fallback() {
      var ta = document.createElement('textarea');
      ta.value = text; document.body.appendChild(ta); ta.select();
      try { document.execCommand('copy'); done(); } catch (e) { btn.textContent = '복사 실패'; }
      document.body.removeChild(ta);
    }
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(done, fallback);
    } else { fallback(); }
  });
});
"""


def md_to_html_page(md: str, title: str, base_dir: Path | None = None) -> str:
    """마크다운을 완성된 HTML 문서로 바꿉니다."""
    body = md_to_html_body(md, base_dir)
    return (
        "<!doctype html>\n<html lang=\"ko\">\n<head>\n<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        f"<title>{html.escape(title)}</title>\n<style>{_CSS}</style>\n</head>\n"
        f"<body>\n<main>\n{body}\n</main>\n<script>{_JS}</script>\n</body>\n</html>\n"
    )


def save_html(md: str, path: Path, title: str) -> Path:
    """마크다운을 HTML 파일로 저장합니다. 이미지 경로는 저장 폴더 기준으로 찾습니다."""
    path.write_text(md_to_html_page(md, title, base_dir=path.parent), encoding="utf-8")
    return path


def open_in_browser(path: Path) -> None:
    """저장한 HTML을 기본 브라우저로 엽니다(실패해도 프로그램은 계속 진행)."""
    try:
        webbrowser.open(path.resolve().as_uri())
    except Exception:  # noqa: BLE001 — 브라우저가 없는 환경 등은 조용히 넘어감
        pass
