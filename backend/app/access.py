"""Who is asking, and which documents they may read (D12, D16).

There is no sign-in. The web page names a demo person in a header, a Slack user maps to one by
Slack user id, and the eval and the command line ask as the service person. A person reads a
document only if they share a group with it, so a document with no group is read by no one.

The test is `visible_to`, which goes inside the SQL of every query that reads documents or
passages (rule 3): rows a person may not read are never fetched, so nothing has to be filtered
out afterwards.
"""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import ColumnElement, delete, exists, insert, select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_session
from app.models import Group, Person, document_groups

EVERYONE = "everyone"
HEADER = "X-Demo-Person"


@dataclass(frozen=True)
class Reader:
    """Whose access a request runs with."""

    person_id: str | None  # None for a Slack user who is not one of the people
    name: str
    group_ids: tuple[str, ...]
    is_admin: bool = False


def visible_to(reader: Reader, document_id: ColumnElement[uuid.UUID]) -> ColumnElement[bool]:
    """True for a document that shares a group with the reader. For a WHERE clause."""
    return exists().where(
        document_groups.c.document_id == document_id,
        document_groups.c.group_id.in_(reader.group_ids),
    )


def _reader(person: Person) -> Reader:
    groups = tuple(group.id for group in person.groups)
    return Reader(person.id, person.name, groups, person.is_admin)


def find_reader(session: Session, person_id: str) -> Reader | None:
    person = session.get(Person, person_id)
    return None if person is None else _reader(person)


def service_reader(session: Session, settings: Settings) -> Reader:
    """The reader the eval and the command line ask as."""
    reader = find_reader(session, settings.service_person)
    if reader is None:
        raise ValueError(
            f"There is no person '{settings.service_person}' (SERVICE_PERSON). "
            "Run: uv run alembic upgrade head"
        )
    return reader


def slack_reader(session: Session, slack_user_id: str | None) -> Reader:
    """The person a Slack user is linked to, or else "Everyone" alone (D12)."""
    if slack_user_id:
        person = session.scalar(select(Person).where(Person.slack_user_id == slack_user_id))
        if person is not None:
            return _reader(person)
    return Reader(None, "Slack user", (EVERYONE,))


def group_ids(session: Session) -> list[str]:
    return list(session.scalars(select(Group.id).order_by(Group.position)))


def unknown_groups(session: Session, wanted: Sequence[str]) -> list[str]:
    known = set(group_ids(session))
    return [group_id for group_id in wanted if group_id not in known]


def set_document_groups(session: Session, document_id: uuid.UUID, wanted: Sequence[str]) -> None:
    """Make `wanted` the document's groups. With none, no one can read it."""
    session.execute(delete(document_groups).where(document_groups.c.document_id == document_id))
    rows = [
        {"document_id": document_id, "group_id": group_id} for group_id in dict.fromkeys(wanted)
    ]
    if rows:
        session.execute(insert(document_groups), rows)


# The API's side


def get_reader(
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    person: Annotated[
        str | None,
        Header(
            alias=HEADER,
            description="The demo person to ask as (not sign-in). Without it, the default one.",
        ),
    ] = None,
) -> Reader:
    wanted = person or settings.demo_person
    reader = find_reader(session, wanted)
    if reader is None or wanted == settings.service_person:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"There is no demo person '{wanted}'.")
    return reader


def require_admin(reader: Annotated[Reader, Depends(get_reader)]) -> Reader:
    if not reader.is_admin:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            f"Only an administrator can change this. You are viewing as {reader.name}.",
        )
    return reader
