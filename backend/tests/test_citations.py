"""The quote check is what makes an answer trustworthy, so it is tried hard."""

import uuid

import pytest

from app.citations import (
    DraftCitation,
    DraftSentence,
    best_sentence,
    check_sentences,
    find_quote,
    utf16_offset,
)

HOLIDAY = (
    "Almost all people classed as workers are legally entitled to 5.6 weeks’ paid holiday a "
    "year.\nThis is known as statutory leave entitlement or annual leave.\n\n"
    "Part-time workers get at least 5.6 weeks of paid holiday, but it works out to fewer than "
    "28 days. A worker may drive up to 19 hours, and earns £1,000 — not £100."
)
EXPENSES = "Claim travel and meals within 30 days of spending the money."


def quoted(quote: str, text: str = HOLIDAY) -> str | None:
    span = find_quote(quote, text, min_words=2)
    return None if span is None else text[span[0] : span[1]]


def test_an_exact_quote_is_found_with_its_offsets() -> None:
    start, end = find_quote("legally entitled to 5.6 weeks’ paid holiday", HOLIDAY, min_words=2)

    assert HOLIDAY[start:end] == "legally entitled to 5.6 weeks’ paid holiday"
    assert start == HOLIDAY.index("legally")


@pytest.mark.parametrize(
    "quote",
    [
        "a year. This is known",  # a line break read as a space
        "a   year.\n\n\nThis is known",
        "  a year.\nThis is known  ",
    ],
)
def test_only_white_space_may_differ(quote: str) -> None:
    assert quoted(quote) == "a year.\nThis is known"


def test_the_text_returned_is_the_passages_own() -> None:
    assert quoted("annual leave. Part-time workers") == "annual leave.\n\nPart-time workers"
    assert find_quote("weeks of paid", "weeks\xa0of\tpaid", min_words=2) == (0, 13)


@pytest.mark.parametrize(
    "quote",
    [
        "entitled to 6.6 weeks’ paid holiday",  # one digit changed
        "entitled to 5.6 weeks' paid holiday",  # a straight apostrophe for a curly one
        "entitled to 5.6 weeks’ paid holidays",  # a letter added
        "Almost all workers are legally entitled",  # words left out
        "almost all people classed as workers",  # capitals changed
        "statutory leave entitlement or annual leave. You can carry it over",  # half real
        "You must take it all. This is known as statutory leave",  # half real
        "legally entitled ... paid holiday",  # an ellipsis
        "earns £1,000 - not £100",  # a hyphen for a dash
        "staff may take as long as they like",  # made up
    ],
)
def test_a_quote_that_is_not_word_for_word_is_refused(quote: str) -> None:
    assert quoted(quote) is None


@pytest.mark.parametrize(
    "quote",
    [
        "9 hours, and earns",  # from "19 hours"
        "6 weeks’ paid holiday",  # from "5.6 weeks"
        "drive up to 1",  # from "19"
        "earns £1",  # from "£1,000"
        "time workers get",  # from "Part-time workers"
        "Part-time workers get at least 5",  # from "5.6"
        "egally entitled to",  # from the middle of a word
        "entitled to 5.6 week",
    ],
)
def test_a_quote_may_not_start_or_end_inside_a_word_or_number(quote: str) -> None:
    assert quoted(quote) is None


def test_a_later_clean_match_is_found_after_an_unclean_one() -> None:
    text = "Allow 19 days for post and 9 days for email."

    start, _ = find_quote("9 days", text, min_words=2)

    assert start == text.index("9 days for email")


def test_overlapping_places_are_all_tried() -> None:
    assert find_quote("a a", "xa a a", min_words=2) == (3, 6)


@pytest.mark.parametrize("quote", ["", "   ", "holiday", "28"])
def test_a_quote_too_short_to_back_anything_is_refused(quote: str) -> None:
    assert quoted(quote) is None


