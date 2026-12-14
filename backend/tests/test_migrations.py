from collections.abc import Callable

from conftest import migrate
from sqlalchemy import URL, create_engine, inspect, text


def test_migrations_apply_from_empty_and_reverse(make_database: Callable[[str], URL]) -> None:
    url = make_database("cited_test_migrations")
    engine = create_engine(url)

    migrate(url, "head")
    assert {"documents", "chunks", "traces"} <= set(inspect(engine).get_table_names())
    with engine.connect() as connection:
        indexes = dict(
            connection.execute(
                text("SELECT indexname, indexdef FROM pg_indexes WHERE tablename = 'chunks'")
            ).all()
        )
    assert "USING hnsw (embedding vector_cosine_ops)" in indexes["ix_chunks_embedding"]
    assert "USING gin (search_vector)" in indexes["ix_chunks_search_vector"]

    migrate(url, "base")
    assert set(inspect(engine).get_table_names()) == {"alembic_version"}
    migrate(url, "head")
    engine.dispose()
