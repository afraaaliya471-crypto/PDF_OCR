"""
Step 3 of the pipeline: run OCR on a page image to get raw text.

This is deliberately "dumb" right now — it just returns whatever text
Tesseract can read off the image, in reading order. No understanding of
what a "vendor name" or "invoice number" is yet. That understanding gets
layered on top in a later step (field_extraction.py), once this raw
text step is solid.
"""
from PIL import Image
import pytesseract

# On Windows, if Tesseract isn't on your PATH, uncomment and set this:
# pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


def run_ocr(image: Image.Image) -> str:
    """Return raw OCR'd text for a single page image."""
    text = pytesseract.image_to_string(image)
    return text.strip()
