"""Profile resume routes: paste-to-profile (`POST /api/profile/from-resume`, T-014) and memory-only
PDF/DOCX text extraction (`POST /api/profile/extract-text`, T-032).

Nothing is stored: the draft or extracted text goes back to the browser, where the visitor reviews
and saves it. Resume bytes, filenames and text are never written to disk, traced or logged.
"""

from typing import Annotated

import anyio
from fastapi import APIRouter, Depends, HTTPException, Request
from langchain_core.language_models.chat_models import BaseChatModel
from pydantic import BaseModel, ConfigDict, StringConstraints
from python_multipart.exceptions import FormParserError
from python_multipart.multipart import MultipartParser, parse_options_header

from gradpath.api import limits
from gradpath.api.deps import get_extraction_model, relay_access, require_model_routes
from gradpath.api.ratelimit import limit
from gradpath.profiles import (
    MAX_RESUME_CHARS,
    MAX_UPLOAD_BYTES,
    MIN_RESUME_CHARS,
    ExtractError,
    ExtractTextResponse,
    ResumeImport,
    extract_resume_text,
    import_resume,
)

FILE_TOO_LARGE = "The file is too large (maximum 2 MB)."
MISSING_FILE = "Choose a PDF (.pdf) or Word (.docx) file to upload."
MAX_MULTIPART_BYTES = MAX_UPLOAD_BYTES + 64_000

router = APIRouter(
    prefix="/api/profile", tags=["profile"], dependencies=[Depends(require_model_routes)]
)
# Text extraction makes no model call, so live mode needs GitHub sign-in only (not an API key),
# letting Ollama and llama.cpp visitors upload resumes just like Claude visitors.
extract_router = APIRouter(
    prefix="/api/profile", tags=["profile"], dependencies=[Depends(relay_access)]
)


class ResumeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")  # unknown fields are a 422, not silently dropped
    # Stripped first, so 100 spaces can't spend a model call.
    resume_text: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=MIN_RESUME_CHARS, max_length=MAX_RESUME_CHARS
        ),
    ]


@router.post("/from-resume", response_model=ResumeImport, dependencies=[Depends(limit("model"))])
def from_resume(
    body: ResumeRequest,
    fast: Annotated[BaseChatModel, Depends(get_extraction_model)],
) -> ResumeImport:
    """One fast-tier model call under the chat cap (`limits.CHAT`)."""
    with limits.slot(limits.CHAT):
        return import_resume(body.resume_text, fast)


async def _read_memory_upload(request: Request) -> bytes:
    """Parse `multipart/form-data` strictly in memory (never spools to a temp file on disk)."""
    content_type = request.headers.get("content-type", "")
    _, params = parse_options_header(content_type.encode("latin-1"))
    boundary = params.get(b"boundary")
    if not boundary:
        raise HTTPException(status_code=422, detail=MISSING_FILE)

    parts_seen = 0
    header_name = bytearray()
    header_value = bytearray()
    part_disposition = b""
    is_target_file = False
    file_bytes: bytearray | None = None

    def on_part_begin() -> None:
        nonlocal parts_seen, part_disposition, is_target_file
        parts_seen += 1
        if parts_seen > 10:
            raise HTTPException(status_code=422, detail=MISSING_FILE)
        part_disposition = b""
        is_target_file = False
        header_name.clear()
        header_value.clear()

    def on_header_field(data: bytes, start: int, end: int) -> None:
        header_name.extend(data[start:end])

    def on_header_value(data: bytes, start: int, end: int) -> None:
        header_value.extend(data[start:end])

    def on_header_end() -> None:
        nonlocal part_disposition
        if bytes(header_name).lower() == b"content-disposition":
            part_disposition = bytes(header_value)
        header_name.clear()
        header_value.clear()

    def on_headers_finished() -> None:
        nonlocal is_target_file, file_bytes
        _, opts = parse_options_header(part_disposition)
        name = opts.get(b"name", b"").decode("latin-1")
        if name == "file" and b"filename" in opts and file_bytes is None:
            is_target_file = True
            file_bytes = bytearray()

    def on_part_data(data: bytes, start: int, end: int) -> None:
        if is_target_file and file_bytes is not None:
            file_bytes.extend(data[start:end])
            if len(file_bytes) > MAX_UPLOAD_BYTES:
                raise HTTPException(status_code=413, detail=FILE_TOO_LARGE)

    parser = MultipartParser(
        boundary,
        {
            "on_part_begin": on_part_begin,
            "on_header_field": on_header_field,
            "on_header_value": on_header_value,
            "on_header_end": on_header_end,
            "on_headers_finished": on_headers_finished,
            "on_part_data": on_part_data,
        },
    )
    total_read = 0
    try:
        async for chunk in request.stream():
            total_read += len(chunk)
            if total_read > MAX_MULTIPART_BYTES:
                raise HTTPException(status_code=413, detail=FILE_TOO_LARGE)
            parser.write(chunk)
        parser.finalize()
    except HTTPException:
        raise
    except FormParserError:
        raise HTTPException(status_code=422, detail=MISSING_FILE) from None

    if file_bytes is None:
        raise HTTPException(status_code=422, detail=MISSING_FILE)
    return bytes(file_bytes)


@extract_router.post(
    "/extract-text", response_model=ExtractTextResponse, dependencies=[Depends(limit("model"))]
)
async def extract_text(request: Request) -> ExtractTextResponse:
    """Extract text from an uploaded PDF/DOCX in memory inside a bounded worker thread."""
    with limits.slot(limits.EXTRACT):
        data = await _read_memory_upload(request)
        try:
            return await anyio.to_thread.run_sync(extract_resume_text, data)
        except ExtractError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
