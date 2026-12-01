"""PDF and DOCX resume text extraction (`POST /api/profile/extract-text`, T-032).

Always-hard security area: real in-memory PDF/DOCX containers, magic-byte spoofing, 2 MB size
limits (both BodySizeLimit and handler), zip-bomb protection, page cap, encrypted/scanned PDF
rejection, mode/sign-in gates without requiring an Anthropic API key, and log privacy.
"""

import io
import logging
import tempfile
import threading
import zipfile

import docx
import pypdf
import pytest
from conftest import plain
from fastapi.testclient import TestClient
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
from starlette import formparsers
from test_visitor_key import LIVE, PASS

from gradpath.api import deps, limits, main, profile, ratelimit
from gradpath.api.main import MAX_BODY_BYTES, create_app
from gradpath.config import Settings
from gradpath.profiles.extract import (
    DOCX_TOO_LARGE,
    ENCRYPTED_PDF,
    MAX_DOCX_ENTRIES,
    MAX_DOCX_UNCOMPRESSED_BYTES,
    MAX_PDF_PAGES,
    MAX_UPLOAD_BYTES,
    NO_TEXT_FOUND,
    TOO_MANY_PAGES,
    UNREADABLE_FILE,
    UNSUPPORTED_FILE,
)
from gradpath.profiles.resume import MAX_RESUME_CHARS

LOCAL = Settings(_env_file=None, app_mode="local")
SAMPLE_LINES = [
    "MSc Computer Science, 2026",
    "BSc Mathematics, 2024",
    "Skills: Python, SQL, FastAPI, Docker, PostgreSQL",
    "Project: Distributed Cache - Built an in-memory LRU cache with Python and asyncio.",
    "Experience: Backend Intern at Acme Corp - Maintained REST endpoints and SQL migrations.",
]


def make_pdf(pages_text: list[str], *, password: str | None = None) -> bytes:
    """Build a valid multi-page PDF in memory with readable Helvetica text."""
    writer = pypdf.PdfWriter()
    for text in pages_text:
        page = writer.add_blank_page(width=612, height=792)
        font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
        )
        ops = []
        for line in text.splitlines():
            escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            ops.append(f"({escaped}) Tj T*")
        stream = DecodedStreamObject()
        stream.set_data(("BT /F1 12 Tf 72 720 Td 14 TL " + " ".join(ops) + " ET").encode("latin-1"))
        page[NameObject("/Contents")] = writer._add_object(stream)
    if password is not None:
        writer.encrypt(password)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def make_docx(paragraphs: list[str], *, table_rows: list[list[str]] | None = None) -> bytes:
    """Build a valid DOCX in memory with paragraphs and an optional table."""
    document = docx.Document()
    for p in paragraphs:
        document.add_paragraph(p)
    if table_rows:
        table = document.add_table(rows=len(table_rows), cols=len(table_rows[0]))
        for r_idx, row in enumerate(table_rows):
            for c_idx, val in enumerate(row):
                table.cell(r_idx, c_idx).text = val
    buf = io.BytesIO()
    document.save(buf)
    return buf.getvalue()


