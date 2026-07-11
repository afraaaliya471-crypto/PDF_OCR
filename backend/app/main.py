"""
Entry point for the PR/PO document intake API.

Current pipeline (this stage): Upload -> convert to images -> OCR -> raw text.
No field extraction yet — that's the next stage, once this is verified working
end-to-end. See app/field_extraction.py (not yet created) for that step.
"""
from pathlib import Path
import uuid

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .pdf_utils import file_to_images, pdf_text_pages
from .ocr_utils import run_ocr
from .field_extraction import extract_fields

app = FastAPI(title="PR/PO Document Intake API", version="0.1.0")

# Wide open for local dev since the frontend is just a static file opened
# directly in the browser. Tighten this before deploying anywhere real.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = Path(__file__).resolve().parent.parent / "storage" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_CONTENT_TYPES = {"application/pdf", "image/png", "image/jpeg"}
MAX_FILE_BYTES = 20 * 1024 * 1024  # 20MB — matches the limit shown in the UI


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/documents/extract-text")
async def extract_text(file: UploadFile = File(...)):
    """Accept a PDF/image, convert to page images, OCR each page.

    Returns raw text per page — no field mapping yet.
    """
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {file.content_type}. "
                    f"Allowed: {', '.join(sorted(ALLOWED_CONTENT_TYPES))}",
        )

    document_id = str(uuid.uuid4())
    dest_path = UPLOAD_DIR / f"{document_id}_{file.filename}"

    size = 0
    with dest_path.open("wb") as out_file:
        while chunk := await file.read(1024 * 1024):
            size += len(chunk)
            if size > MAX_FILE_BYTES:
                out_file.close()
                dest_path.unlink(missing_ok=True)
                raise HTTPException(
                    status_code=413,
                    detail=f"File exceeds the {MAX_FILE_BYTES // (1024*1024)}MB limit.",
                )
            out_file.write(chunk)

    try:
        native_pages = pdf_text_pages(dest_path)
        images = file_to_images(dest_path) if not native_pages or any(not text for text in native_pages) else []
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Could not convert document to images: {exc}")

    pages = []
    source_pages = native_pages if native_pages and all(native_pages) else [run_ocr(image) for image in images]
    for page_number, text in enumerate(source_pages, start=1):
        pages.append({"page": page_number, "text": text})

    combined_text = "\n".join(page["text"] for page in pages)

    return {
        "document_id": document_id,
        "filename": file.filename,
        "page_count": len(pages),
        "pages": pages,
        **extract_fields(combined_text),
    }
