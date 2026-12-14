"""The Slack bot through Bolt's own event handling, with a fake Slack at the point where the
client would make its HTTP calls, the stand-in models and the test database."""

import itertools
import json
import uuid
from collections.abc import Sequence
from typing import Any

import pytest
import yaml
from conftest import BACKEND, FIXTURES, using_database
from slack_bolt import App, BoltRequest
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError
from slack_sdk.web import SlackResponse
from sqlalchemy import URL, Engine, create_engine, select
from sqlalchemy.orm import Session

from app import answer_settings, slack_bot
from app.answer import TOO_FAR, AnswerPipeline, Tuning
from app.answerer import Answerer, Draft, FakeAnswerer
from app.claude import ClaudeError
from app.cli import main
from app.config import Settings
from app.embeddings import EmbeddingError, FakeEmbedder
from app.ingest import Ingestor, ingest_path
from app.models import Trace
from app.pricing import Usage
from app.schemas import Answer, Citation, Question, Sentence, StageLatency, TraceSummary
from app.search import Hit
from app.slack_blocks import QUOTE_LIMIT, SEARCHING, SECTION_LIMIT, answer_message
from app.slack_bot import Assistant, SlackError, create_app, question_from, tokens

QUESTION = "How many unused days can I carry into the next leave year?"
QUOTE = "You may carry up to five unused days into the next leave year."
FAR_QUESTION = "Which volcano erupted on Jupiter's moon?"
Call = dict[str, Any]


class FakeSlack:
    """Records every Web API call, and replies as Slack would."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, Call]] = []
        self.refuse: dict[str, list[str]] = {}  # method: the errors its next calls get
        self._posted = itertools.count(1)

    def api_call(self, api_method: str, **request: Any) -> SlackResponse:
        arguments = request.get("json") or request.get("params") or {}
        self.calls.append((api_method, arguments))
        if errors := self.refuse.get(api_method):
            raise SlackApiError("refused", self._response(api_method, ok=False, error=errors.pop()))
        if api_method == "auth.test":
            return self._response(api_method, user_id="UBOT", bot_id="BBOT", team_id="T1")
        return self._response(api_method, ts=f"900.{next(self._posted)}")

    def sent(self, api_method: str) -> list[Call]:
        return [arguments for method, arguments in self.calls if method == api_method]

    def messages(self) -> list[Call]:
        return [arguments for method, arguments in self.calls if method.startswith("chat.")]

    def _response(self, api_method: str, *, ok: bool = True, **data: Any) -> SlackResponse:
        return SlackResponse(
            client=None,
            http_verb="POST",
            api_url=api_method,
            req_args={},
            data={"ok": ok, **data},
            headers={},
            status_code=200,
        )


@pytest.fixture
def slack(monkeypatch: pytest.MonkeyPatch) -> FakeSlack:
    """Every `WebClient`, the ones Bolt makes for each event included, talks to this."""
    fake = FakeSlack()
    monkeypatch.setattr(WebClient, "api_call", fake.api_call)
    return fake


class Recorder:
    """An answerer that fails or declines, and notes what it was asked."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.asked: list[tuple[str, int, str]] = []

    def answer(self, question: str, passages: Sequence[Hit], *, model: str) -> Draft:
        self.asked.append((question, len(passages), model))
        if self.error:
            raise self.error
        return Draft("declined", model, Usage())


def start(
    engine: Engine,
    settings: Settings,
    answerer: Answerer | None = None,
    embedder: FakeEmbedder | None = None,
) -> App:
    words = FakeEmbedder(settings.embedding_dim)
    list(ingest_path(Ingestor(engine, words, settings), FIXTURES / "library"))
    pipeline = AnswerPipeline(engine, embedder or words, answerer or FakeAnswerer(), settings)
    return create_app(Assistant(pipeline), "xoxb-test", process_before_response=True)


def deliver(app: App, event: dict[str, Any], *, delivery: str = "Ev1") -> None:
    body = {
        "type": "event_callback",
        "team_id": "T1",
        "api_app_id": "A1",
        "event_id": delivery,
        "event_time": 1_700_000_000,
        "event": event,
    }
    assert app.dispatch(BoltRequest(mode="socket_mode", body=body)).status == 200


def mention(text: str = f"<@UBOT> {QUESTION}", ts: str = "100.1", **more: Any) -> dict[str, Any]:
    event = {"type": "app_mention", "user": "UASKER", "channel": "C1", "text": text, "ts": ts}
    return {**event, "event_ts": ts, **more}


