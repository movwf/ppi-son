# PPI Obfuscator 🛡️

A modern, high-precision Sensitive Data & Privacy Obfuscation System powered by **GLiNER Large (`urchade/gliner_large-v2.1`)** zero-shot named entity recognition and **FastAPI**.

![PPI Obfuscator Architecture](https://img.shields.io/badge/Python-UV-blue?logo=python) ![FastAPI](https://img.shields.io/badge/FastAPI-0.141+-green?logo=fastapi) ![GLiNER](https://img.shields.io/badge/Model-GLiNER_Large_v2.1-purple)

---

## 🌟 Key Features

1. **Zero-Shot Entity Extraction (GLiNER Large)**:
   - Extract sensitive data entities across any language (Names, Organizations, Addresses, Emails, Phone numbers, National IDs/TC Kimlik No, IP Addresses, Credit Cards, KEP Addresses, etc.).
   - Customizable confidence threshold slider.
   - Dynamic label category toggling.

2. **Interactive Mapping & Swapping Matrix**:
   - Automatically groups unique sensitive data points.
   - Flexible replacement strategies per entity:
     - **Synthetic (Fake)**: Generates context-aware fake data via `Faker` (e.g. replacing real names with synthetic names, real emails with synthetic domain emails, real addresses with clean fake addresses).
     - **Tokens**: Swaps to categorical tokens like `[PERSON_1]`, `[EMAIL_1]`, `[PHONE_1]`.
     - **Redaction**: Blackout redaction blocks `████████`.
     - **Hashing**: One-way SHA-256 tokens `[HASH-8f3c]`.
     - **Custom**: User-defined manual replacements.

3. **PDF Document Redaction & Text Processing**:
   - Parses PDF structure using PyMuPDF (`fitz`).
   - Produces redacted PDF files with text overlay or redaction boxes preserving layout.
   - Generates side-by-side visual diffs (Original vs Obfuscated text).

4. **FastAPI REST API & Interactive UI**:
   - Modern dark mode web dashboard with glassmorphism and micro-animations.
   - Download Redacted PDFs, Obfuscated Text, and Export JSON Mapping Rules.

---

## 🚀 Quickstart

### Prerequisites
- Python 3.10+
- `uv` package manager (`curl -LsSf https://astral.sh/uv/install.sh | sh`)

### Running the Application

1. **Install Dependencies**:
   ```bash
   uv sync
   ```

2. **Start the FastAPI Server**:
   ```bash
   uv run uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```

3. **Open the Web Application**:
   Navigate to [http://localhost:8000](http://localhost:8000) in your browser.

---

## 🔌 REST API Endpoints

### `GET /api/health`
Checks server status, device (CPU/CUDA), and GLiNER model pre-loading status.

### `POST /api/extract`
Upload a PDF file or text snippet to extract sensitive entities and generate suggested mappings.
- **Parameters**: `file` (multipart), `threshold` (float), `labels` (comma-separated strings).
- **Response**: Extracted entities, confidence scores, occurrence counts, page numbers, and suggested synthetic mapping table.

### `POST /api/obfuscate`
Applies mapping rules to document text and/or PDF.
- **Request Body**:
  ```json
  {
    "document_id": "<doc_id>",
    "mappings": [
      {
        "id": "ent_1",
        "text": "Ahmet Yılmaz",
        "label": "person",
        "strategy": "synthetic",
        "replacement": "Can Kaplan",
        "enabled": true
      }
    ],
    "redact_pdf": true
  }
  ```
- **Response**: Obfuscated text, total replacements applied, download URLs for redacted PDF and JSON mapping file.

### `GET /api/sample`
Instantly loads and extracts sensitive entities from the included `example-data.pdf` demo file.

---

## 📂 Project Structure

```
ppi-son/
├── pyproject.toml         # UV project specification and dependencies
├── app/
│   ├── main.py            # FastAPI web server and REST router
│   ├── model.py           # GLiNER model manager & regex fallback engine
│   ├── extractor.py       # PDF text and layout extractor (PyMuPDF)
│   ├── obfuscator.py      # Entity mapper, synthetic swapper & PDF redactor
│   ├── schemas.py         # Pydantic data schemas
│   └── static/
│       ├── index.html     # Web dashboard UI
│       ├── styles.css     # Dark glassmorphic design system
│       └── app.js         # Interactive matrix & live diff logic
├── uploads/               # Temporary uploaded document store
├── outputs/               # Generated redacted PDFs and JSON maps
└── example-data.pdf       # Demo sample contract document
```
