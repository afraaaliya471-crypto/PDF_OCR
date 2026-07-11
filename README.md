# PR/PO Document Intake

Reads an uploaded invoice/contract and pulls text out of it. Built in stages —
this repo currently implements **Stage 1** only.

## Pipeline stages

- [x] **Stage 1 — OCR**: PDF/image → page images → raw OCR text (this repo)
- [ ] **Stage 2 — Field extraction**: raw OCR text → structured fields (vendor,
      invoice number, amounts, line items) via an LLM
- [ ] **Stage 3 — Review UI**: structured fields shown in an editable PR/PO
      form for a human to confirm/correct
- [ ] **Stage 4 — D365 push**: confirmed data written into D365 F&O via OData

Each stage builds on the last without throwing away the previous one — Stage 2
will call into this same OCR output rather than replacing it.

## Project structure

```
pr-po-extraction/
├── backend/
│   ├── app/
│   │   ├── main.py         # FastAPI app + /api/documents/extract-text endpoint
│   │   ├── pdf_utils.py     # PDF -> page images (PyMuPDF)
│   │   └── ocr_utils.py     # page image -> raw text (Tesseract)
│   ├── storage/uploads/     # uploaded files land here (gitignored)
│   └── requirements.txt
└── frontend/
    ├── index.html
    ├── style.css
    └── app.js                # calls the API, renders OCR text per page
```

## Running it

### 1. Backend

You need the Tesseract OCR binary installed separately (it's not a Python
package, `pytesseract` just calls out to it):

- **macOS**: `brew install tesseract`
- **Ubuntu/Debian**: `sudo apt install tesseract-ocr`
- **Windows**: install from https://github.com/UB-Mannheim/tesseract/wiki,
  then in `backend/app/ocr_utils.py` uncomment the line setting
  `pytesseract.pytesseract.tesseract_cmd` to your install path.

Then:

```bash
cd backend
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Check it's up: open http://localhost:8000/health — should return `{"status":"ok"}`.

### 2. Frontend

No build step. Just open `frontend/index.html` directly in a browser
(double-click it, or use VS Code's "Live Server" extension for auto-reload).

Upload a PDF or image and you'll see the raw OCR text per page — this is the
ground truth Stage 2 will work from once we add field extraction.

## What to expect from this stage

Tesseract does fine on clean, text-heavy, well-scanned documents. It will
struggle with skewed scans, low-resolution phone photos, tables, and stamps/
handwriting. Run a few of your real invoice/contract samples through this and
see where it breaks — that's useful signal for whether Stage 2 needs an
LLM-based extraction step to also improve on OCR quality (which vision models
often do), or whether a preprocessing step (deskew/denoise) is worth adding
here first.