def direct(text: str = QUESTION, ts: str = "200.1", **more: Any) -> dict[str, Any]:
    event = {"type": "message", "channel_type": "im", "user": "UASKER", "channel": "D1"}
    return {**event, "text": text, "ts": ts, "event_ts": ts, **more}


def sources(message: Call) -> list[tuple[str, str]]:
    """Each source shown: its heading line and its quote."""
    found = []
    for block in message["blocks"]:
        if block["type"] == "rich_text":
            line, quote = block["elements"]
            shown = "".join(element.get("text", "") for element in line["elements"])
            found.append((shown, quote["elements"][0]["text"]))
    return found


def links(message: Call) -> list[str]:
    return [
        element["url"]
        for block in message["blocks"]
        if block["type"] == "rich_text"
        for element in block["elements"][0]["elements"]
        if element["type"] == "link"
    ]


def traces(engine: Engine) -> list[Trace]:
    with Session(engine) as session:
        return list(session.scalars(select(Trace).order_by(Trace.created_at)))


def test_a_mention_is_answered_in_a_thread_with_its_sources(
    engine: Engine, settings: Settings, slack: FakeSlack
) -> None:
    deliver(start(engine, settings), mention())

    [posted] = slack.sent("chat.postMessage")
    assert (posted["channel"], posted["thread_ts"], posted["text"]) == ("C1", "100.1", SEARCHING)
    [reply] = slack.sent("chat.update")
    assert (reply["channel"], reply["ts"]) == ("C1", "900.1")  # it replaces the placeholder
    answer = reply["blocks"][0]["text"]
    assert answer["type"] == "plain_text"
    assert QUOTE in answer["text"] and "[1]" in answer["text"]
    line, quote = sources(reply)[0]
    assert line == "[1] Corvale Freight staff handbook, Holiday > Carrying days over"
    assert quote == QUOTE
    assert links(reply) == []  # no web page address is configured

    [trace] = traces(engine)
    assert (trace.channel, trace.outcome, trace.question) == ("slack", "answered", QUESTION)


def test_a_direct_message_is_answered_in_a_thread(
    engine: Engine, settings: Settings, slack: FakeSlack
) -> None:
    app = start(engine, settings)

    deliver(app, direct())
    deliver(app, direct(ts="201.1", thread_ts="200.1"), delivery="Ev2")  # asked in the thread

    assert [(m["channel"], m["thread_ts"]) for m in slack.sent("chat.postMessage")] == [
        ("D1", "200.1"),
        ("D1", "200.1"),
    ]
    assert all(sources(reply) for reply in slack.sent("chat.update"))
    assert [t.channel for t in traces(engine)] == ["slack", "slack"]


def test_sources_link_to_the_web_page_when_its_address_is_set(
    engine: Engine, settings: Settings, slack: FakeSlack
) -> None:
    web = settings.model_copy(update={"web_base_url": "https://docs.example.test/"})

    deliver(start(engine, web), mention())

    cited = [c["chunk_id"] for c in traces(engine)[0].retrieved_chunks if c["cited"]]
    [reply] = slack.sent("chat.update")
    assert links(reply)
    assert set(links(reply)) == {f"https://docs.example.test/?passage={c}" for c in cited}
    with pytest.raises(ValueError, match="web_base_url"):
        Settings(_env_file=None, database_url="unused", web_base_url="docs.example.test")


def test_i_dont_know_gives_the_reason_and_the_closest_passages(
    engine: Engine, settings: Settings, slack: FakeSlack
) -> None:
    deliver(start(engine, settings), mention(f"<@UBOT> {FAR_QUESTION}"))

    [reply] = slack.sent("chat.update")
    headline, reason, closest = (block["text"]["text"] for block in reply["blocks"][:3])
    assert headline == "*I don't know.* The documents do not cover this."
    assert reason == TOO_FAR
    assert closest == "*Closest passages.* None of these answers the question."
    shown = sources(reply)
    assert 2 <= len(shown) <= 3
    assert [line.split()[0] for line, _ in shown] == ["1.", "2.", "3."][: len(shown)]
    assert all(quote for _, quote in shown)
    assert reply["text"] == "I don't know. The documents do not cover this."
    [trace] = traces(engine)
    assert (trace.channel, trace.outcome) == ("slack", "unknown")


