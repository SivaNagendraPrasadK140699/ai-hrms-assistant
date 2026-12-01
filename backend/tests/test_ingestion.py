"""Unit tests for PDF extraction, cleaning and chunking (pure functions)."""

from pathlib import Path

import pytest

from app.rag.ingestion import (
    DocumentProcessingError,
    PageText,
    chunk_pages,
    clean_text,
    extract_pages,
    split_text,
)

FIXTURE_PDF = Path(__file__).parent / "fixtures" / "policy_fixture.pdf"


# ---- Extraction ----------------------------------------------------------------


def test_extracts_text_per_page_with_page_numbers():
    pages = extract_pages(FIXTURE_PDF.read_bytes())

    assert [page.page_number for page in pages] == [1, 2]
    assert "18 days of annual leave" in pages[0].text
    assert "work from home two days per week" in pages[1].text


def test_rejects_bytes_that_are_not_a_pdf():
    with pytest.raises(DocumentProcessingError):
        extract_pages(b"%PDF-1.4 this is not really a pdf")


# ---- Cleaning ------------------------------------------------------------------


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("employ-\nment", "employment"),  # hyphenated line break rejoined
        ("too    many   spaces", "too many spaces"),
        ("line  \n  break", "line\nbreak"),
        ("para one\n\n\n\n\npara two", "para one\n\npara two"),
        ("null\x00byte", "nullbyte"),
        ("  padded  ", "padded"),
    ],
)
def test_clean_text(raw, expected):
    assert clean_text(raw) == expected


# ---- Chunking ------------------------------------------------------------------


def test_short_text_is_a_single_chunk():
    assert split_text("Short policy text.", chunk_size=200, overlap=50) == ["Short policy text."]


def test_chunks_respect_the_size_limit():
    text = " ".join(f"Sentence number {i} about leave policy." for i in range(200))

    chunks = split_text(text, chunk_size=300, overlap=60)

    assert len(chunks) > 1
    assert all(len(chunk) <= 300 for chunk in chunks)


def test_consecutive_chunks_overlap():
    text = " ".join(f"Rule {i} applies to all employees." for i in range(60))

    chunks = split_text(text, chunk_size=200, overlap=60)

    for previous, current in zip(chunks, chunks[1:]):
        # The start of each chunk repeats words from the end of the previous one.
        first_words = " ".join(current.split()[:3])
        assert first_words in previous


def test_no_text_is_lost():
    sentences = [f"Fact {i} is important." for i in range(100)]

    chunks = split_text(" ".join(sentences), chunk_size=250, overlap=40)

    joined = " ".join(chunks)
    assert all(sentence in joined for sentence in sentences)


def test_giant_word_is_hard_split():
    chunks = split_text("x" * 1000, chunk_size=300, overlap=0)

    assert all(len(chunk) <= 300 for chunk in chunks)
    assert "".join(chunks) == "x" * 1000


def test_chunks_keep_their_page_number_and_never_cross_pages():
    pages = [
        PageText(page_number=1, text="Leave rules. " * 50),
        PageText(page_number=2, text="WFH rules. " * 50),
    ]

    chunks = chunk_pages(pages, chunk_size=200, overlap=30)

    assert {c.page_number for c in chunks} == {1, 2}
    assert all("WFH" not in c.content for c in chunks if c.page_number == 1)
    assert all("Leave" not in c.content for c in chunks if c.page_number == 2)
