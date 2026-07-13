"""
Entry point for the PR/PO document intake API.

Pipeline: Upload → smart text extraction (native PDF or OCR) → field extraction
          → save to DB → human review → confirmed data ready for D365 (Stage 4).
"""
import re
import uuid
from pathlib import Path

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .pdf_utils import file_to_images, pdf_text_pages
from .ocr_utils import run_ocr
from .field_extraction import extract_fields
from .database import init_db, save_document, get_document, save_review, get_review, list_documents

app = FastAPI(title="PR/PO Document Intake API", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = Path(__file__).resolve().parent.parent / "storage" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_CONTENT_TYPES = {"application/pdf", "image/png", "image/jpeg"}
MAX_FILE_BYTES = 20 * 1024 * 1024  # 20 MB

# Initialise DB tables on startup
init_db()


def _safe_filename(name: str) -> str:
    """Strip path separators and dangerous characters from an uploaded filename."""
    name = Path(name).name  # drop any directory components
    name = re.sub(r"[^\w.\-]", "_", name)  # only allow word chars, dots, hyphens
    return name[:200]  # cap length


# ── Health ────────────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    """Liveness probe — also verifies Tesseract is reachable."""
    import subprocess
    try:
        subprocess.run(["tesseract", "--version"], capture_output=True, timeout=3)
        tesseract_ok = True
    except Exception:
        tesseract_ok = False

    return {
        "status": "ok",
        "tesseract": "ok" if tesseract_ok else "unavailable",
        "db": "ok",
    }


# ── Documents ─────────────────────────────────────────────────────────────────

@app.get("/api/documents")
def documents_list():
    """Return the 50 most recently uploaded documents."""
    return {"documents": list_documents()}


@app.get("/api/documents/{document_id}")
def document_get(document_id: str):
    """Retrieve a previously processed document by ID."""
    doc = get_document(document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    review = get_review(document_id)
    return {**doc, "review": review}


@app.post("/api/documents/extract-text")
async def extract_text(file: UploadFile = File(...)):
    """Upload a PDF/image, extract text (native or OCR), extract fields, save to DB."""
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {file.content_type}. "
                   f"Allowed: {', '.join(sorted(ALLOWED_CONTENT_TYPES))}",
        )

    document_id = str(uuid.uuid4())
    safe_name = _safe_filename(file.filename or "upload")
    dest_path = UPLOAD_DIR / f"{document_id}_{safe_name}"

    size = 0
    with dest_path.open("wb") as out_file:
        while chunk := await file.read(1024 * 1024):
            size += len(chunk)
            if size > MAX_FILE_BYTES:
                out_file.close()
                dest_path.unlink(missing_ok=True)
                raise HTTPException(
                    status_code=413,
                    detail=f"File exceeds the {MAX_FILE_BYTES // (1024 * 1024)}MB limit.",
                )
            out_file.write(chunk)

    try:
        native_pages = pdf_text_pages(dest_path)
        images = (
            file_to_images(dest_path)
            if not native_pages or any(not t for t in native_pages)
            else []
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Could not process document: {exc}")

    source_pages = (
        native_pages
        if native_pages and all(native_pages)
        else [run_ocr(img) for img in images]
    )
    pages = [{"page": i + 1, "text": t} for i, t in enumerate(source_pages)]
    combined_text = "\n".join(p["text"] for p in pages)
    extraction = extract_fields(combined_text)

    save_document(
        doc_id=document_id,
        filename=safe_name,
        page_count=len(pages),
        pages=pages,
        fields=extraction["fields"],
        line_items=extraction["line_items"],
    )

    return {
        "document_id": document_id,
        "filename": safe_name,
        "page_count": len(pages),
        "pages": pages,
        **extraction,
    }


# ── Reviews ───────────────────────────────────────────────────────────────────

class ReviewPayload(BaseModel):
    fields: dict
    line_items: list


@app.post("/api/documents/{document_id}/review")
def review_submit(document_id: str, payload: ReviewPayload):
    """Save the human-reviewed and corrected fields for a document."""
    if get_document(document_id) is None:
        raise HTTPException(status_code=404, detail="Document not found.")

    review_id = save_review(
        doc_id=document_id,
        fields=payload.fields,
        line_items=payload.line_items,
    )

    return {
        "review_id": review_id,
        "document_id": document_id,
        "status": "reviewed",
        "message": "Review saved. Ready for D365 submission (Stage 4).",
    }


@app.get("/api/documents/{document_id}/review")
def review_get(document_id: str):
    """Get the latest saved review for a document."""
    review = get_review(document_id)
    if review is None:
        raise HTTPException(status_code=404, detail="No review found for this document.")
    return review
