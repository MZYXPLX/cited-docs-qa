from app.chunking import ChunkSpan, chunk_document, estimate_tokens
from app.loaders.base import LoadedDocument, Section


def document(text: str, *sections: Section) -> LoadedDocument:
    return LoadedDocument(
        title="T",
        kind="pdf",
        source="t.pdf",
        text=text,
        sections=sections or (Section(0, len(text)),),
        size_bytes=len(text),
        extent_count=1,
    )


def chunk(loaded: LoadedDocument) -> list[ChunkSpan]:
    return chunk_document(loaded, target_tokens=100, max_tokens=120, overlap_tokens=20)


SENTENCES = " ".join(f"Rule {n} says that the loading bay gate stays shut." for n in range(60))


def test_long_text_is_cut_between_sentences_with_an_overlap() -> None:
    loaded = document(SENTENCES)

    chunks = chunk(loaded)

    assert len(chunks) > 3
    for piece in chunks:
        text = loaded.text[piece.start : piece.end]
        assert estimate_tokens(text) == piece.token_count <= 120
        assert text == text.strip()
        assert text.startswith("Rule ") and text.endswith("shut.")
    for before, after in zip(chunks, chunks[1:], strict=False):
        assert before.start < after.start < before.end < after.end  # overlapping, moving on
        assert estimate_tokens(loaded.text[after.start : before.end]) <= 20
    assert chunks[0].start == 0 and chunks[-1].end == len(loaded.text)


def test_a_sentence_longer_than_a_passage_is_cut_between_words() -> None:
    loaded = document("pallet " * 400)

    chunks = chunk(loaded)

    assert len(chunks) > 1
    for piece in chunks:
        words = loaded.text[piece.start : piece.end].split(" ")
        assert set(words) == {"pallet"}
        assert piece.token_count <= 120


def test_passages_never_cross_a_page_or_heading() -> None:
    first, second = "Short page one.", SENTENCES
    text = f"{first}\n\n{second}"
    loaded = document(
        text,
        Section(0, len(first), page=1),
        Section(len(first) + 2, len(text), page=2, heading_path="Gates"),
    )

    chunks = chunk(loaded)

    assert (chunks[0].start, chunks[0].end, chunks[0].page) == (0, len(first), 1)
    assert all(c.page == 2 and c.heading_path == "Gates" for c in chunks[1:])
    assert all(c.start >= len(first) + 2 for c in chunks[1:])


def test_empty_text_gives_no_passages() -> None:
    assert chunk(document("   \n  ")) == []