def make_zip(entries: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, content in entries.items():
            zf.writestr(name, content)
    return buf.getvalue()


@pytest.fixture
def local_client(monkeypatch):
    monkeypatch.setattr(deps, "get_settings", lambda: LOCAL)
    monkeypatch.setattr(ratelimit, "get_settings", lambda: LOCAL)
    return TestClient(create_app(use_lifespan=False))


@pytest.fixture
def live_client(monkeypatch):
    monkeypatch.setattr(deps, "get_settings", lambda: LIVE)
    monkeypatch.setattr(ratelimit, "get_settings", lambda: LIVE)
    return TestClient(create_app(use_lifespan=False))


def upload(client: TestClient, data: bytes, filename: str = "resume.pdf", headers=None):
    return client.post(
        "/api/profile/extract-text",
        files={"file": (filename, data, "application/octet-stream")},
        headers=headers or {},
    )


def test_extracts_pdf_preserving_lines_and_page_count(local_client):
    pdf_bytes = make_pdf(["\n".join(SAMPLE_LINES[:3]), "\n".join(SAMPLE_LINES[3:])])
    resp = upload(local_client, pdf_bytes, "resume.pdf")
    assert resp.status_code == 200
    body = resp.json()
    assert body["pages"] == 2
    assert body["truncated"] is False
    for line in SAMPLE_LINES:
        assert line in body["text"]


def test_extracts_docx_paragraphs_and_tables_in_order(local_client):
    docx_bytes = make_docx(
        ["MSc Computer Science, 2026", "BSc Mathematics, 2024"],
        table_rows=[
            ["Skills", "Python, SQL, FastAPI, PostgreSQL"],
            ["Project", "Built a search index and ingestion pipeline in Python."],
        ],
    )
    resp = upload(local_client, docx_bytes, "resume.docx")
    assert resp.status_code == 200
    body = resp.json()
    assert body["pages"] is None
    assert body["truncated"] is False
    text = body["text"]
    assert "MSc Computer Science, 2026\nBSc Mathematics, 2024" in text
    assert "Skills | Python, SQL, FastAPI, PostgreSQL" in text
    assert text.index("BSc Mathematics") < text.index("Skills") < text.index("Project")


def test_truncates_text_over_max_resume_chars(local_client):
    long_line = "Python SQL FastAPI resume line number "
    pages = ["\n".join([f"{long_line} {i}" for i in range(60)]) for _ in range(8)]
    pdf_bytes = make_pdf(pages)
    resp = upload(local_client, pdf_bytes, "long.pdf")
    assert resp.status_code == 200
    body = resp.json()
    assert body["truncated"] is True
    assert len(body["text"]) <= MAX_RESUME_CHARS
    assert body["pages"] == 8


@pytest.mark.parametrize(
    ("filename", "payload"),
    [
        ("evil.pdf", b"<html><script>alert(1)</script></html>" + b"x" * 200),
        ("fake.docx", b"plain text pretending to be docx " * 10),
        ("archive.docx", make_zip({"other/file.txt": b"not a docx " * 20})),
        ("truncated.docx", b"PK\x03\x04not a real zip at all"),
    ],
)
def test_rejects_magic_byte_and_container_spoofing(local_client, filename, payload):
    resp = upload(local_client, payload, filename)
    assert resp.status_code == 422
    assert plain(resp.json()) == {"detail": UNSUPPORTED_FILE}


def test_rejects_files_over_2mb_with_413_and_keeps_tight_limit_elsewhere(local_client):
    # Handler limit: 2 MB + 10 bytes fits under BodySizeLimit's +64 KB multipart allowance,
    # and is caught by the handler's bounded read.
    just_over = b"%PDF-1.7\n" + b"0" * (MAX_UPLOAD_BYTES + 10)
    resp_handler = upload(local_client, just_over, "big.pdf")
    assert resp_handler.status_code == 413
    assert plain(resp_handler.json()) == {"detail": profile.FILE_TOO_LARGE}

    # Middleware limit: > 2 MB + 64 KB is refused by BodySizeLimit before FastAPI reads it.
    way_over = b"%PDF-1.7\n" + b"0" * (MAX_UPLOAD_BYTES + 80_000)
    resp_mw = upload(local_client, way_over, "huge.pdf")
    assert resp_mw.status_code == 413
    assert resp_mw.content == main.TOO_LARGE

    # Other routes keep the original 256 KB BodySizeLimit.
    other = local_client.post(
        "/api/profile/from-resume",
        content=b'{"resume_text":"' + b"x" * (MAX_BODY_BYTES + 10) + b'"}',
        headers={"Content-Type": "application/json"},
    )
    assert other.status_code == 413


def test_rejects_docx_zip_bomb_by_size_and_entry_count(local_client):
    big_xml = b"x" * (MAX_DOCX_UNCOMPRESSED_BYTES + 1024)
    bomb_size = make_zip({"word/document.xml": big_xml})
    assert len(bomb_size) < 100_000  # tiny compressed upload, > 5 MB uncompressed
    resp_size = upload(local_client, bomb_size, "bomb.docx")
    assert resp_size.status_code == 422
    assert plain(resp_size.json()) == {"detail": DOCX_TOO_LARGE}

    many_entries = {f"word/part_{i}.xml": b"ok" for i in range(MAX_DOCX_ENTRIES + 1)}
    many_entries["word/document.xml"] = b"<w:document/>"
    bomb_entries = make_zip(many_entries)
    resp_entries = upload(local_client, bomb_entries, "many.docx")
    assert resp_entries.status_code == 422
    assert plain(resp_entries.json()) == {"detail": DOCX_TOO_LARGE}


def test_rejects_docx_zip_bomb_with_spoofed_central_directory_size(local_client, monkeypatch):
    import struct

    from gradpath.profiles import extract as extract_module

    monkeypatch.setattr(extract_module, "MAX_DOCX_UNCOMPRESSED_BYTES", 1024)
    raw = make_zip({"word/document.xml": b"x" * 2048})
    # Spoof the uncompressed size fields (2048 -> 10) in both local header and central directory.
    # Python's ZipExtFile stops at file_size=10 and raises BadZipFile on CRC mismatch during
    # our streaming pre-check, rejecting the tampered archive cleanly before python-docx opens it.
    spoofed = raw.replace(struct.pack("<I", 2048), struct.pack("<I", 10))
    assert spoofed != raw
    with zipfile.ZipFile(io.BytesIO(spoofed)) as zf:
        assert zf.infolist()[0].file_size == 10
    resp = upload(local_client, spoofed, "spoofed.docx")
    assert resp.status_code == 422
    assert plain(resp.json()) == {"detail": UNSUPPORTED_FILE}


def test_rejects_docx_with_unbounded_compression_method(local_client):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_LZMA) as zf:
        zf.writestr("word/document.xml", b"<w:document/>")
    resp = upload(local_client, buf.getvalue(), "lzma.docx")
    assert resp.status_code == 422
    assert plain(resp.json()) == {"detail": UNSUPPORTED_FILE}


