"""What is sent to Claude and how its replies are read, against a stand-in for the API."""

import json
import uuid

import anthropic
import httpx2
import pytest

from app.answerer import ANSWER_SCHEMA, SYSTEM_PROMPT, ClaudeAnswerer, prompt
from app.claude import FALLBACK_BETA, ClaudeError, make_client
from app.config import Settings
from app.judge import Case, ClaudeJudge
from app.search import Hit

QUOTE = "Gates shut at ten each night."


def hit(text: str = f"Site rules. {QUOTE}", page: int | None = 2) -> Hit:
    return Hit(
        chunk_id=uuid.uuid4(),
        document_id=uuid.uuid4(),
        title="Gate hours",
        kind="pdf",
        source="gates.pdf",
        url=None,
        attribution=None,
        page=page,
        heading=None,
        text=text,
        vector_rank=1,
        text_rank=None,
        score=0.1,
        similarity=0.9,
    )


class Api:
    """Replies to every request with `content`, and keeps what it was sent."""

    def __init__(
        self,
        content: list[dict] | None = None,
        *,
        stop_reason: str = "end_turn",
        status: int = 200,
    ) -> None:
        self.content = content or []
        self.stop_reason = stop_reason
        self.status = status
        self.requests: list[httpx2.Request] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        if self.status != 200:
            error = {"type": "error", "error": {"type": "api_error", "message": "boom"}}
            return httpx2.Response(self.status, json=error)
        return httpx2.Response(
            200,
            json={
                "id": "msg_1",
                "type": "message",
                "role": "assistant",
                "model": json.loads(request.content)["model"],
                "content": self.content,
                "stop_reason": self.stop_reason,
                "stop_sequence": None,
                "usage": {
                    "input_tokens": 100,
                    "output_tokens": 20,
                    "cache_creation_input_tokens": 7,
                    "cache_read_input_tokens": None,
                },
            },
        )

    def client(self) -> anthropic.Anthropic:
        transport = httpx2.MockTransport(self)
        return anthropic.Anthropic(
            api_key="test-key",
            max_retries=0,
            http_client=anthropic.DefaultHttpxClient(transport=transport),
        )


def reply(data: object) -> list[dict]:
    # A thinking block comes first, as it may from the real API.
    return [
        {"type": "thinking", "thinking": "", "signature": "s"},
        {"type": "text", "text": json.dumps(data)},
    ]


def answered(chunk_id: str = "c1") -> list[dict]:
    citations = [{"chunk_id": chunk_id, "quote": QUOTE}]
    sentences = [{"text": "The gates shut at ten.", "citations": citations}]
    return reply({"covered": True, "reason": "", "sentences": sentences})


def test_the_request_asks_for_structured_output_cheaply_and_cacheably(settings: Settings) -> None:
    api = Api(answered())
    passages = [hit()]

    draft = ClaudeAnswerer(api.client(), settings).answer(
        "When do the gates shut?", passages, model="claude-haiku-5-5"
    )

    [request] = api.requests
    body = json.loads(request.content)
    assert body["model"] == "claude-haiku-5-5"
    assert body["system"] == [
        {"type": "text", "text": SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}
    ]
    assert body["output_config"] == {
        "effort": "low",
        "format": {"type": "json_schema", "schema": ANSWER_SCHEMA},
    }
    assert body["messages"] == [
        {"role": "user", "content": prompt("When do the gates shut?", passages)}
    ]
    for absent in ("temperature", "thinking", "fallbacks", "tools"):
        assert absent not in body
    assert str(passages[0].chunk_id) not in request.content.decode()

    assert draft.status == "answered"
    assert draft.sentences[0].citations[0].chunk_id == passages[0].chunk_id
    assert (draft.usage.input_tokens, draft.usage.output_tokens) == (100, 20)
    assert (draft.usage.cache_write_tokens, draft.usage.cache_read_tokens) == (7, 0)


