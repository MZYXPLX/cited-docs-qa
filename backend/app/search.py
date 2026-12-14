"""Hybrid search: nearest vectors and full-text matches, merged by reciprocal rank fusion."""

import uuid
from collections.abc import Hashable, Sequence
from dataclasses import dataclass

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.embeddings import Embedder, Embeddings
from app.models import Chunk, Document

# A question rarely uses every word of the passage that answers it, so match any word and let
# the ranking favour passages that match more of them.
_FULL_TEXT = text("""
    SELECT c.id
    FROM chunks AS c
    CROSS JOIN (
        SELECT replace(plainto_tsquery('english', :query)::text, '&', '|')::tsquery AS terms
    ) AS q
    WHERE c.search_vector @@ q.terms
    ORDER BY ts_rank_cd(c.search_vector, q.terms, 1) DESC, c.document_id, c.ordinal
    LIMIT :candidates
""")


@dataclass(frozen=True)
class Hit:
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    title: str
    kind: str
    source: str
    url: str | None
    attribution: str | None
    page: int | None
    heading: str | None
    text: str
    vector_rank: int | None  # 1 is closest; None if the vector search did not return it
    text_rank: int | None
    score: float  # fused
    similarity: float | None  # cosine, for hits the vector search returned


@dataclass(frozen=True)
class SearchResult:
    hits: list[Hit]
    # The closest passage's cosine similarity: what "I don't know" will be decided on (M2).
    best_similarity: float | None
    query_tokens: int


def reciprocal_rank_fusion[Key: Hashable](
    rankings: Sequence[Sequence[Key]], k: int
) -> list[tuple[Key, float]]:
    """Score each item by the sum of 1 / (k + rank) over the rankings it appears in.

    Ties go to the item with the better single rank, then to the one seen first.
    """
    scores: dict[Key, float] = {}
    best: dict[Key, int] = {}
    for ranking in rankings:
        for rank, key in enumerate(ranking, start=1):
            scores[key] = scores.get(key, 0.0) + 1 / (k + rank)
            best[key] = min(rank, best.get(key, rank))
    return sorted(scores.items(), key=lambda item: (-item[1], best[item[0]]))


def hybrid_search(
    session: Session,
    embedder: Embedder,
    query: str,
    *,
    limit: int,
    candidates: int,
    rrf_k: int,
) -> SearchResult:
    embedded = embedder.embed_query(query)
    return search_embedded(
        session,
        embedded,
        query,
        model=embedder.model,
        limit=limit,
        candidates=candidates,
        rrf_k=rrf_k,
    )


def search_embedded(
    session: Session,
    embedded: Embeddings,
    query: str,
    *,
    model: str,
    limit: int,
    candidates: int,
    rrf_k: int,
) -> SearchResult:
    """The database half of `hybrid_search`, apart so that the two can be timed separately."""
    # Keep scanning the index until enough rows pass the filter.
    session.execute(text("SET LOCAL hnsw.iterative_scan = strict_order"))
    distance = Chunk.embedding.cosine_distance(embedded.vectors[0])
    nearest = session.execute(
        select(Chunk.id, distance.label("distance"))
        .join(Chunk.document)
        # Vectors from another model cannot be compared with this one's.
        .where(Document.embedding_model == model)
        .order_by(distance)
        .limit(candidates)
    ).all()
    by_vector = [row.id for row in nearest]
    similarity = {row.id: 1 - row.distance for row in nearest}
    by_text = list(session.scalars(_FULL_TEXT, {"query": query, "candidates": candidates}))

    fused = reciprocal_rank_fusion([by_vector, by_text], rrf_k)[:limit]
    found = session.execute(
        select(Chunk, Document)
        .join(Chunk.document)
        .where(Chunk.id.in_([chunk_id for chunk_id, _ in fused]))
    ).all()
    rows = {chunk.id: (chunk, document) for chunk, document in found}
    vector_rank = {chunk_id: rank for rank, chunk_id in enumerate(by_vector, start=1)}
    text_rank = {chunk_id: rank for rank, chunk_id in enumerate(by_text, start=1)}

    hits = []
    for chunk_id, score in fused:
        chunk, document = rows[chunk_id]
        hits.append(
            Hit(
                chunk_id=chunk_id,
                document_id=document.id,
                title=document.title,
                kind=document.kind,
                source=document.source,
                url=document.url,
                attribution=document.attribution,
                page=chunk.page,
                heading=chunk.heading_path,
                text=chunk.text,
                vector_rank=vector_rank.get(chunk_id),
                text_rank=text_rank.get(chunk_id),
                score=score,
                similarity=similarity.get(chunk_id),
            )
        )
    best = max(similarity.values(), default=None)
    return SearchResult(hits=hits, best_similarity=best, query_tokens=embedded.tokens)