def test_rejects_multi_file_docx_exceeding_uncompressed_limit(local_client, monkeypatch):
    from gradpath.profiles import extract as extract_module

    monkeypatch.setattr(extract_module, "MAX_DOCX_UNCOMPRESSED_BYTES", 1024)
    # Each entry is under 1024 bytes individually, but their sum exceeds it.
    payload = make_zip({"word/document.xml": b"x" * 700, "word/styles.xml": b"y" * 700})
    resp = upload(local_client, payload, "multi-big.docx")
    assert resp.status_code == 422
    assert plain(resp.json()) == {"detail": DOCX_TOO_LARGE}


def test_allows_docx_with_directory_entries_and_rejects_encrypted_entries(local_client):
    base = make_docx(SAMPLE_LINES)
    buf = io.BytesIO()
    with (
        zipfile.ZipFile(io.BytesIO(base), "r") as src,
        zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as dst,
    ):
        dir_info = zipfile.ZipInfo("word/")
        dir_info.external_attr = 0x10 << 16  # MS-DOS directory attribute
        dst.writestr(dir_info, b"")
        for info in src.infolist():
            dst.writestr(info, src.read(info.filename))
    ok = upload(local_client, buf.getvalue(), "with-dir.docx")
    assert ok.status_code == 200

    # Mark an entry encrypted (bit 0 of general purpose bit flag) in both headers.
    enc_raw = make_zip({"word/document.xml": b"<w:document/>"})
    # Flag bytes sit at offset 6 in local header and offset 8 in the central directory.
    pos_cd = enc_raw.index(b"PK\x01\x02")
    patched = bytearray(enc_raw)
    patched[6] |= 0x01
    patched[pos_cd + 8] |= 0x01
    enc = upload(local_client, bytes(patched), "encrypted.docx")
    assert enc.status_code == 422
    assert plain(enc.json()) == {"detail": UNSUPPORTED_FILE}


