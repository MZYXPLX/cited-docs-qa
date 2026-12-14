"""Access by group (D12, D16): the filter inside both searches, and every other way a document
could be seen, with the stand-in embedder and answerer."""

import json
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from conftest import SERVICE, using_database
from fastapi.testclient import TestClient
from sqlalchemy import URL, Engine, event, select
from sqlalchemy.orm import Session

from app import api, api_library
from app.access import EVERYONE, Reader, slack_reader
from app.answer import AnswerPipeline
from app.answerer import FakeAnswerer
from app.cli import main
from app.config import Settings, get_settings
from app.embeddings import FakeEmbedder
from app.ingest import Ingestor, ingest_path
from app.main import app
from app.models import Chunk, Document, Person, Trace, document_groups
from app.search import hybrid_search
from app.slack_bot import Assistant

SAM, ELENA, ADMIN = ({"X-Demo-Person": person} for person in ("sam", "elena", "mei"))
SALARY_QUESTION = "When is the annual salary review for depot managers?"
FILES = {
    "bicycles.md": "# Bicycles\n\nBicycles are kept in the shed beside gate two.\n",
    "salary-bands.md": (
        "# Salary bands\n\nThe annual salary review for depot managers takes place every "
        "March. Each band rises by four per cent.\n"
    ),
    "salary-notes.md": (
        "# Salary notes\n\nNotes from the annual salary review of depot managers: the review "
        "panel meets in the training room.\n"
    ),
}


@dataclass
class Library:
    client: TestClient
    engine: Engine
    embedder: FakeEmbedder
    pipeline: AnswerPipeline
    ids: dict[str, str]  # file name to document id

    def get(self, path: str, person: dict[str, str] = SAM) -> Any:
        """The reply, or its status when it is not a 200."""
        response = self.client.get(path, headers=person)
        return response.json() if response.status_code == 200 else response.status_code

    def ask(self, question: str, person: dict[str, str]) -> dict:
        response = self.client.post("/ask", json={"question": question}, headers=person)
        assert response.status_code == 200, response.text
        return response.json()


@pytest.fixture
def library(
    engine: Engine, settings: Settings, database_url: URL, tmp_path: Path
) -> Iterator[Library]:
    """Bicycles for everyone; the salary documents for managers."""
    embedder = FakeEmbedder(settings.embedding_dim)
    ingestor = Ingestor(engine, embedder, settings)
    for name, text in FILES.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
        groups = ["managers"] if name.startswith("salary") else None
        list(ingest_path(ingestor, tmp_path / name, groups=groups))
    with Session(engine) as session:
        ids = {
            Path(document.source).name: str(document.id)
            for document in session.scalars(select(Document))
        }
    pipeline = AnswerPipeline(engine, embedder, FakeAnswerer(), settings)
    with using_database(database_url):
        app.dependency_overrides.update(
            {
                get_settings: lambda: settings,
                api.get_pipeline: lambda: pipeline,
                api_library.get_ingestor: lambda: ingestor,
            }
        )
        try:
            with TestClient(app) as client:
                yield Library(client, engine, embedder, pipeline, ids)
        finally:
            app.dependency_overrides.clear()


def titles(documents: object) -> set[str]:
    assert isinstance(documents, list)
    return {document["title"] for document in documents}


# The searches


def test_both_searches_filter_inside_their_own_sql(library: Library) -> None:
    statements: list[str] = []

    def record(conn: object, cursor: object, statement: str, *args: object) -> None:
        statements.append(statement)

    driver = Reader("sam", "Sam Okafor", ("everyone", "drivers"))
    event.listen(library.engine, "before_cursor_execute", record)
    try:
        with Session(library.engine) as session:
            result = hybrid_search(
                session,
                library.embedder,
                "salary review bicycles",
                reader=driver,
                limit=5,
                candidates=20,
                rrf_k=60,
            )
    finally:
        event.remove(library.engine, "before_cursor_execute", record)

    vector = next(s for s in statements if "<=>" in s)
    full_text = next(s for s in statements if "ts_rank_cd" in s)
    assert "document_groups" in vector and "document_groups" in full_text
    # The salary documents match better, yet the bicycles passage ranks first in both: each
    # ranking only ever held what Sam may read.
    [hit] = result.hits
    assert hit.title == "Bicycles"
    assert (hit.vector_rank, hit.text_rank) == (1, 1)


def test_the_vector_search_finds_readable_passages_behind_many_hidden_ones(
    library: Library, settings: Settings, tmp_path: Path
) -> None:
    ingestor = Ingestor(library.engine, library.embedder, settings)
    for number in range(30):
        hidden = tmp_path / f"salary-{number}.md"
        hidden.write_text(f"# Salary {number}\n\nSalary review number {number}.\n", "utf-8")
        list(ingest_path(ingestor, hidden, groups=["managers"]))

    with Session(library.engine) as session:
        result = hybrid_search(
            session,
            library.embedder,
            "salary review bicycles",
            reader=Reader("sam", "Sam Okafor", ("everyone", "drivers")),
            limit=5,
            candidates=5,
            rrf_k=60,
        )

    # Far more than `candidates` hidden passages are closer, and still one is returned.
    assert [hit.title for hit in result.hits] == ["Bicycles"]


