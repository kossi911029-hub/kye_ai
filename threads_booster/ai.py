"""
Claude API 연동.

1) extract_insights : 확산글과 일반글을 읽고 "확산글의 장점"을 정성적으로 분석
2) rewrite_draft    : 분석 결과를 바탕으로 사용자의 초안을 여러 버전으로 다시 쓰기

인증: 환경변수 ANTHROPIC_API_KEY (또는 `ant auth login` 프로필)를 자동으로 사용합니다.
"""

from __future__ import annotations

import json

import anthropic
import pandas as pd
from pydantic import BaseModel, Field

from . import config


class AIError(RuntimeError):
    """Claude 호출 실패를 사용자에게 알기 쉬운 한국어 메시지로 전달하기 위한 예외."""


# ---------------------------------------------------------------------------
# 구조화 출력 스키마(Claude가 이 형태의 JSON으로만 답하도록 강제)
# ---------------------------------------------------------------------------

class Strength(BaseModel):
    title: str = Field(description="장점 이름(짧게)")
    description: str = Field(description="확산글에서 이 장점이 어떻게 나타나는지, 왜 공유/리포스트를 부르는지")
    evidence_post_ids: list[str] = Field(description="근거가 되는 확산글 게시물 ID")
    how_to_apply: str = Field(description="내 글에 적용하는 구체적 방법")


class InsightReport(BaseModel):
    summary: str = Field(description="확산글의 공통점을 한 문장으로")
    strengths: list[Strength] = Field(description="확산글에 일반글보다 더 자주 나타나는 장점들(중요한 순)")
    hook_patterns: list[str] = Field(description="확산글 첫 줄(훅)의 유형과 예시 구조")
    share_motives: list[str] = Field(description="독자가 이 글을 남에게 공유/리포스트하고 싶어지는 이유")
    what_normal_posts_lack: list[str] = Field(description="일반글에서 자주 보이는 아쉬운 점")
    caveats: list[str] = Field(description="이 분석의 한계(표본 크기, 계정 규모 영향 등)")


class RewriteVersion(BaseModel):
    strategy: str = Field(description="이 버전의 훅/구성 전략 이름")
    text: str = Field(description="다시 쓴 스레드 글 전문(500자 이내)")
    changes: list[str] = Field(description="원문에서 무엇을 왜 바꿨는지(적용한 패턴 근거 포함)")


class RewriteResult(BaseModel):
    draft_diagnosis: list[str] = Field(description="원문 초안의 강점과 확산 관점의 약점 진단")
    versions: list[RewriteVersion]
    placeholders_to_fill: list[str] = Field(
        description="작성자가 직접 채워야 하는 [자리표시자] 목록. 없으면 빈 배열"
    )


# ---------------------------------------------------------------------------
# 공통 호출 함수
# ---------------------------------------------------------------------------

def _call(client: anthropic.Anthropic, system, user: str, output_format: type[BaseModel]):
    """Claude를 호출하고 구조화된 결과(Pydantic 객체)를 돌려줍니다."""
    try:
        response = client.beta.messages.parse(
            model=config.CLAUDE_MODEL,
            max_tokens=16000,
            # 안전 분류기가 요청을 거절하면 서버가 권장 대체 모델로 자동 재시도
            betas=[config.FALLBACK_BETA],
            fallbacks="default",
            output_config={"effort": config.CLAUDE_EFFORT},
            system=system,
            messages=[{"role": "user", "content": user}],
            output_format=output_format,
        )
    except TypeError as e:
        # SDK가 인증 정보를 찾지 못하면 TypeError를 냅니다
        if "authentication" in str(e).lower():
            raise AIError(
                "Claude API 인증 정보가 없습니다. 터미널에서 ANTHROPIC_API_KEY 환경변수를 설정해 주세요."
            ) from e
        raise
    except anthropic.AuthenticationError as e:
        raise AIError("API 키가 올바르지 않습니다. ANTHROPIC_API_KEY 값을 확인해 주세요.") from e
    except anthropic.PermissionDeniedError as e:
        raise AIError("API 키에 이 모델을 쓸 권한이 없습니다.") from e
    except anthropic.RateLimitError as e:
        raise AIError("요청 한도를 초과했습니다. 잠시 후 다시 시도해 주세요.") from e
    except anthropic.APIStatusError as e:
        raise AIError(f"Claude API 오류({e.status_code}): {e.message}") from e
    except anthropic.APIConnectionError as e:
        raise AIError("Claude API에 연결하지 못했습니다. 인터넷 연결을 확인해 주세요.") from e

    if response.stop_reason == "refusal":
        raise AIError("Claude가 이 요청을 처리하지 않았습니다(refusal). 입력 내용을 확인해 주세요.")
    if response.stop_reason == "max_tokens":
        raise AIError("응답이 너무 길어 중간에 끊겼습니다. 게시물 수를 줄이거나 버전 수를 줄여 다시 시도해 주세요.")
    if response.parsed_output is None:
        raise AIError("Claude 응답을 해석하지 못했습니다. 다시 시도해 주세요.")
    return response.parsed_output


