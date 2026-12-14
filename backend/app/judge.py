"""Grading an answer for the eval: a Claude judge, or a stand-in that only counts words."""

from dataclasses import dataclass
from typing import Literal, Protocol, get_args

import anthropic

from app.citations import content_words
from app.claude import structured_call
from app.config import Settings
from app.pricing import Usage

Verdict = Literal["correct", "partial", "wrong"]

JUDGE_PROMPT = """\
You grade one answer from a system that answers questions from a set of documents.

You are given the question, the answer expected by the person who wrote the question, the \
passage of the source document they wrote it from, and the system's answer. Grade the system's \
answer:
- "correct": it gives the key facts of the expected answer and says nothing that contradicts \
the passage. Extra detail that the passage does not contradict is fine.
- "partial": some key facts are right but an important one is missing, or right facts are mixed \
with a wrong one.
- "wrong": the key facts are missing or wrong, or it answers a different question.

Judge the facts, not the wording or the length. Give the reason in one or two plain sentences, \
then the verdict."""

JUDGE_SCHEMA = {
    "type": "object",
    "properties": {
        "reason": {"type": "string"},
        "verdict": {"type": "string", "enum": list(get_args(Verdict))},
    },
    "required": ["reason", "verdict"],
    "additionalProperties": False,
}


@dataclass(frozen=True)
class Judgement:
    verdict: Verdict | None  # None when the judge gave none
    reason: str
    model: str
    usage: Usage


@dataclass(frozen=True)
class Case:
    question: str
    expected_answer: str
    expected_passage: str
    answer: str


class Judge(Protocol):
    model: str

    def judge(self, case: Case) -> Judgement: ...


class ClaudeJudge:
    def __init__(self, client: anthropic.Anthropic, settings: Settings) -> None:
        self._client = client
        self._settings = settings
        self.model = settings.judge_model

    def judge(self, case: Case) -> Judgement:
        reply = structured_call(
            self._client,
            model=self.model,
            system=JUDGE_PROMPT,
            content=(
                f"<question>{case.question}</question>\n"
                f"<expected_answer>{case.expected_answer}</expected_answer>\n"
                f"<source_passage>{case.expected_passage}</source_passage>\n"
                f"<system_answer>{case.answer}</system_answer>"
            ),
            schema=JUDGE_SCHEMA,
            effort=self._settings.judge_effort,
            max_tokens=self._settings.judge_max_tokens,
            fallback=self.model in self._settings.server_fallback_models,
        )
        data = reply.data or {}
        verdict = data.get("verdict")
        if verdict not in get_args(Verdict):
            reason = f"The judge gave no verdict ({reply.stop_reason})."
            return Judgement(None, reason, reply.model, reply.usage)
        return Judgement(verdict, str(data.get("reason", "")), reply.model, reply.usage)


class FakeJudge:
    """Counts how many of the expected answer's words the answer has. It shows that the harness
    runs, and says nothing about quality."""

    model = "fake-judge-v1"

    def judge(self, case: Case) -> Judgement:
        expected = content_words(case.expected_answer)
        share = len(expected & content_words(case.answer)) / max(len(expected), 1)
        verdict: Verdict = "correct" if share >= 0.6 else "partial" if share >= 0.3 else "wrong"
        reason = f"Stand-in judge: {share:.0%} of the expected answer's words are in the answer."
        return Judgement(verdict, reason, self.model, Usage())
