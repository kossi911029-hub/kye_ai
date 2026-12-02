"""텍스트 출력 도우미(차트 라이브러리 없이 쓸 수 있도록 분리)."""


def md_table(headers: list[str], rows: list[list]) -> str:
    """간단한 마크다운 표를 만듭니다(| 문자는 이스케이프)."""
    def cell(v) -> str:
        return str(v).replace("|", "\\|").replace("\n", " ")
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    out += ["| " + " | ".join(cell(v) for v in r) + " |" for r in rows]
    return "\n".join(out)