def test_rejects_too_many_pdf_pages_encrypted_corrupt_and_scanned_pdfs(local_client):
    too_many = make_pdf(["Python developer experience line " * 5] * (MAX_PDF_PAGES + 1))
    r_pages = upload(local_client, too_many, "eleven.pdf")
    assert r_pages.status_code == 422 and plain(r_pages.json()) == {"detail": TOO_MANY_PAGES}

    encrypted = make_pdf(["\n".join(SAMPLE_LINES)], password="secret")
    r_enc = upload(local_client, encrypted, "locked.pdf")
    assert r_enc.status_code == 422 and plain(r_enc.json()) == {"detail": ENCRYPTED_PDF}

    r_corrupt = upload(local_client, b"%PDF-1.7\nnot valid pdf objects", "broken.pdf")
    assert r_corrupt.status_code == 422 and plain(r_corrupt.json()) == {"detail": UNREADABLE_FILE}

    scanned = make_pdf(["", "short"])
    r_empty = upload(local_client, scanned, "scanned.pdf")
    assert r_empty.status_code == 422 and plain(r_empty.json()) == {"detail": NO_TEXT_FOUND}


def test_auth_and_rate_limit_work_without_anthropic_key(monkeypatch, live_client):
    pdf_bytes = make_pdf(["\n".join(SAMPLE_LINES)])

    # Live mode without the sign-in settings is refused (503, T-034)
    unset = Settings(_env_file=None, app_mode="live")
    monkeypatch.setattr(deps, "get_settings", lambda: unset)
    reply = upload(live_client, pdf_bytes)
    assert reply.status_code == 503 and reply.json()["code"] == "signin_unavailable"

    # Live mode without GitHub session is refused (401)
    monkeypatch.setattr(deps, "get_settings", lambda: LIVE)
    assert upload(live_client, pdf_bytes).status_code == 401

    # Live mode signed in with GitHub (no X-Anthropic-Key) succeeds (200)
    ok = upload(live_client, pdf_bytes, headers=PASS)
    assert ok.status_code == 200
    assert "MSc Computer Science, 2026" in ok.json()["text"]

    # Charges the "model" rate-limit bucket
    assert len(ratelimit.LIMITER._events.get(("model", "gh:4242"), ())) == 1


def test_never_logs_filename_bytes_or_extracted_text(local_client, caplog):
    secret_name = "SecretCandidateResume2026.pdf"
    secret_text = "UniqueCandidateSecretPhrase998 " + " ".join(SAMPLE_LINES)
    pdf_bytes = make_pdf([secret_text])

    with caplog.at_level(logging.DEBUG):
        resp = upload(local_client, pdf_bytes, secret_name)
    assert resp.status_code == 200
    assert secret_name not in caplog.text
    assert "UniqueCandidateSecretPhrase998" not in caplog.text
    assert "MSc Computer Science" not in caplog.text

    bad = b"%PDF-1.7\nUniqueCorruptMarker777"
    with caplog.at_level(logging.DEBUG):
        err = upload(local_client, bad, secret_name)
    assert err.status_code == 422
    assert secret_name not in caplog.text and secret_name not in err.text
    assert "UniqueCorruptMarker777" not in caplog.text and "UniqueCorruptMarker777" not in err.text


def test_large_upload_stays_strictly_in_memory_without_temp_files(local_client, monkeypatch):
    def forbid_temp(*args, **kwargs):
        raise AssertionError("upload must stay in memory without creating temp files")

    monkeypatch.setattr(tempfile, "SpooledTemporaryFile", forbid_temp)
    monkeypatch.setattr(tempfile, "TemporaryFile", forbid_temp)
    monkeypatch.setattr(formparsers, "SpooledTemporaryFile", forbid_temp)

    # > 1.2 MB PDF (above Starlette's 1 MB default spool threshold, under our 2 MB limit)
    pdf_bytes = make_pdf(["\n".join(SAMPLE_LINES)]) + b"\n% " + (b"0" * 1_250_000)
    assert len(pdf_bytes) > 1_200_000
    resp = upload(local_client, pdf_bytes, "large.pdf")
    assert resp.status_code == 200
    assert "MSc Computer Science, 2026" in resp.json()["text"]


