"""Memory-only text extraction from uploaded PDF and DOCX resumes (T-032).

Always-hard security area: accepts untrusted bytes, checks magic bytes and container bounds
in memory without touching disk, enforces zip-bomb / page / byte limits, and never logs
filenames, raw bytes, or extracted text.
"""

import io
import zipfile
import zlib

import docx
import pypdf
from docx.document import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
from pydantic import BaseModel
from pypdf.errors import FileNotDecryptedError

from gradpath.profiles.resume import MAX_RESUME_CHARS, MIN_RESUME_CHARS

MAX_UPLOAD_BYTES = 2 * 1024 * 1024  # 2 MB
MAX_PDF_PAGES = 10
MAX_DOCX_UNCOMPRESSED_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_DOCX_ENTRIES = 200
DOCX_READ_CHUNK_BYTES = 65_536

UNSUPPORTED_FILE = "Only PDF (.pdf) and Word (.docx) files are supported."
ENCRYPTED_PDF = (
    "This PDF is password-protected. Export an unencrypted PDF or paste the text instead."
)
TOO_MANY_PAGES = (
    f"This PDF has more than {MAX_PDF_PAGES} pages; upload a shorter resume or paste the text."
)
DOCX_TOO_LARGE = "This Word file expands past the size limit and could not be read."
UNREADABLE_FILE = "This file could not be read. Export a new PDF/DOCX or paste the text instead."
NO_TEXT_FOUND = (
    "No readable text was found in this file. If it is a scanned image PDF, paste the text instead."
)


class ExtractError(ValueError):
    """Fixed-text extraction error safe to surface as a 422 response."""


class ExtractTextResponse(BaseModel):
    text: str
    truncated: bool
    pages: int | None = None


def _extract_pdf(data: bytes) -> tuple[str, int]:
    """Extract text from an unencrypted PDF in memory, capped at `MAX_PDF_PAGES`."""
    try:
        reader = pypdf.PdfReader(io.BytesIO(data), strict=False)
        if reader.is_encrypted:
            raise ExtractError(ENCRYPTED_PDF)
        pages = len(reader.pages)
    except ExtractError:
        raise
    except FileNotDecryptedError:
        raise ExtractError(ENCRYPTED_PDF) from None
    except Exception:
        raise ExtractError(UNREADABLE_FILE) from None

    if pages > MAX_PDF_PAGES:
        raise ExtractError(TOO_MANY_PAGES)

    parts: list[str] = []
    for page in reader.pages:
        try:
            text = page.extract_text() or ""
        except FileNotDecryptedError:
            raise ExtractError(ENCRYPTED_PDF) from None
        except Exception:
            raise ExtractError(UNREADABLE_FILE) from None
        stripped = text.strip()
        if stripped:
            parts.append(stripped)
    return "\n".join(parts), pages


def _table_lines(table: Table) -> list[str]:
    """Read table rows left-to-right, deduplicating merged cells in each row."""
    lines: list[str] = []
    for row in table.rows:
        seen_tcs: set[int] = set()
        cells: list[str] = []
        for cell in row.cells:
            tc_id = id(cell._tc)
            if tc_id in seen_tcs:
                continue
            seen_tcs.add(tc_id)
            cell_lines = [p.text.strip() for p in cell.paragraphs if p.text.strip()]
            if cell_lines:
                cells.append(" | ".join(cell_lines))
        if cells:
            lines.append(" | ".join(cells))
    return lines


def _extract_docx(data: bytes) -> tuple[str, None]:
    """Inspect zip central directory and stream-verify real decompressed bytes first."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            infos = zf.infolist()
            if len(infos) > MAX_DOCX_ENTRIES:
                raise ExtractError(DOCX_TOO_LARGE)
            total_uncompressed = sum(max(0, info.file_size) for info in infos)
            if total_uncompressed > MAX_DOCX_UNCOMPRESSED_BYTES:
                raise ExtractError(DOCX_TOO_LARGE)
            if "word/document.xml" not in {info.filename for info in infos}:
                raise ExtractError(UNSUPPORTED_FILE)
            # Central-directory file_size can be spoofed; allow only standard STORED/DEFLATED
            # entries and stream-verify real decompressed bytes + CRC before python-docx runs.
            total_read = 0
            for info in infos:
                if info.is_dir():
                    continue
                if info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                    raise ExtractError(UNSUPPORTED_FILE)
                with zf.open(info, "r") as entry:
                    while chunk := entry.read(DOCX_READ_CHUNK_BYTES):
                        total_read += len(chunk)
                        if total_read > MAX_DOCX_UNCOMPRESSED_BYTES:
                            raise ExtractError(DOCX_TOO_LARGE)
    except ExtractError:
        raise
    except (zipfile.BadZipFile, zlib.error, RuntimeError, OSError):
        raise ExtractError(UNSUPPORTED_FILE) from None

    try:
        doc: Document = docx.Document(io.BytesIO(data))
        lines: list[str] = []
        for item in doc.iter_inner_content():
            if isinstance(item, Paragraph):
                if item.text.strip():
                    lines.append(item.text.strip())
            elif isinstance(item, Table):
                lines.extend(_table_lines(item))
    except ExtractError:
        raise
    except Exception:
        raise ExtractError(UNREADABLE_FILE) from None

    return "\n".join(lines), None


def extract_resume_text(data: bytes) -> ExtractTextResponse:
    """Validate magic bytes, extract text in memory, and bound length to resume limits."""
    if data.startswith(b"%PDF-"):
        raw_text, pages = _extract_pdf(data)
    elif data.startswith(b"PK\x03\x04"):
        raw_text, pages = _extract_docx(data)
    else:
        raise ExtractError(UNSUPPORTED_FILE)

    text = raw_text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if len(text) < MIN_RESUME_CHARS:
        raise ExtractError(NO_TEXT_FOUND)

    truncated = len(text) > MAX_RESUME_CHARS
    if truncated:
        text = text[:MAX_RESUME_CHARS].rstrip()
        if len(text) < MIN_RESUME_CHARS:
            raise ExtractError(NO_TEXT_FOUND)

    return ExtractTextResponse(text=text, truncated=truncated, pages=pages)
