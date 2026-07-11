"""
Step 2 of the pipeline: turn an uploaded file into a list of page images.

Why this exists as its own module: OCR engines work on images, not PDFs.
A PDF page gets rasterized (rendered to a bitmap) at a given resolution
before OCR can read it. Plain image uploads (png/jpg) just pass through
as a single "page".
"""
from pathlib import Path
from typing import List
import io

import fitz  # PyMuPDF
from PIL import Image


def file_to_images(path: Path, dpi: int = 300) -> List[Image.Image]:
    """Convert an uploaded file into a list of PIL images, one per page.

    dpi=300 is a reasonable default: high enough for OCR accuracy on
    typical invoice/contract text, without producing huge images.
    """
    suffix = path.suffix.lower()

    if suffix == ".pdf":
        return _pdf_to_images(path, dpi)
    elif suffix in (".png", ".jpg", ".jpeg"):
        return [Image.open(path).convert("RGB")]
    else:
        raise ValueError(f"Unsupported file extension: {suffix}")


def pdf_text_pages(path: Path) -> list[str]:
    """Read a PDF's embedded text. Empty pages can fall back to OCR."""
    if path.suffix.lower() != ".pdf":
        return []
    with fitz.open(path) as doc:
        return [page.get_text("text").strip() for page in doc]


def _pdf_to_images(path: Path, dpi: int) -> List[Image.Image]:
    doc = fitz.open(path)
    zoom = dpi / 72  # PDF points are 72 per inch
    matrix = fitz.Matrix(zoom, zoom)

    images = []
    for page in doc:
        pix = page.get_pixmap(matrix=matrix)
        img = Image.open(io.BytesIO(pix.tobytes("png")))
        images.append(img)
    doc.close()
    return images
