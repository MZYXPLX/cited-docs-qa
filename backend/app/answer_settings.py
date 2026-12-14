"""The answer settings in force: what was saved on the Settings screen, over the configuration.

The API and `cited ask` use them. The eval does not: it measures the configuration, so that a
run can be repeated.
"""

from sqlalchemy.orm import Session

from app.answer import Tuning
from app.config import Settings
from app.embeddings import FakeEmbedder
from app.models import SavedAnswerSettings

_ROW = 1


def embedding_model_in_use(settings: Settings) -> str:
    """The embedder's model name, without building an embedder, which may need a key."""
    return FakeEmbedder.model if settings.embedder == "fake" else settings.embedding_model


def current(session: Session, settings: Settings, embedding_model: str) -> Tuning:
    saved = session.get(SavedAnswerSettings, _ROW)
    threshold = settings.threshold_for(embedding_model)
    if saved is None:
        return Tuning(settings.answer_model, threshold, settings.search_top_k)
    return Tuning(
        # A model that is no longer offered gives way to the configured one.
        saved.model if saved.model in settings.answer_models else settings.answer_model,
        saved.confidence_threshold if saved.embedding_model == embedding_model else threshold,
        saved.top_k,
    )


def save(session: Session, tuning: Tuning, embedding_model: str) -> None:
    saved = session.get(SavedAnswerSettings, _ROW)
    if saved is None:
        saved = SavedAnswerSettings(id=_ROW)
        session.add(saved)
    saved.model = tuning.model
    saved.confidence_threshold = tuning.threshold
    saved.embedding_model = embedding_model
    saved.top_k = tuning.top_k
    session.commit()
