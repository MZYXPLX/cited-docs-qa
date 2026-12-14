from conftest import FIXTURES, SERVICE, make_pdf
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.config import Settings
from app.embeddings import FakeEmbedder
from app.ingest import Ingestor
from app.loaders import load_bytes
from app.search import SearchResult, hybrid_search, reciprocal_rank_fusion


def test_rrf_favours_items_that_both_rankings_like() -> None:
    fused = reciprocal_rank_fusion([["a", "b", "c"], ["c", "b", "d"]], k=60)

    scores = dict(fused)
    assert [key for key, _ in fused] == ["c", "b", "a", "d"]
    assert scores["b"] == 2 / 62
    assert scores["c"] == 1 / 63 + 1 / 61
    assert scores["a"] == 1 / 61


def test_rrf_ties_go_to_the_better_single_rank_then_the_first_seen() -> None:
    assert [key for key, _ in reciprocal_rank_fusion([["a"], ["b"]], k=60)] == ["a", "b"]
    assert reciprocal_rank_fusion([[], []], k=60) == []


def fill_library(engine: Engine, settings: Settings) -> FakeEmbedder:
    embedder = FakeEmbedder(settings.embedding_dim)
    ingestor = Ingestor(engine, embedder, settings)
    for path in sorted((FIXTURES / "library").iterdir()):
        ingestor.ingest(load_bytes(path.read_bytes(), name=path.name, source=path.name))
    yard = make_pdf(
        [
            ["Wear a high visibility vest in the yard."],
            ["Forklift drivers sound the horn at the loading bay doors."],
        ]
    )
    ingestor.ingest(load_bytes(yard, name="yard-safety.pdf", source="yard-safety.pdf"))
    return embedder


def search(engine: Engine, embedder: FakeEmbedder, question: str, limit: int = 3) -> SearchResult:
    with Session(engine) as session:
        return hybrid_search(
            session, embedder, question, reader=SERVICE, limit=limit, candidates=20, rrf_k=60
        )


def test_hybrid_search_finds_the_passage_that_answers(engine: Engine, settings: Settings) -> None:
    embedder = fill_library(engine, settings)

    result = search(engine, embedder, "How many unused holiday days can I carry over?")

    top = result.hits[0]
    assert top.title == "Corvale Freight staff handbook"
    assert top.heading == "Holiday > Carrying days over"
    assert "carry up to five unused days" in top.text
    assert (top.vector_rank, top.text_rank) == (1, 1)
    assert top.score == 2 / 61
    assert result.best_similarity == top.similarity
    assert 0 < top.similarity <= 1
    assert len(result.hits) == 3
    assert [h.score for h in result.hits] == sorted((h.score for h in result.hits), reverse=True)


def test_hits_from_a_pdf_carry_their_page(engine: Engine, settings: Settings) -> None:
    embedder = fill_library(engine, settings)

    top = search(engine, embedder, "When do forklift drivers sound the horn?").hits[0]

    assert (top.title, top.page, top.heading) == ("Yard safety", 2, None)


def test_a_question_with_no_matching_words_still_returns_the_nearest(
    engine: Engine, settings: Settings
) -> None:
    embedder = fill_library(engine, settings)

    for question in ("zebra xylophone", "what is the"):
        result = search(engine, embedder, question)

        assert result.hits
        assert all(hit.text_rank is None for hit in result.hits)


def test_vectors_from_another_model_are_not_compared(engine: Engine, settings: Settings) -> None:
    fill_library(engine, settings)
    other = FakeEmbedder(settings.embedding_dim)
    other.model = "another-model"

    result = search(engine, other, "forklift horn")

    assert result.best_similarity is None
    assert result.hits  # full-text search does not depend on the model
    assert all(hit.vector_rank is None and hit.similarity is None for hit in result.hits)


def test_an_empty_library_finds_nothing(engine: Engine, settings: Settings) -> None:
    result = search(engine, FakeEmbedder(settings.embedding_dim), "anything")

    assert (result.hits, result.best_similarity) == ([], None)