def test_a_message_delivered_twice_is_answered_once(
    engine: Engine, settings: Settings, slack: FakeSlack
) -> None:
    app = start(engine, settings)

    deliver(app, mention())
    deliver(app, mention())  # Slack sends it again
    deliver(app, mention(), delivery="Ev2")  # an edit can raise a second event for it

    assert len(slack.sent("chat.postMessage")) == len(slack.sent("chat.update")) == 1
    assert len(traces(engine)) == 1


def test_edits_bots_and_unmentioned_channel_messages_are_left_alone(
    engine: Engine, settings: Settings, slack: FakeSlack
) -> None:
    app = start(engine, settings)

    deliver(app, direct(ts="1.1", bot_id="B2"))
    deliver(app, direct(ts="2.1", subtype="message_changed"), delivery="Ev2")
    deliver(app, direct(ts="3.1", channel_type="channel"), delivery="Ev3")
    deliver(app, mention(ts="4.1", bot_id="B2"), delivery="Ev4")

    assert slack.messages() == []
    assert traces(engine) == []


@pytest.mark.parametrize(
    ("text", "said"),
    [("<@UBOT>", slack_bot.EMPTY), ("<@UBOT> " + "why " * 600, slack_bot.TOO_LONG)],
)
def test_a_message_that_cannot_be_asked_gets_a_hint(
    engine: Engine, settings: Settings, slack: FakeSlack, text: str, said: str
) -> None:
    deliver(start(engine, settings), mention(text))

    assert [(m["thread_ts"], m["text"]) for m in slack.messages()] == [("100.1", said)]
    assert traces(engine) == []


@pytest.mark.parametrize(
    ("error", "said"),
    [
        (ClaudeError("Could not reach Claude."), "Could not reach Claude."),
        (RuntimeError("internal detail"), slack_bot.FAILED),
    ],
)
def test_a_failure_is_said_plainly_and_traced(
    engine: Engine, settings: Settings, slack: FakeSlack, error: Exception, said: str
) -> None:
    deliver(start(engine, settings, Recorder(error)), mention())

    [reply] = slack.sent("chat.update")
    assert reply["text"] == said
    assert "internal detail" not in json.dumps(slack.calls)
    assert "Traceback" not in json.dumps(slack.calls)
    [trace] = traces(engine)
    assert (trace.channel, trace.outcome) == ("slack", "error")


def test_search_being_down_is_said_plainly(
    engine: Engine, settings: Settings, slack: FakeSlack
) -> None:
    class Down(FakeEmbedder):
        def embed_query(self, text: str):
            raise EmbeddingError("Voyage replied 500")

    deliver(start(engine, settings, embedder=Down(settings.embedding_dim)), mention())

    assert [reply["text"] for reply in slack.sent("chat.update")] == [slack_bot.SEARCH_DOWN]


def test_the_database_being_down_is_said_plainly(settings: Settings, slack: FakeSlack) -> None:
    nowhere = create_engine(
        "postgresql+psycopg://x:x@127.0.0.1:1/x", connect_args={"connect_timeout": 2}
    )
    embedder = FakeEmbedder(settings.embedding_dim)
    pipeline = AnswerPipeline(nowhere, embedder, FakeAnswerer(), settings)

    deliver(create_app(Assistant(pipeline), "xoxb-test", process_before_response=True), mention())

    assert [reply["text"] for reply in slack.sent("chat.update")] == [slack_bot.DATABASE_DOWN]


def test_a_reply_slack_refuses_does_not_leave_the_placeholder(
    engine: Engine, settings: Settings, slack: FakeSlack
) -> None:
    slack.refuse["chat.update"] = ["invalid_blocks"]

    deliver(start(engine, settings), mention())

    assert slack.sent("chat.update")[-1]["text"] == slack_bot.FAILED


def test_the_saved_settings_apply_from_the_next_question(
    engine: Engine, settings: Settings, slack: FakeSlack
) -> None:
    answerer = Recorder()
    app = start(engine, settings, answerer)

    with Session(engine) as session:
        answer_settings.save(session, Tuning("claude-sonnet-5-5", 0.0, 1), "fake-words-v1")
    deliver(app, mention())
    with Session(engine) as session:
        answer_settings.save(session, Tuning("claude-sonnet-5-5", 0.99, 1), "fake-words-v1")
    deliver(app, mention(ts="101.1"), delivery="Ev2")

    assert answerer.asked == [(QUESTION, 1, "claude-sonnet-5-5")]  # the second was too far
    assert slack.sent("chat.update")[1]["blocks"][1]["text"]["text"] == TOO_FAR


