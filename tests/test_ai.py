"""Claude 연동 테스트 (실제 API를 부르지 않고 가짜 클라이언트로 검증)."""

from types import SimpleNamespace

import pytest

from threads_booster import ai, config
from threads_booster.ai import AIError, RewriteResult, RewriteVersion


class FakeClient:
    """client.beta.messages.parse(...) 호출을 기록하고 정해진 응답을 돌려주는 가짜 클라이언트."""

    def __init__(self, response=None, error=None):
        self.calls = []
        self._response, self._error = response, error
        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=self._parse))

    def _parse(self, **kwargs):
        self.calls.append(kwargs)
        if self._error:
            raise self._error
        return self._response


ANALYSIS = {
    "patterns": [{"feature": "has_list", "label": "목록형 구성", "kind": "binary", "direction": 1,
                  "effect": 0.6, "strength": "강함", "viral_value": 0.8, "normal_value": 0.2,
                  "cutoff": 0.5, "advice": "목록화", "p_value": 0.001, "q_value": 0.01}],
    "insights": None,
    "examples": [{"post_id": "S001", "viral_score": 30, "text": "예시 글"}],
}


def _ok_response():
    parsed = RewriteResult(
        draft_diagnosis=["훅이 약함"],
        versions=[RewriteVersion(strategy="숫자 훅", text="3가지\n1. a\n2. b", changes=["목록화"])],
        placeholders_to_fill=[],
    )
    return SimpleNamespace(stop_reason="end_turn", parsed_output=parsed)


def test_rewrite_request_shape():
    client = FakeClient(_ok_response())
    result = ai.rewrite_draft("내 초안", ANALYSIS, n_versions=2, client=client)
    assert result.versions[0].strategy == "숫자 훅"

    kw = client.calls[0]
    assert kw["model"] == config.CLAUDE_MODEL
    assert kw["fallbacks"] == "default" and config.FALLBACK_BETA in kw["betas"]
    assert kw["output_format"] is RewriteResult
    assert "thinking" not in kw and "temperature" not in kw
    # 분석 결과·예시는 캐시되는 시스템 프롬프트에, 초안은 사용자 메시지에
    assert kw["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert "목록형 구성" in kw["system"][0]["text"] and "예시 글" in kw["system"][0]["text"]
    assert "내 초안" in kw["messages"][0]["content"] and "2개" in kw["messages"][0]["content"]


def test_refusal_raises_friendly_error():
    client = FakeClient(SimpleNamespace(stop_reason="refusal", parsed_output=None))
    with pytest.raises(AIError, match="refusal"):
        ai.rewrite_draft("초안", ANALYSIS, client=client)


def test_missing_credentials_message():
    client = FakeClient(error=TypeError("Could not resolve authentication method."))
    with pytest.raises(AIError, match="ANTHROPIC_API_KEY"):
        ai.rewrite_draft("초안", ANALYSIS, client=client)