def _post_xml(row: pd.Series, group: str) -> str:
    """게시물 하나를 Claude에게 보여 줄 XML 블록으로 만듭니다(작성자 이름은 보내지 않음)."""
    def num(col):
        v = row.get(col)
        return "" if pd.isna(v) else f'{int(v)}'
    # (파이썬 3.10/3.11 호환을 위해 f-string 대신 str.format 사용)
    attrs = (
        'id="{pid}" group="{group}" viral_score="{vs}" reposts="{rp}" shares="{sh}" '
        'likes="{lk}" replies="{rl}" views="{vw}" followers="{fl}"'
    ).format(
        pid=row["post_id"], group=group, vs=num("viral_score_lower"), rp=num("reposts"),
        sh=num("shares"), lk=num("likes"), rl=num("replies"), vw=num("views"), fl=num("followers"),
    )
    return f"<post {attrs}>\n{row['text']}\n</post>"


# ---------------------------------------------------------------------------
# 1) 정성 분석
# ---------------------------------------------------------------------------

INSIGHT_SYSTEM = """너는 스레드(Threads) 콘텐츠 성과를 분석하는 마케팅 데이터 분석가다.
확산글(공유+리포스트가 기준 이상인 글)과 일반글을 비교해, 확산글의 장점을 찾아낸다.

분석 원칙:
- 확산글에 일반글보다 "더 자주" 나타나는 특징만 장점으로 꼽는다. 두 그룹 모두에 흔한 특징은 장점이 아니다.
- 모든 장점에는 근거가 되는 확산글 ID를 붙인다. 근거 없는 일반론(예: "좋은 글은 진정성이 있다")은 쓰지 않는다.
- 좋아요가 아니라 공유/리포스트가 핵심이다. "독자가 왜 이 글을 남에게 보여주고 싶어 했는가"
  (내 생각을 대신 말해줌, 지인에게 유용함, 내 정체성/취향 표현, 논쟁·의견 표명 등) 관점으로 본다.
- 함께 제공되는 통계 비교 결과는 참고하되, 표본이 작아 확정적이지 않다는 점을 감안한다.
- 표본 크기, 팔로워 규모 차이 등 결론을 흔들 수 있는 한계는 caveats에 솔직히 적는다.
- 추정은 추정이라고 표현한다. 모든 답변은 한국어로 쓴다."""