def test_extraction_runs_in_worker_thread_and_respects_concurrency_cap(local_client, monkeypatch):
    loop_thread_id: int | None = None
    worker_thread_ids: list[int] = []
    real_read = profile._read_memory_upload
    real_extract = profile.extract_resume_text

    async def spy_read(request):
        nonlocal loop_thread_id
        loop_thread_id = threading.get_ident()
        return await real_read(request)

    def spy_extract(data: bytes):
        worker_thread_ids.append(threading.get_ident())
        return real_extract(data)

    monkeypatch.setattr(profile, "_read_memory_upload", spy_read)
    monkeypatch.setattr(profile, "extract_resume_text", spy_extract)

    pdf_bytes = make_pdf(["\n".join(SAMPLE_LINES)])
    ok = upload(local_client, pdf_bytes, "resume.pdf")
    assert ok.status_code == 200
    assert loop_thread_id is not None and len(worker_thread_ids) == 1
    assert worker_thread_ids[0] != loop_thread_id

    held = [limits.EXTRACT.acquire(blocking=False) for _ in range(2)]
    try:
        busy = upload(local_client, pdf_bytes, "resume.pdf")
        assert busy.status_code == 503
        assert plain(busy.json()) == {"detail": limits.BUSY}
    finally:
        for acquired in held:
            if acquired:
                limits.EXTRACT.release()


def test_missing_or_invalid_multipart_returns_422(local_client):
    no_boundary = local_client.post(
        "/api/profile/extract-text",
        content=b"not-multipart",
        headers={"Content-Type": "text/plain"},
    )
    assert no_boundary.status_code == 422
    assert plain(no_boundary.json()) == {"detail": profile.MISSING_FILE}

    wrong_field = local_client.post(
        "/api/profile/extract-text",
        files={"other": ("resume.pdf", make_pdf(["\n".join(SAMPLE_LINES)]), "application/pdf")},
    )
    assert wrong_field.status_code == 422
    assert plain(wrong_field.json()) == {"detail": profile.MISSING_FILE}


# --- injection (T-040) -------------------------------------------------------------------------

HTML_PAYLOAD = '<script>alert(1)</script> <img src=x onerror="alert(2)">'


def make_docx_with_external_entity(target_uri: str) -> bytes:
    """A DOCX whose document.xml declares an external entity (XXE) and uses it in the text."""
    base = make_docx([*SAMPLE_LINES, f"{HTML_PAYLOAD} MARKER &xxe;"])
    src = zipfile.ZipFile(io.BytesIO(base))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for item in src.infolist():
            data = src.read(item.filename)
            if item.filename == "word/document.xml":
                text = data.decode("utf-8")
                declaration, rest = text.split("?>", 1)
                doctype = f'<!DOCTYPE w:document [<!ENTITY xxe SYSTEM "{target_uri}">]>'
                text = (
                    declaration + "?>" + doctype + rest.replace("MARKER &amp;xxe;", "MARKER &xxe;")
                )
                assert "<!DOCTYPE" in text and "MARKER &xxe;" in text
                data = text.encode("utf-8")
            zf.writestr(item, data)
    return out.getvalue()


def test_docx_external_entities_are_not_resolved(local_client, tmp_path):
    """A resume can't read files on the server through an XML entity (python-docx parses with
    resolve_entities=False), and HTML in a resume stays plain text for the form to show."""
    secret = tmp_path / "server_secret.txt"
    secret.write_text("CANARY-SERVER-FILE-123", encoding="utf-8")
    resp = upload(local_client, make_docx_with_external_entity(secret.as_uri()), "resume.docx")
    if resp.status_code == 200:
        text = resp.json()["text"]
        assert "CANARY-SERVER-FILE-123" not in text
        assert HTML_PAYLOAD in text  # kept literally; the frontend only ever shows it as text
    else:  # refusing the file is also safe, as long as the reply doesn't leak the file either
        assert resp.status_code == 422
        assert "CANARY-SERVER-FILE-123" not in resp.text
