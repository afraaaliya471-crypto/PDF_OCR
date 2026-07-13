# PDF OCR — Invoice & PO Intake

A document intake tool built for Tanseeq. You drop in an invoice or purchase order PDF, it reads the text, pulls out the key fields, and lets you review and correct before confirming.

Built in stages so each piece can be tested and verified before the next one is added.

---

## What it does

| Stage | Status | Description |
|-------|--------|-------------|
| OCR | Done | Reads text from PDF — native text first, falls back to Tesseract for scans |
| Field extraction | Done | Pulls vendor name, invoice number, amounts, line items from raw text |
| Review UI | Done | Editable form, reviewed data saved to local database |
| D365 push | Planned | Send confirmed data to Dynamics 365 F&O via OData |

---

## Stack

**Backend** — Python 3.11+, FastAPI, PyMuPDF, Tesseract OCR, SQLite

**Frontend** — Plain HTML/CSS/JS, no build step

---

## Running locally

### 1. Install Tesseract

Tesseract is an external binary — it's not a Python package.

- **Windows:** download from [UB-Mannheim](https://github.com/UB-Mannheim/tesseract/wiki), run the installer (adds to PATH automatically)
- **macOS:** `brew install tesseract`
- **Ubuntu:** `sudo apt install tesseract-ocr`

### 2. Start the backend

```bash
cd backend
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate

pip install -r requirements.txt --only-binary=:all:
uvicorn app.main:app --reload --port 8765
```

Check it's running: [http://localhost:8765/health](http://localhost:8765/health)

### 3. Open the frontend

Open `frontend/index.html` directly in your browser. No build step needed.

To point to a different backend server, edit `frontend/config.js`:

```js
const CONFIG = {
  API_BASE: "http://your-server:8765",
};
```

---

## Running with Docker

Tesseract is baked into the image so no manual install is needed.

```bash
docker build -t pdf-ocr .
docker run -p 8765:8765 pdf-ocr
```

---

## API

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Server + Tesseract status |
| POST | `/api/documents/extract-text` | Upload file, get OCR + extracted fields |
| GET | `/api/documents` | List recent uploads |
| GET | `/api/documents/{id}` | Get document and its review |
| POST | `/api/documents/{id}/review` | Save reviewed/corrected fields |
| GET | `/api/documents/{id}/review` | Get latest saved review |

Interactive API docs available at [http://localhost:8765/docs](http://localhost:8765/docs).

---

## Project structure

```
├── backend/
│   ├── app/
│   │   ├── main.py              # API routes and request handling
│   │   ├── database.py          # SQLite persistence
│   │   ├── pdf_utils.py         # PDF to text / PDF to images
│   │   ├── ocr_utils.py         # Tesseract wrapper
│   │   └── field_extraction.py  # Rule-based field parsing
│   ├── storage/
│   │   └── uploads/             # Runtime uploads (gitignored)
│   └── requirements.txt
├── frontend/
│   ├── index.html
│   ├── app.js
│   ├── style.css
│   └── config.js                # API base URL config
├── Dockerfile
└── generate_dummy_invoices.py   # Test data generator
```

---

## Generating test invoices

Sample Gulf-region invoices (AED, TRN numbers, common vendor layouts) can be generated with:

```bash
python generate_dummy_invoices.py
```

---

## Contributing

Aaliya — [@afraaaliya471-crypto](https://github.com/afraaaliya471-crypto)
