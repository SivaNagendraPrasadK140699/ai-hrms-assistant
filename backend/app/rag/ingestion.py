"""Turn a PDF into clean, overlapping text chunks ready for embedding.

    PDF bytes ─► extract_pages() ─► clean_text() ─► chunk_pages() ─► [ChunkDraft, ...]

Pure functions with no database, network or FAISS code, so each step is easy
to unit test and to reason about.
"""

import io
import logging
import re
from dataclasses import dataclass

from pypdf import PdfReader
from pypdf.errors import PdfReadError

logger = logging.getLogger(__name__)


class DocumentProcessingError(ValueError):
    """The file cannot be turned into text. The message is safe to show users."""


@dataclass(frozen=True)
class PageText:
    page_number: int  # 1-based, as humans count pages
    text: str


@dataclass(frozen=True)
class ChunkDraft:
    """A chunk before it is saved: no database id yet."""

    page_number: int
    content: str


# ---- 1. Extraction -----------------------------------------------------------


def extract_pages(pdf_bytes: bytes) -> list[PageText]:
    """Extract cleaned text from every page that has any."""
    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
        if reader.is_encrypted and not reader.decrypt(""):
            raise DocumentProcessingError("The PDF is password-protected.")
        pages = [
            PageText(page_number=number, text=clean_text(page.extract_text() or ""))
            for number, page in enumerate(reader.pages, start=1)
        ]
    except DocumentProcessingError:
        raise
    except (PdfReadError, ValueError, KeyError, TypeError) as exc:
        logger.warning("Could not read PDF: %s", exc)
        raise DocumentProcessingError("The file is not a valid or readable PDF.") from exc

    pages_with_text = [page for page in pages if page.text]
    if not pages_with_text:
        # Typical for scanned documents: pages are images, so there is no text
        # layer. That would need OCR, which is out of scope for now.
        raise DocumentProcessingError(
            "No text could be extracted. Scanned (image-only) PDFs are not supported."
        )
    return pages_with_text


# ---- 2. Cleaning -------------------------------------------------------------


def clean_text(text: str) -> str:
    """Undo common PDF-extraction artefacts while keeping paragraph breaks."""
    text = text.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)  # "employ-\nment" -> "employment"
    text = re.sub(r"[ \t]+", " ", text)  # runs of spaces/tabs -> one space
    text = re.sub(r" *\n *", "\n", text)  # trim spaces around line breaks
    text = re.sub(r"\n{3,}", "\n\n", text)  # at most one blank line in a row
    return text.strip()


# ---- 3. Chunking -------------------------------------------------------------


def chunk_pages(pages: list[PageText], chunk_size: int, overlap: int) -> list[ChunkDraft]:
    """Split every page into chunks of at most `chunk_size` characters.

    Chunks never cross a page boundary, so every chunk has exactly one page
    number for citations ("Leave Policy, page 3").
    """
    return [
        ChunkDraft(page_number=page.page_number, content=content)
        for page in pages
        for content in split_text(page.text, chunk_size, overlap)
    ]


def split_text(text: str, chunk_size: int, overlap: int) -> list[str]:
    """Pack text into chunks, preferring to break between paragraphs, then
    sentences, then words. Each new chunk starts with the last ~`overlap`
    characters of the previous one, so a fact that falls on a boundary is
    still complete in at least one chunk."""
    chunks: list[str] = []
    current = ""

    for piece in _small_pieces(text, chunk_size):
        candidate = f"{current}\n{piece}" if current else piece
        if len(candidate) <= chunk_size:
            current = candidate
            continue

        chunks.append(current)
        tail = _tail(current, overlap)
        current = f"{tail} {piece}" if tail else piece
        if len(current) > chunk_size:  # overlap + piece too long: drop the overlap
            current = piece

    if current:
        chunks.append(current)
    return chunks


def _small_pieces(text: str, max_len: int) -> list[str]:
    """Break text into pieces no longer than max_len: paragraphs -> lines/sentences -> words."""
    pieces: list[str] = []
    for paragraph in re.split(r"\n\s*\n", text):
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        if len(paragraph) <= max_len:
            pieces.append(paragraph)
            continue
        for sentence in re.split(r"(?<=[.!?:;])\s+|\n", paragraph):
            sentence = sentence.strip()
            if not sentence:
                continue
            if len(sentence) <= max_len:
                pieces.append(sentence)
            else:
                pieces.extend(_split_words(sentence, max_len))
    return pieces


def _split_words(text: str, max_len: int) -> list[str]:
    """Last resort for a single huge sentence: pack whole words; slice giant words."""
    pieces: list[str] = []
    current = ""
    for word in text.split():
        while len(word) > max_len:  # e.g. a very long URL
            if current:
                pieces.append(current)
                current = ""
            pieces.append(word[:max_len])
            word = word[max_len:]
        candidate = f"{current} {word}" if current else word
        if len(candidate) <= max_len:
            current = candidate
        else:
            pieces.append(current)
            current = word
    if current:
        pieces.append(current)
    return pieces


def _tail(text: str, overlap: int) -> str:
    """The last ~`overlap` characters of text, starting at a word boundary."""
    if overlap <= 0:
        return ""
    if len(text) <= overlap:
        return text
    tail = text[-overlap:]
    space = tail.find(" ")
    return tail[space + 1 :] if space != -1 else tail