def test_a_document_with_no_group_is_read_by_no_one(library: Library) -> None:
    bicycles = library.ids["bicycles.md"]
    assert (
        library.client.put(
            f"/access/documents/{bicycles}", json={"groupIds": []}, headers=ADMIN
        ).json()["groupIds"]
        == []
    )

    with Session(library.engine) as session:
        found = hybrid_search(
            session,
            library.embedder,
            "Where are bicycles kept?",
            reader=SERVICE,
            limit=5,
            candidates=20,
            rrf_k=60,
        )
    assert "Bicycles" not in {hit.title for hit in found.hits}
    for person in (SAM, ELENA, ADMIN):
        assert "Bicycles" not in titles(library.get("/documents", person))
    # The administrator still sees it on the Access screen, to give it a group again.
    access = library.get("/access", ADMIN)
    assert isinstance(access, dict)
    assert {d["title"]: d["groupIds"] for d in access["documents"]}["Bicycles"] == []


# Everything else that shows a document


def test_the_library_and_its_passages_are_shown_only_to_those_who_may_read_them(
    library: Library,
) -> None:
    assert titles(library.get("/documents")) == {"Bicycles"}
    assert titles(library.get("/documents", ELENA)) == {"Bicycles", "Salary bands", "Salary notes"}
    overview = library.get("/overview/ask")
    assert isinstance(overview, dict) and titles(overview["documents"]) == {"Bicycles"}

    hidden = library.ids["salary-bands.md"]
    assert library.get(f"/documents/{hidden}/chunks") == 404
    assert isinstance(library.get(f"/documents/{hidden}/chunks", ELENA), list)


def test_a_passage_the_person_cannot_read_is_not_found(library: Library) -> None:
    answer = library.ask(SALARY_QUESTION, ELENA)
    chunk = answer["citations"][0]["chunkId"]

    hidden = library.client.get(f"/passages/{chunk}", headers=SAM)
    missing = library.client.get(f"/passages/{uuid.uuid4()}", headers=SAM)

    # The same reply as for a passage that never existed, so that its existence is not told.
    assert (
        (hidden.status_code, hidden.json())
        == (missing.status_code, missing.json())
        == (
            404,
            {"detail": "No such passage. Its document may have changed since."},
        )
    )
    assert library.client.get(f"/passages/{chunk}", headers=ELENA).status_code == 200


def test_i_dont_know_offers_only_passages_the_person_may_read(library: Library) -> None:
    refusal = library.ask("Which volcano erupted on the salary review moon?", SAM)

    assert refusal["status"] == "unknown"
    assert {passage["documentTitle"] for passage in refusal["closest"]} <= {"Bicycles"}


def test_each_person_sees_their_own_traces_and_the_administrator_sees_all(
    library: Library,
) -> None:
    library.ask("Where are bicycles kept?", SAM)
    library.ask(SALARY_QUESTION, ELENA)
    library.pipeline.ask("Where are bicycles kept?", channel="eval", reader=SERVICE)

    mine = library.get("/traces")
    hers = library.get("/traces", ELENA)
    assert [t["question"] for t in mine] == ["Where are bicycles kept?"]
    assert [t["question"] for t in hers] == [SALARY_QUESTION]
    assert len(library.get("/traces", ADMIN)) == 2  # the eval's is listed only when asked for
    assert len(library.get("/traces?channel=eval", ADMIN)) == 1

    assert library.get(f"/traces/{hers[0]['traceId']}") == 404
    assert library.get(f"/traces/{hers[0]['traceId']}", ADMIN)["question"] == SALARY_QUESTION
    assert library.get("/traces/summary?period=today")["questions"] == 1
    assert library.get("/traces/summary?period=today", ADMIN)["questions"] == 2


def test_a_trace_leaves_out_passages_its_person_can_no_longer_read(library: Library) -> None:
    def shown(person: dict[str, str]) -> set[str]:
        detail = library.get(f"/traces/{trace['traceId']}", person)
        return {passage["documentTitle"] for passage in detail["retrieved"]}

    library.ask(SALARY_QUESTION, ELENA)
    [trace] = library.get("/traces", ELENA)
    assert "Salary bands" in shown(ELENA)

    salary = library.ids["salary-bands.md"]
    library.client.put(f"/access/documents/{salary}", json={"groupIds": ["people"]}, headers=ADMIN)

    assert "Salary bands" not in shown(ELENA)
    assert "Salary bands" in shown(ADMIN)