def test_characters_that_mean_something_to_a_pattern_are_taken_literally() -> None:
    text = "Fees (if any) are £5.00 [per day]."

    assert quoted("(if any) are £5.00 [per day].", text) == "(if any) are £5.00 [per day]."
    assert quoted("are £5x00 [per day]", text) is None


HOLIDAY_ID, EXPENSES_ID = uuid.uuid4(), uuid.uuid4()
PASSAGES = {HOLIDAY_ID: HOLIDAY, EXPENSES_ID: EXPENSES}


def sentence(text: str, *citations: tuple[uuid.UUID | None, str]) -> DraftSentence:
    return DraftSentence(text, tuple(DraftCitation(c, q) for c, q in citations))


def test_citations_are_numbered_in_order_and_shared_between_sentences() -> None:
    checked = check_sentences(
        [
            sentence("One.", (EXPENSES_ID, "within 30 days")),
            sentence("Two.", (HOLIDAY_ID, "statutory leave"), (EXPENSES_ID, "within 30 days")),
            sentence("Three.", (HOLIDAY_ID, "statutory   leave")),
        ],
        PASSAGES,
        min_words=2,
    )

    assert [(s.text, s.markers) for s in checked.sentences] == [
        ("One.", (1,)),
        ("Two.", (2, 1)),
        ("Three.", (2,)),
    ]
    assert [(c.marker, c.quote) for c in checked.citations] == [
        (1, "within 30 days"),
        (2, "statutory leave"),
    ]
    assert all(PASSAGES[c.chunk_id][c.start : c.end] == c.quote for c in checked.citations)


def test_a_quote_from_the_wrong_passage_is_refused() -> None:
    checked = check_sentences(
        [sentence("Claim within 30 days.", (HOLIDAY_ID, "within 30 days of spending"))],
        PASSAGES,
        min_words=2,
    )

    assert checked.sentences == ()
    assert checked.citations == ()
    assert [q.verified for q in checked.quotes] == [False]


def test_a_sentence_keeps_its_good_quotes_and_loses_the_rest() -> None:
    checked = check_sentences(
        [
            sentence(
                "Kept.",
                (EXPENSES_ID, "a quote nobody wrote"),
                (EXPENSES_ID, "Claim travel and meals"),
                (None, "statutory leave"),  # named a passage it was not given
                (uuid.uuid4(), "statutory leave"),
            )
        ],
        PASSAGES,
        min_words=2,
    )

    assert [s.markers for s in checked.sentences] == [(1,)]
    assert [c.quote for c in checked.citations] == ["Claim travel and meals"]
    assert [q.verified for q in checked.quotes] == [False, True, False, False]


def test_sentences_without_a_surviving_quote_are_dropped_and_leave_no_gap_in_numbering() -> None:
    checked = check_sentences(
        [
            sentence("Made up.", (HOLIDAY_ID, "unlimited holiday for all")),
            sentence("Uncited."),
            sentence("   ", (EXPENSES_ID, "within 30 days")),
            sentence("True.", (HOLIDAY_ID, "annual leave.")),
        ],
        PASSAGES,
        min_words=2,
    )

    assert [(s.text, s.markers) for s in checked.sentences] == [("True.", (1,))]
    assert [c.quote for c in checked.citations] == ["annual leave."]


def test_the_best_sentence_is_the_one_sharing_most_words() -> None:
    (start, end), shared = best_sentence("How much holiday do part-time workers get?", HOLIDAY)

    assert HOLIDAY[start:end].startswith("Part-time workers get")
    assert shared == 4  # holiday, part, time, worker


def test_a_long_best_sentence_is_cut_between_words() -> None:
    text = "word " * 200

    (start, end), _ = best_sentence("word", text, limit=50)

    assert end - start <= 50
    assert text[start:end].endswith("word")


def test_offsets_are_converted_to_the_way_a_browser_counts() -> None:
    text = "\U0001f4e6 Parcels £5"  # the parcel takes two units in UTF-16

    assert utf16_offset(text, 0) == 0
    assert utf16_offset(text, text.index("Parcels")) == 3
    assert utf16_offset(text, len(text)) == len(text) + 1
