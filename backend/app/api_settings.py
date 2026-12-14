"""The routes behind the Settings screen and the demo switcher: how questions are answered, who
can read what, and what is connected.

Anyone may look; only the administrator may change anything (D16). A person who is not the
administrator sees only the documents they may read, here as everywhere.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app import answer_settings, models
from app.access import (
    Reader,
    find_reader,
    get_reader,
    require_admin,
    set_document_groups,
    unknown_groups,
    visible_to,
)
from app.answer import Tuning
from app.api_library import shown_source
from app.config import ANSWER_MODEL_LABELS, Settings, get_settings
from app.db import get_session
from app.schemas import (
    About,
    AccessDocument,
    AccessGroup,
    AccessOverview,
    AnswerModel,
    AnswerSettings,
    AnswerSettingsOverview,
    ApiError,
    Connections,
    DemoPeople,
    DocumentGroups,
    Person,
    ServiceKey,
    SlackConnection,
)

router = APIRouter()

_ADMIN_ONLY = {status.HTTP_403_FORBIDDEN: {"model": ApiError}}
_KEYS = (
    ("ANTHROPIC_API_KEY", "Claude, for answers", "anthropic_api_key"),
    ("VOYAGE_API_KEY", "Voyage, for search", "voyage_api_key"),
    ("SLACK_BOT_TOKEN", "Slack bot", "slack_bot_token"),
    ("SLACK_APP_TOKEN", "Slack connection", "slack_app_token"),
)


def _in_force(session: Session, settings: Settings) -> AnswerSettings:
    model = answer_settings.embedding_model_in_use(settings)
    tuning = answer_settings.current(session, settings, model)
    return AnswerSettings(
        model=tuning.model, confidence_threshold=tuning.threshold, top_k=tuning.top_k
    )


def _offered(settings: Settings, model: str) -> AnswerModel:
    name, note = ANSWER_MODEL_LABELS.get(model, (model, ""))
    if model == settings.answer_model:
        note = f"The default. {note}".strip()
    return AnswerModel(model_id=model, name=name, note=note)


@router.get("/settings", operation_id="getAnswerSettings")
def get_answer_settings(
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AnswerSettingsOverview:
    return AnswerSettingsOverview(
        settings=_in_force(session, settings),
        models=[_offered(settings, model) for model in settings.answer_models],
    )


@router.put(
    "/settings",
    operation_id="saveAnswerSettings",
    responses={status.HTTP_400_BAD_REQUEST: {"model": ApiError}, **_ADMIN_ONLY},
)
def save_answer_settings(
    wanted: AnswerSettings,
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    _: Annotated[Reader, Depends(require_admin)],
) -> AnswerSettings:
    """Replies with the settings as stored, which apply from the next question on."""
    if wanted.model not in settings.answer_models:
        offered = ", ".join(settings.answer_models)
        raise HTTPException(400, f"Unknown model '{wanted.model}'. Choose one of: {offered}.")
    answer_settings.save(
        session,
        Tuning(wanted.model, wanted.confidence_threshold, wanted.top_k),
        answer_settings.embedding_model_in_use(settings),
    )
    return _in_force(session, settings)


@router.get("/about", operation_id="getAbout")
def get_about(settings: Annotated[Settings, Depends(get_settings)]) -> About:
    """Whether this is a public demo, in which nothing can be changed, and where the code is."""
    return About(
        demo_mode=settings.demo_mode,
        writes_enabled=not settings.demo_mode,
        repository_url=settings.repository_url,
    )


@router.get("/connections", operation_id="getConnections")
def get_connections(settings: Annotated[Settings, Depends(get_settings)]) -> Connections:
    # Whether the bot has both its tokens, not whether it is running.
    slack = settings.slack_bot_token is not None and settings.slack_app_token is not None
    return Connections(
        slack=SlackConnection(connected=slack),
        keys=[
            ServiceKey(
                variable=variable,
                service=service,
                is_set=getattr(settings, field) is not None,
            )
            for variable, service, field in _KEYS
        ],
    )


# People and access


def _people(session: Session) -> list[Person]:
    people = session.scalars(
        select(models.Person).where(~models.Person.is_service).order_by(models.Person.name)
    )
    return [
        Person(
            person_id=person.id,
            name=person.name,
            group_ids=[group.id for group in person.groups],
            is_admin=person.is_admin,
        )
        for person in people
    ]


@router.get("/people", operation_id="listPeople")
def list_people(
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> DemoPeople:
    """The demo people the page can ask as, and the groups they are in. This is a demo switcher,
    not sign-in (D12)."""
    return DemoPeople(
        people=_people(session), groups=_groups(session), default_person_id=settings.demo_person
    )


def _groups(session: Session) -> list[AccessGroup]:
    groups = session.scalars(select(models.Group).order_by(models.Group.position))
    return [AccessGroup(group_id=group.id, name=group.name) for group in groups]


def _access_document(document: models.Document) -> AccessDocument:
    return AccessDocument(
        document_id=document.id,
        title=document.title,
        kind=document.kind,
        source=shown_source(document),
        group_ids=[group.id for group in document.groups],
    )


@router.get("/access", operation_id="getAccess")
def get_access(
    session: Annotated[Session, Depends(get_session)],
    reader: Annotated[Reader, Depends(get_reader)],
) -> AccessOverview:
    """Groups, people and the groups of each document that has been read. The administrator
    sees every one, including any no one can read, so that it can be given a group; anyone
    else sees only the documents they may read."""
    query = (
        select(models.Document)
        .where(models.Document.status == "ready")
        .options(selectinload(models.Document.groups))
    )
    if not reader.is_admin:
        query = query.where(visible_to(reader, models.Document.id))
    return AccessOverview(
        groups=_groups(session),
        people=_people(session),
        documents=[
            _access_document(document)
            for document in session.scalars(query.order_by(models.Document.title))
        ],
    )


@router.put(
    "/access/documents/{document_id}",
    operation_id="setDocumentGroups",
    responses={
        status.HTTP_400_BAD_REQUEST: {"model": ApiError},
        status.HTTP_404_NOT_FOUND: {"model": ApiError},
        **_ADMIN_ONLY,
    },
)
def set_groups(
    document_id: uuid.UUID,
    wanted: DocumentGroups,
    session: Annotated[Session, Depends(get_session)],
    _: Annotated[Reader, Depends(require_admin)],
) -> AccessDocument:
    """Choose which groups may read a document. It applies from the next question on."""
    document = session.get(models.Document, document_id)
    if document is None:
        raise HTTPException(404, "No such document.")
    if unknown := unknown_groups(session, wanted.group_ids):
        raise HTTPException(400, f"No such group: {', '.join(unknown)}.")
    set_document_groups(session, document_id, wanted.group_ids)
    session.commit()
    session.refresh(document)
    return _access_document(document)


@router.get(
    "/access/people/{person_id}/documents",
    operation_id="getSearchableDocuments",
    responses={status.HTTP_404_NOT_FOUND: {"model": ApiError}, **_ADMIN_ONLY},
)
def get_searchable_documents(
    person_id: str,
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    reader: Annotated[Reader, Depends(get_reader)],
) -> list[str]:
    """Ids of the documents a search by this person can return, worked out with the same test
    the search uses. Anyone may ask about themselves; only the administrator about others."""
    if person_id != reader.person_id and not reader.is_admin:
        raise HTTPException(403, "Only an administrator can see what others can read.")
    person = None if person_id == settings.service_person else find_reader(session, person_id)
    if person is None:
        raise HTTPException(404, "No such person.")
    readable = session.scalars(
        select(models.Document.id)
        .where(models.Document.status == "ready", visible_to(person, models.Document.id))
        .order_by(models.Document.title)
    )
    return [str(document_id) for document_id in readable]
