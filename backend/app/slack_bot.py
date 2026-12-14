"""The Slack bot: it answers when mentioned in a channel and in direct messages, always in a
thread, with the same pipeline and saved settings as the web page.

It connects out to Slack (Socket Mode), so it needs no public address.
"""

import html
import logging
import re
import threading
from collections import OrderedDict
from collections.abc import Hashable
from typing import Any

from slack_bolt import App, BoltContext
from slack_bolt.adapter.socket_mode import SocketModeHandler
from slack_bolt.error import BoltError
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app import answer_settings
from app.access import slack_reader
from app.answer import AnswerPipeline, Tuning, build_pipeline
from app.claude import ClaudeError
from app.config import Settings
from app.db import get_engine
from app.embeddings import EmbeddingError
from app.slack_blocks import SEARCHING, Message, answer_message, notice, unknown_message

logger = logging.getLogger(__name__)

# The same limit as a question asked on the web page.
QUESTION_LIMIT = 2000
EMPTY = "Ask me a question about your team's documents."
TOO_LONG = f"That question is too long. Keep it under {QUESTION_LIMIT:,} characters."
SEARCH_DOWN = "Search is unavailable at the moment. Try again shortly."
DATABASE_DOWN = "The database is not reachable. Try again shortly."
FAILED = "Something went wrong, so there is no answer this time. Try asking again."

# Messages with any other subtype are edits, deletions, joins and the like, not questions.
_QUESTION_SUBTYPES = (None, "file_share", "thread_broadcast")
# How Slack writes mentions, channels and links inside a message: <...>.
_ANGLED = re.compile(r"<([^<>]*)>")


class SlackError(Exception):
    """The bot cannot start. The message is safe to show."""


class _Seen:
    """The most recent messages taken up, so that one delivered twice is answered once."""

    def __init__(self, limit: int = 1000) -> None:
        self._keys: OrderedDict[Hashable, None] = OrderedDict()
        self._limit = limit
        self._lock = threading.Lock()  # Bolt answers on several threads

    def first_time(self, key: Hashable) -> bool:
        with self._lock:
            if key in self._keys:
                return False
            self._keys[key] = None
            if len(self._keys) > self._limit:
                self._keys.popitem(last=False)
            return True


class Assistant:
    def __init__(self, pipeline: AnswerPipeline) -> None:
        self.pipeline = pipeline
        self._seen = _Seen()

    def handle(self, event: dict[str, Any], client: WebClient, bot_user_id: str | None) -> None:
        """Reply in a thread to one mention or direct message."""
        if event.get("bot_id") or event.get("subtype") not in _QUESTION_SUBTYPES:
            return  # other bots, ourselves included, are not answered
        channel, ts = event["channel"], event["ts"]
        # Keyed by the message, not the delivery: an edit can raise a second mention event.
        if not self._seen.first_time((channel, ts)):
            return
        thread = event.get("thread_ts") or ts

        question = question_from(event.get("text") or "", bot_user_id)
        if not question or len(question) > QUESTION_LIMIT:
            hint = TOO_LONG if question else EMPTY
            client.chat_postMessage(channel=channel, thread_ts=thread, **notice(hint))
            return

        placeholder = client.chat_postMessage(
            channel=channel, thread_ts=thread, **notice(SEARCHING)
        )
        reply = self.reply(question, event.get("user"))
        try:
            client.chat_update(channel=channel, ts=placeholder["ts"], **reply)
        except SlackApiError:
            logger.exception("Slack would not take the reply")
            client.chat_update(channel=channel, ts=placeholder["ts"], **notice(FAILED))

    def reply(self, question: str, slack_user_id: str | None) -> Message:
        """The message that answers one question, from the documents the asker may read: those
        of the demo person their Slack user id is linked to, or else "Everyone" alone (D12).
        It does not raise: a failure is said plainly here and logged in full on the server."""
        try:
            with Session(self.pipeline.engine) as session:
                reader = slack_reader(session, slack_user_id)
            outcome = self.pipeline.ask(
                question, channel="slack", reader=reader, tuning=self.tuning()
            )
            result = outcome.result
            render = answer_message if result.status == "answered" else unknown_message
            return render(result, outcome.hits, self.pipeline.settings.web_base_url)
        except ClaudeError as error:
            logger.error("Answering failed: %s", error)
            return notice(str(error))
        except EmbeddingError as error:
            logger.error("Search failed: %s", error)
            return notice(SEARCH_DOWN)
        except OperationalError as error:
            logger.error("The database could not be reached: %s", type(error.orig).__name__)
            return notice(DATABASE_DOWN)
        except Exception:
            logger.exception("A question from Slack failed")
            return notice(FAILED)

    def tuning(self) -> Tuning:
        """What was saved on the Settings screen, read for each question so changes apply."""
        with Session(self.pipeline.engine) as session:
            return answer_settings.current(
                session, self.pipeline.settings, self.pipeline.embedder.model
            )