# Who is asking, and who may change what


def test_the_demo_switcher_lists_the_people_but_not_the_service_person(
    library: Library,
) -> None:
    people = library.get("/people")

    assert isinstance(people, dict)
    assert people["defaultPersonId"] == "sam"
    assert people["groups"][0] == {"groupId": EVERYONE, "name": "Everyone"}
    listed = {p["personId"]: p for p in people["people"]}
    assert "eval" not in listed
    assert [p for p in listed if listed[p]["isAdmin"]] == ["mei"]
    assert listed["tom"]["groupIds"] == [EVERYONE]
    assert library.get("/documents", {"X-Demo-Person": "nobody"}) == 400
    assert library.get("/documents", {"X-Demo-Person": "eval"}) == 400


def test_only_the_administrator_may_change_who_reads_what(library: Library) -> None:
    bicycles = library.ids["bicycles.md"]
    wanted = {"groupIds": ["drivers", "managers"]}

    refused = library.client.put(f"/access/documents/{bicycles}", json=wanted, headers=SAM)
    changed = library.client.put(f"/access/documents/{bicycles}", json=wanted, headers=ADMIN)

    assert refused.status_code == 403
    assert refused.json()["detail"].startswith("Only an administrator can change this.")
    assert changed.json()["groupIds"] == ["drivers", "managers"]
    assert "Bicycles" in titles(library.get("/documents", SAM))
    assert "Bicycles" not in titles(library.get("/documents", {"X-Demo-Person": "tom"}))

    put = library.client.put
    assert (
        put(f"/access/documents/{bicycles}", json={"groupIds": ["x"]}, headers=ADMIN).status_code
        == 400
    )
    assert put(f"/access/documents/{uuid.uuid4()}", json=wanted, headers=ADMIN).status_code == 404


def test_an_upload_joins_everyone_and_only_the_administrator_may_choose_its_groups(
    library: Library,
) -> None:
    def upload(name: str, person: dict[str, str], **form: object) -> int:
        files = {"file": (name, b"# Gate codes\n\nThe gate code changes every month.")}
        return library.client.post("/documents", files=files, data=form, headers=person).status_code

    assert upload("gates.md", SAM) == 202
    assert upload("locked.md", SAM, groups=["it"]) == 403
    assert upload("locked.md", ADMIN, groups=["nonsense"]) == 400
    assert upload("locked.md", ADMIN, groups=["it"]) == 202

    access = library.get("/access", ADMIN)
    assert isinstance(access, dict)
    groups = {d["source"]: d["groupIds"] for d in access["documents"]}
    assert (groups["gates.md"], groups["locked.md"]) == ([EVERYONE], ["it"])


PAY_RISES = b"# Pay rises\n\nDepot managers' pay rises by six per cent in April.\n"


def upload(library: Library, person: dict[str, str], text: bytes, **form: object) -> dict:
    files = {"file": ("pay.md", text)}
    response = library.client.post("/documents", files=files, data=form, headers=person)
    assert response.status_code == 202, response.text
    return response.json()  # the test client has indexed it by now


def stored(library: Library, document_id: str) -> tuple[str | None, list[str], list[str]]:
    """A document's text, passages and groups, as the database holds them."""
    with Session(library.engine) as session:
        document = session.get_one(Document, uuid.UUID(document_id))
        passages = session.scalars(
            select(Chunk.text).where(Chunk.document_id == document.id).order_by(Chunk.ordinal)
        )
        return document.content, list(passages), sorted(group.id for group in document.groups)


def test_an_upload_never_changes_or_reveals_a_document_the_person_cannot_read(
    library: Library,
) -> None:
    hidden = upload(library, ADMIN, PAY_RISES, groups=["managers"])["documentId"]
    before = stored(library, hidden)

    # The same name and even the same text: still a new document, as for a name never used.
    mine = upload(library, SAM, PAY_RISES)
    again = upload(library, SAM, b"# Pay day\n\nPay day is the last Friday of the month.\n")

    assert stored(library, hidden) == before
    assert before[2] == ["managers"]
    assert mine["documentId"] != hidden
    assert mine["status"] == "processing"
    assert again["documentId"] == mine["documentId"]  # his own copy, which he may read
    assert stored(library, mine["documentId"])[2] == [EVERYONE]

    listed = library.client.get("/documents", headers=SAM).text
    assert hidden not in listed + str(mine) + str(again)
    assert "Pay rises" not in listed
    assert [d["documentId"] for d in json.loads(listed) if d["source"] == "pay.md"] == [
        mine["documentId"]
    ]
    passages = library.client.get(f"/documents/{mine['documentId']}/chunks", headers=SAM).text
    assert "last Friday" in passages and "six per cent" not in passages