def test_the_prompt_numbers_the_passages_and_says_where_they_are_from() -> None:
    text = prompt("Why?", [hit("First.", page=4), hit("Second.", page=None)])

    assert '<passage chunk_id="c1">\n<document>Gate hours</document>\n<page>4</page>' in text
    assert '<passage chunk_id="c2">\n<document>Gate hours</document>\n<text>\nSecond.' in text
    assert text.endswith("<question>Why?</question>")


def test_sonnet_requests_ask_for_a_fallback_if_declined(settings: Settings) -> None:
    api = Api(answered())

    ClaudeAnswerer(api.client(), settings).answer("Q?", [hit()], model="claude-sonnet-5-5")

    [request] = api.requests
    assert json.loads(request.content)["fallbacks"] == "default"
    assert FALLBACK_BETA in request.headers["anthropic-beta"]


def test_a_passage_the_model_was_not_given_is_not_a_citation(settings: Settings) -> None:
    draft = ClaudeAnswerer(Api(answered("c7")).client(), settings).answer(
        "Q?", [hit()], model="claude-haiku-5-5"
    )

    assert draft.sentences[0].citations[0].chunk_id is None


def test_not_covered_carries_the_models_reason(settings: Settings) -> None:
    api = Api(reply({"covered": False, "reason": " Only gates are covered. ", "sentences": []}))

    draft = ClaudeAnswerer(api.client(), settings).answer("Q?", [hit()], model="claude-haiku-5-5")

    assert (draft.status, draft.reason) == ("not_covered", "Only gates are covered.")


@pytest.mark.parametrize(
    ("content", "stop_reason", "status"),
    [
        ([], "refusal", "declined"),
        ([{"type": "text", "text": '{"covered": tr'}], "max_tokens", "incomplete"),
        ([{"type": "text", "text": "not json"}], "end_turn", "incomplete"),
        (reply({"covered": True}), "end_turn", "incomplete"),
        ([], "model_context_window_exceeded", "incomplete"),
    ],
)
def test_a_reply_that_is_not_an_answer_is_not_read_as_one(
    settings: Settings, content: list[dict], stop_reason: str, status: str
) -> None:
    api = Api(content, stop_reason=stop_reason)

    draft = ClaudeAnswerer(api.client(), settings).answer("Q?", [hit()], model="claude-haiku-5-5")

    assert draft.status == status
    assert draft.sentences == ()
    assert draft.usage.input_tokens == 100  # still paid for


@pytest.mark.parametrize(
    ("status", "message"),
    [(401, "rejected the API key"), (429, "rate limiting"), (500, "error (500)")],
)
def test_api_errors_become_messages_that_are_safe_to_show(
    settings: Settings, status: int, message: str
) -> None:
    answerer = ClaudeAnswerer(Api(status=status).client(), settings)

    with pytest.raises(ClaudeError) as raised:
        answerer.answer("Q?", [hit()], model="claude-haiku-5-5")

    assert message in str(raised.value)
    assert "test-key" not in str(raised.value)


def test_no_key_is_said_plainly(settings: Settings) -> None:
    with pytest.raises(ClaudeError, match="ANTHROPIC_API_KEY is not set"):
        make_client(settings.model_copy(update={"anthropic_api_key": None}))


CASE = Case("When?", "At ten.", "Gates shut at ten.", "The gates shut at ten.")


def test_the_judge_uses_the_judge_model_and_reads_a_verdict(settings: Settings) -> None:
    api = Api(reply({"reason": "Same fact.", "verdict": "correct"}))

    judgement = ClaudeJudge(api.client(), settings).judge(CASE)

    body = json.loads(api.requests[0].content)
    assert body["model"] == "claude-sonnet-5-5"
    assert "<system_answer>The gates shut at ten.</system_answer>" in body["messages"][0]["content"]
    assert (judgement.verdict, judgement.reason) == ("correct", "Same fact.")


def test_a_judge_that_gives_no_verdict_is_not_counted_as_one(settings: Settings) -> None:
    judgement = ClaudeJudge(Api(stop_reason="refusal").client(), settings).judge(CASE)

    assert judgement.verdict is None
    assert "refusal" in judgement.reason