def test_text_from_documents_stays_text_and_is_kept_short() -> None:
    quote = "Ask <!channel> & *everyone*.\n" + "Then wait a while. " * 40
    passage = Citation(
        marker=1,
        chunk_id=uuid.uuid4(),
        document_id=uuid.uuid4(),
        document_title="Rules <@U1>",
        page=4,
        heading=None,
        quote=quote,
        start_offset=0,
        end_offset=len(quote),
    )
    answer = Answer(
        status="answered",
        question=Question(text="q"),
        sentences=[Sentence(text="Ask <!channel> & wait. " * 200, markers=[1])],
        citations=[passage],
        trace=TraceSummary(
            cost_usd=0, latency_ms=StageLatency(embed=0, retrieve=0, generate=0, check=0)
        ),
    )

    message = answer_message(answer, [], None)

    sections = [b["text"] for b in message["blocks"] if b["type"] == "section"]
    assert len(sections) > 1
    assert all(s["type"] == "plain_text" and len(s["text"]) <= SECTION_LIMIT for s in sections)
    assert "<!channel>" not in message["text"] and "&lt;!channel&gt; &amp;" in message["text"]
    [(line, shown)] = sources(message)
    assert line == "[1] Rules <@U1>, page 4"
    assert shown.startswith("Ask <!channel> & *everyone*. Then wait")
    assert shown.endswith("…") and len(shown) <= QUOTE_LIMIT + 1


def test_a_question_is_read_as_the_person_meant_it() -> None:
    text = (
        "<@UBOT>: is <https://example.test/a|the form> &amp; <mailto:hr@example.test> needed "
        "in <#C2|depots>, <@U2>?"
    )

    assert question_from(text, "UBOT") == "is the form & hr@example.test needed in #depots, ?"


def with_tokens(settings: Settings, bot: str | None, app: str | None) -> Settings:
    values = {"slack_bot_token": bot, "slack_app_token": app}
    return Settings.model_validate(settings.model_dump() | values)


@pytest.mark.parametrize(
    ("bot", "app", "said"),
    [
        (None, None, "SLACK_BOT_TOKEN and SLACK_APP_TOKEN are not set"),
        ("xoxb-1", None, "SLACK_APP_TOKEN is not set"),
        (None, "xapp-1", "SLACK_BOT_TOKEN is not set"),
    ],
)
def test_the_bot_does_not_start_without_its_tokens(
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    bot: str | None,
    app: str | None,
    said: str,
) -> None:
    configured = with_tokens(settings, bot, app)
    monkeypatch.setattr("app.cli.get_settings", lambda: configured)

    with pytest.raises(SlackError, match=said):
        tokens(configured)
    assert main(["slack"]) == 2
    assert said in capsys.readouterr().err


@pytest.mark.parametrize("refused", [None, "bot", "app"])
def test_cited_slack_connects_or_says_which_token_was_refused(
    engine: Engine,
    database_url: URL,
    settings: Settings,
    slack: FakeSlack,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    refused: str | None,
) -> None:
    started: list[str] = []

    class Handler:
        """Stands in for the Socket Mode connection."""

        def __init__(self, app: App, app_token: str) -> None:
            self.app_token = app_token

        def start(self) -> None:
            if refused == "app":
                response = slack._response("apps.connections.open", ok=False, error="invalid_auth")
                raise SlackApiError("refused", response)
            started.append(self.app_token)

    monkeypatch.setattr(slack_bot, "SocketModeHandler", Handler)
    if refused == "bot":
        slack.refuse["auth.test"] = ["invalid_auth"]
    configured = with_tokens(settings, "xoxb-1", "xapp-1")
    monkeypatch.setattr("app.cli.get_settings", lambda: configured)

    with using_database(database_url):
        code = main(["slack", "--fake"])

    if refused:
        assert code == 2 and started == []
        assert f"SLACK_{refused.upper()}_TOKEN" in capsys.readouterr().err
    else:
        assert code == 0 and started == ["xapp-1"]


def test_the_manifest_asks_for_no_more_than_the_bot_needs() -> None:
    manifest = yaml.safe_load(
        (BACKEND.parent / "slack" / "manifest.yaml").read_text(encoding="utf-8")
    )

    assert manifest["settings"]["socket_mode_enabled"] is True
    assert manifest["features"]["app_home"]["messages_tab_read_only_enabled"] is False
    assert sorted(manifest["oauth_config"]["scopes"]["bot"]) == [
        "app_mentions:read",
        "chat:write",
        "im:history",
    ]
    assert sorted(manifest["settings"]["event_subscriptions"]["bot_events"]) == [
        "app_mention",
        "message.im",
    ]