def test_replacing_a_document_the_person_may_read_keeps_its_groups(library: Library) -> None:
    shared = upload(library, ADMIN, PAY_RISES, groups=["drivers", "managers"])["documentId"]

    replaced = upload(library, SAM, PAY_RISES.replace(b"six", b"five"))

    assert replaced["documentId"] == shared
    content, passages, groups = stored(library, shared)
    assert "five per cent" in str(content) and "five per cent" in passages[0]
    assert groups == ["drivers", "managers"]


def test_the_administrator_replaces_a_document_of_that_name_even_one_no_one_reads(
    library: Library,
) -> None:
    first = upload(library, ADMIN, PAY_RISES, groups=["managers"])["documentId"]
    library.client.put(f"/access/documents/{first}", json={"groupIds": []}, headers=ADMIN)

    again = upload(library, ADMIN, PAY_RISES.replace(b"six", b"seven"))

    assert again["documentId"] == first
    content, _, groups = stored(library, first)
    assert "seven per cent" in str(content) and groups == []
    with Session(library.engine) as session:
        named = session.scalars(select(Document.id).where(Document.source.endswith("/pay.md")))
        assert len(list(named)) == 1


def test_the_access_screen_shows_each_person_only_what_they_may_read(library: Library) -> None:
    mine = library.get("/access")
    everything = library.get("/access", ADMIN)
    assert isinstance(mine, dict) and isinstance(everything, dict)
    assert [g["groupId"] for g in mine["groups"]] == [
        EVERYONE,
        "drivers",
        "managers",
        "people",
        "it",
    ]
    assert titles(mine["documents"]) == {"Bicycles"}
    assert titles(everything["documents"]) == {"Bicycles", "Salary bands", "Salary notes"}

    assert library.get("/access/people/elena/documents") == 403
    assert library.get("/access/people/sam/documents") == [library.ids["bicycles.md"]]
    readable = library.get("/access/people/elena/documents", ADMIN)
    assert isinstance(readable, list) and len(readable) == 3
    assert library.get("/access/people/eval/documents", ADMIN) == 404


def test_saving_settings_is_for_the_administrator_alone(library: Library) -> None:
    wanted = {"model": "claude-haiku-5-5", "confidenceThreshold": 0.5, "topK": 5}

    assert library.client.put("/settings", json=wanted, headers=ELENA).status_code == 403
    assert library.client.put("/settings", json=wanted, headers=ADMIN).status_code == 200
    assert isinstance(library.get("/settings"), dict)  # anyone may look


# Slack, the eval and the command line


def test_a_slack_user_asks_as_their_person_or_else_as_everyone(library: Library) -> None:
    assistant = Assistant(library.pipeline)

    stranger = assistant.reply(SALARY_QUESTION, "U-STRANGER")
    with Session(library.engine) as session:
        assert slack_reader(session, "U-STRANGER").group_ids == (EVERYONE,)
        elena = session.get_one(Person, "elena")
        elena.slack_user_id = "U-ELENA"
        session.commit()
    linked = assistant.reply(SALARY_QUESTION, "U-ELENA")

    assert stranger["text"].startswith("I don't know.")
    assert "Salary bands" not in str(stranger)
    assert "every March" in str(linked)
    with Session(library.engine) as session:
        asked = session.scalars(select(Trace.person_id).order_by(Trace.created_at)).all()
    assert asked == [None, "elena"]


def test_cited_people_links_a_slack_user(
    library: Library, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["people", "--link", "elena", "U123"]) == 0
    assert main(["people", "--link", "ruth", "U123"]) == 0  # moved, not shared

    out = capsys.readouterr().out
    assert "Slack user U123 now asks as Ruth Kamara." in out
    with Session(library.engine) as session:
        linked = session.scalars(select(Person.id).where(Person.slack_user_id == "U123")).all()
    assert linked == ["ruth"]
    assert main(["people", "--link", "eval", "U9"]) == 2


def test_cited_ingest_gives_groups_and_refuses_unknown_ones(
    library: Library, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "hr"
    folder.mkdir()
    (folder / "pay.md").write_text("# Pay\n\nPay day is the last Friday.", encoding="utf-8")

    assert main(["--embedder", "fake", "ingest", str(folder), "--group", "nobody"]) == 2
    assert "No such group: nobody." in capsys.readouterr().err
    assert main(["--embedder", "fake", "ingest", str(folder), "--group", "people"]) == 0
    assert main(["--embedder", "fake", "ask", "When is pay day?", "--as", "sam", "--fake"]) == 0
    assert "I don't know." in capsys.readouterr().out

    with Session(library.engine) as session:
        groups = session.execute(
            select(document_groups.c.group_id)
            .join(Document, Document.id == document_groups.c.document_id)
            .where(Document.title == "Pay")
        ).scalars()
        assert list(groups) == ["people"]
