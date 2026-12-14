import pytest
from conftest import FIXTURES, make_pdf

from app.loaders import LoadedDocument, LoaderError, load_bytes


def load(name: str) -> LoadedDocument:
    return load_bytes((FIXTURES / "library" / name).read_bytes(), name=name, source=name)


def section_texts(document: LoadedDocument) -> dict[str | None, str]:
    return {s.heading_path: document.text[s.start : s.end] for s in document.sections}


def test_markdown_keeps_headings_and_drops_markup() -> None:
    document = load("staff-handbook.md")
    sections = section_texts(document)

    assert document.kind == "markdown"
    assert document.title == "Corvale Freight staff handbook"
    assert "Holiday > Carrying days over" in sections
    # The title heading has nothing of its own under it, so it opens the first real section.
    assert sections["Holiday"].startswith(
        "Corvale Freight staff handbook\n\nHoliday\n\nFull-time staff get 25 days of paid"
    )
    assert "in the rota tool." in sections["Holiday"]
    assert "Evening meal | £25" in sections["Expenses"]
    assert "- Keep the receipt.\n- Fuel is paid" in sections["Expenses"]
    for markup in ("**", "](", "<!--", "{{", "title:"):
        assert markup not in document.text


def test_html_keeps_the_main_content_and_headings() -> None:
    document = load("scanner-help.html")
    sections = section_texts(document)

    assert document.kind == "html"
    assert document.title == "Handheld scanners"
    assert list(sections) == [None, "Battery will not charge", "Pairing with a label printer"]
    assert "a handheld barcode scanner" in sections[None]
    assert "- Scan the code on the printer lid." in sections["Pairing with a label printer"]
    for noise in ("tracking", "Home", "help centre", "Skip to", "Related", "Copyright", "#"):
        assert noise not in document.text


def test_a_heading_with_nothing_under_it_joins_the_next_section() -> None:
    document = load_bytes(
        b"# Guide\n\n## Leave\n\n### Sick leave\n\nRing before nine.\n\n## Related\n",
        name="guide.md",
        source="guide.md",
    )

    [section] = document.sections
    assert section.heading_path == "Leave > Sick leave"
    assert document.text[section.start : section.end] == (
        "Guide\n\nLeave\n\nSick leave\n\nRing before nine."
    )


def test_pdf_keeps_page_numbers() -> None:
    pages = [
        ["Corvale Freight safety", "Wear a high visibility vest in the yard.", "Page 1 of 3"],
        ["Corvale Freight safety", "Forklifts give way to people on the", "marked walkways."],
        ["Corvale Freight safety", "\x95 Report spills at once.", "Page 3 of 3"],
    ]

    document = load_bytes(make_pdf(pages), name="yard-safety.pdf", source="yard-safety.pdf")

    assert document.kind == "pdf"
    assert document.title == "Yard safety"
    assert document.extent_count == 3
    assert [s.page for s in document.sections] == [1, 2, 3]
    page_two = document.sections[1]
    # The sentence broken across two lines reads as one again.
    assert document.text[page_two.start : page_two.end] == (
        "Forklifts give way to people on the marked walkways."
    )
    assert "Corvale Freight safety" not in document.text  # the running header


def test_a_pdf_without_text_is_refused() -> None:
    with pytest.raises(LoaderError, match="scan"):
        load_bytes(make_pdf([[]]), name="scan.pdf", source="scan.pdf")


def test_a_damaged_pdf_is_refused() -> None:
    with pytest.raises(LoaderError, match="could not be read"):
        load_bytes(b"not a pdf", name="broken.pdf", source="broken.pdf")


def test_other_file_types_are_refused() -> None:
    with pytest.raises(LoaderError, match="not supported"):
        load_bytes(b"x", name="sheet.xlsx", source="sheet.xlsx")