def question_from(text: str, bot_user_id: str | None) -> str:
    """A message as the person meant it: without the mention of the bot, and with links,
    channels and entities turned back into words."""

    def plain(match: re.Match[str]) -> str:
        target, _, label = match[1].partition("|")
        if target.startswith("@"):  # a person, or the bot itself
            return "" if target[1:] == bot_user_id or not label else f"@{label}"
        if target.startswith("#"):
            return f"#{label}" if label else ""
        if target.startswith("!"):  # @here, @channel and user groups
            return label
        return label or target.removeprefix("mailto:")

    words = html.unescape(_ANGLED.sub(plain, text)).split()
    return " ".join(words).lstrip(":, ")


def tokens(settings: Settings) -> tuple[str, str]:
    """The bot token and the app-level token, or an error naming whichever is missing."""
    wanted = {
        "SLACK_BOT_TOKEN": settings.slack_bot_token,
        "SLACK_APP_TOKEN": settings.slack_app_token,
    }
    if missing := [name for name, value in wanted.items() if value is None]:
        raise SlackError(
            f"{' and '.join(missing)} {'is' if len(missing) == 1 else 'are'} not set. "
            "Add to backend/.env: see 'Slack' in the README."
        )
    bot, app = (value.get_secret_value() for value in wanted.values())
    return bot, app


def create_app(
    assistant: Assistant, bot_token: str, *, process_before_response: bool = False
) -> App:
    """`process_before_response` makes an event finish before `dispatch` returns, for tests."""
    try:
        app = App(token=bot_token, process_before_response=process_before_response)
    except BoltError as error:
        raise SlackError("Slack rejected SLACK_BOT_TOKEN. Check it in backend/.env.") from error

    @app.event("app_mention")
    def mentioned(event: dict[str, Any], client: WebClient, context: BoltContext) -> None:
        assistant.handle(event, client, context.bot_user_id)

    @app.event("message")
    def messaged(event: dict[str, Any], client: WebClient, context: BoltContext) -> None:
        # Channel messages are answered only through a mention.
        if event.get("channel_type") == "im":
            assistant.handle(event, client, context.bot_user_id)

    return app


def run(settings: Settings) -> None:
    """Connect to Slack and answer until stopped."""
    bot_token, app_token = tokens(settings)
    assistant = Assistant(build_pipeline(get_engine(), settings))
    # Fail now, not on the first question, if the database is down or has no tables.
    assistant.tuning()

    handler = SocketModeHandler(create_app(assistant, bot_token), app_token)
    try:
        handler.start()  # does not return
    except SlackApiError as error:
        raise SlackError(
            f"Slack rejected SLACK_APP_TOKEN ({error.response['error']}). "
            "It is the app-level token, with the connections:write scope."
        ) from error
    except KeyboardInterrupt:
        handler.close()
