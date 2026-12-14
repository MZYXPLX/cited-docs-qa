"""The routes behind the Settings screen: how questions are answered, what is connected and, as
a placeholder until access control is built, who can search what."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import answer_settings
from app.answer import Tuning
from app.api_library import shown_source
from app.config import ANSWER_MODEL_LABELS, Settings, get_settings
from app.db import get_session
from app.models import Document
from app.schemas import (
    AccessDocument,
    AccessGroup,
    AccessOverview,
    AnswerModel,
    AnswerSettings,
    AnswerSettingsOverview,
    ApiError,
    Connections,
    ServiceKey,
    SlackConnection,
)

router = APIRouter()

# The groups the access rules will be written for. No one is in them yet, and until the rules
# exist every group, like everyone else, can search every document.
_GROUPS = (
    ("drivers", "Drivers"),
    ("managers", "Depot managers"),
    ("people", "People team"),
    ("it", "IT"),
)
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
    responses={status.HTTP_400_BAD_REQUEST: {"model": ApiError}},
)
def save_answer_settings(
    wanted: AnswerSettings,
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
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


@router.get("/access", operation_id="getAccess")
def get_access(session: Annotated[Session, Depends(get_session)]) -> AccessOverview:
    documents = session.scalars(
        select(Document).where(Document.status == "ready").order_by(Document.title)
    )
    everyone = [group_id for group_id, _ in _GROUPS]
    return AccessOverview(
        groups=[AccessGroup(group_id=group_id, name=name) for group_id, name in _GROUPS],
        people=[],
        documents=[
            AccessDocument(
                document_id=document.id,
                title=document.title,
                kind=document.kind,
                source=shown_source(document),
                group_ids=everyone,
            )
            for document in documents
        ],
    )


@router.get(
    "/access/people/{person_id}/documents",
    operation_id="getSearchableDocuments",
    responses={status.HTTP_404_NOT_FOUND: {"model": ApiError}},
)
def get_searchable_documents(person_id: str) -> list[str]:
    """People arrive with access control; until then there is no one to ask about."""
    raise HTTPException(404, "No such person.")