def extract_insights(
    df: pd.DataFrame,
    patterns: list[dict],
    client: anthropic.Anthropic | None = None,
) -> InsightReport:
    """확산글/일반글 본문을 Claude에게 보여 주고 장점을 정성 분석합니다."""
    client = client or anthropic.Anthropic()

    labeled = df[df["is_viral"].notna() & (df["text"].str.len() > 0)]
    viral = labeled[labeled["is_viral"] == True]     # noqa: E712
    normal = labeled[labeled["is_viral"] == False]   # noqa: E712

    if len(labeled) > config.MAX_POSTS_FOR_AI_WARN:
        print(f"⚠️ 게시물이 {len(labeled)}개로 많아 정성 분석 비용/시간이 늘어날 수 있습니다.")

    posts_xml = "\n\n".join(
        [_post_xml(r, "확산글") for _, r in viral.iterrows()]
        + [_post_xml(r, "일반글") for _, r in normal.iterrows()]
    )
    user = (
        f"확산글 기준: {' + '.join(df.attrs.get('viral_components', ['reposts', 'shares']))} "
        f">= {df.attrs.get('threshold', config.VIRAL_THRESHOLD)}\n"
        f"확산글 {len(viral)}개, 일반글 {len(normal)}개\n\n"
        "<stat_patterns>\n"
        + json.dumps(patterns, ensure_ascii=False, indent=1)
        + "\n</stat_patterns>\n\n<posts>\n"
        + posts_xml
        + "\n</posts>\n\n위 데이터로 확산글의 장점을 분석해 줘."
    )
    return _call(client, INSIGHT_SYSTEM, user, InsightReport)


# ---------------------------------------------------------------------------
# 2) 초안 변환
# ---------------------------------------------------------------------------

REWRITE_RULES = """너는 스레드(Threads) 글을 공유·리포스트가 잘 되도록 다듬는 편집자다.
아래 <analysis>는 이 작성자가 모은 실제 게시물 데이터에서 찾은 "확산글 패턴"이다.

편집 원칙:
1. 작성자의 핵심 메시지, 사실, 주장은 그대로 지킨다. 원문에 없는 경험·사례·수치·인용을 지어내지 않는다.
   구체적인 숫자나 사례가 있으면 좋겠다면 [기간], [숫자], [구체 사례]처럼 자리표시자로 남기고
   placeholders_to_fill에 적는다.
2. <analysis>의 패턴과 장점을 적용한다. 근거 강도가 "강함/중간"인 패턴을 우선하고,
   "약함(참고)"인 패턴은 글이 자연스러울 때만 적용한다.
3. <examples>의 확산글은 형식과 리듬만 참고한다. 문장이나 내용을 베끼지 않는다.
4. 각 버전은 서로 다른 훅(첫 줄) 전략을 쓴다. 스레드 1개 글 기준 500자 이내로 쓴다.
5. 낚시성 과장, 허위 긴급성, 근거 없는 단정으로 신뢰를 해치지 않는다.
6. 말투(존댓말/반말)는 원문을 따른다. 단, 말투 패턴의 근거 강도가 "강함"이면 맞춰 조정해도 된다.
7. changes에는 무엇을 바꿨는지와 함께 어떤 패턴/장점을 근거로 했는지 적는다.
모든 답변은 한국어로 쓴다."""


def build_rewrite_system(analysis: dict) -> list[dict]:
    """
    변환용 시스템 프롬프트를 만듭니다.

    분석 결과와 예시 글은 초안이 바뀌어도 그대로이므로 시스템 프롬프트에 넣고
    캐시를 걸어 둡니다(같은 분석으로 여러 초안을 변환할 때 비용 절감).
    """
    context = {
        "stat_patterns": analysis.get("patterns", []),
        "ai_insights": analysis.get("insights"),
    }
    examples = "\n\n".join(
        f"<example viral_score=\"{ex.get('viral_score', '')}\">\n{ex['text']}\n</example>"
        for ex in analysis.get("examples", [])
    )
    text = (
        REWRITE_RULES
        + "\n\n<analysis>\n" + json.dumps(context, ensure_ascii=False, indent=1) + "\n</analysis>"
        + "\n\n<examples>\n" + (examples or "(예시 없음)") + "\n</examples>"
    )
    return [{"type": "text", "text": text, "cache_control": {"type": "ephemeral"}}]


def rewrite_draft(
    draft: str,
    analysis: dict,
    n_versions: int = 3,
    client: anthropic.Anthropic | None = None,
) -> RewriteResult:
    """초안을 분석 결과에 맞춰 n_versions개 버전으로 다시 씁니다."""
    client = client or anthropic.Anthropic()
    user = (
        f"아래 초안을 서로 다른 전략의 {n_versions}개 버전으로 다시 써 줘.\n\n"
        f"<draft>\n{draft.strip()}\n</draft>"
    )
    return _call(client, build_rewrite_system(analysis), user, RewriteResult)
