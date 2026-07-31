import os
import json
import uuid
import logging
from typing import List, Optional
from fastapi import FastAPI, File, UploadFile, Form, HTTPException, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.schemas import (
    ExtractionRequestOptions,
    ExtractionResponse,
    ObfuscateRequest,
    ObfuscateResponse,
    EntityMappingItem
)
from app.model import GLiNERManager, DEFAULT_LABELS
from app.extractor import PDFExtractor
from app.obfuscator import ObfuscatorEngine

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ppi_obfuscator.main")

UPLOAD_DIR = os.path.abspath("uploads")
OUTPUT_DIR = os.path.abspath("outputs")
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

app = FastAPI(
    title="PPI Obfuscator API",
    description="Privacy & Sensitive Data Obfuscation system powered by GLiNER large model",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize model loader in background / lazy
gliner_manager = GLiNERManager.get_instance()

@app.on_event("startup")
async def startup_event():
    logger.info("Initializing PPI Obfuscator FastAPI Server...")
    # Pre-load GLiNER model
    try:
        gliner_manager.load_model()
    except Exception as e:
        logger.warning(f"Deferred GLiNER model load: {e}")

@app.get("/api/health")
def get_health():
    return {
        "status": "healthy",
        "model_loaded": gliner_manager.is_loaded,
        "model_name": gliner_manager.model_name,
        "device": gliner_manager.device,
        "default_labels": DEFAULT_LABELS
    }

@app.post("/api/extract", response_model=ExtractionResponse)
async def extract_sensitive_data(
    file: Optional[UploadFile] = File(None),
    raw_text_input: Optional[str] = Form(None),
    labels: Optional[str] = Form(None),  # Comma separated labels
    threshold: float = Form(0.35),
    use_regex: bool = Form(True)
):
    doc_id = str(uuid.uuid4())
    filename = "document.pdf"
    full_text = ""
    total_pages = 1
    page_offsets = []

    parsed_labels = DEFAULT_LABELS
    if labels:
        parsed_labels = [l.strip() for l in labels.split(",") if l.strip()]

    if file and file.filename:
        filename = file.filename
        content = await file.read()
        
        # Save uploaded PDF
        upload_path = os.path.join(UPLOAD_DIR, f"{doc_id}.pdf")
        with open(upload_path, "wb") as f:
            f.write(content)

        if filename.lower().endswith(".pdf"):
            extracted = PDFExtractor.extract_from_bytes(content)
            full_text = extracted["full_text"]
            total_pages = extracted["total_pages"]
            page_offsets = extracted["page_offsets"]
        else:
            # Plain text file
            full_text = content.decode("utf-8", errors="ignore")
    elif raw_text_input:
        filename = "text_input.txt"
        full_text = raw_text_input
        # Save as text document
        text_path = os.path.join(UPLOAD_DIR, f"{doc_id}.txt")
        with open(text_path, "w", encoding="utf-8") as f:
            f.write(full_text)
    else:
        raise HTTPException(status_code=400, detail="Please upload a PDF file or provide text input.")

    if not full_text.strip():
        raise HTTPException(status_code=400, detail="Could not extract text from document.")

    # Save raw text for session reference
    raw_text_path = os.path.join(UPLOAD_DIR, f"{doc_id}_raw.txt")
    with open(raw_text_path, "w", encoding="utf-8") as f:
        f.write(full_text)

    # Run GLiNER prediction
    raw_predictions = gliner_manager.predict(
        text=full_text,
        labels=parsed_labels,
        threshold=threshold,
        use_regex_fallback=use_regex
    )

    # Group predictions into entity mapping schema
    entities = ObfuscatorEngine.create_entity_mappings(
        raw_text=full_text,
        predicted_entities=raw_predictions,
        page_offsets=page_offsets
    )

    return ExtractionResponse(
        document_id=doc_id,
        filename=filename,
        total_pages=total_pages,
        character_count=len(full_text),
        raw_text=full_text,
        entities=entities,
        suggested_labels=parsed_labels
    )

@app.post("/api/obfuscate", response_model=ObfuscateResponse)
async def obfuscate_document(req: ObfuscateRequest):
    doc_id = req.document_id
    raw_text_path = os.path.join(UPLOAD_DIR, f"{doc_id}_raw.txt")
    pdf_path = os.path.join(UPLOAD_DIR, f"{doc_id}.pdf")

    raw_text = req.raw_text
    if not raw_text and os.path.exists(raw_text_path):
        with open(raw_text_path, "r", encoding="utf-8") as f:
            raw_text = f.read()

    if not raw_text:
        raise HTTPException(status_code=404, detail="Document text not found.")

    # Apply text obfuscation
    obfuscated_text, total_replacements = ObfuscatorEngine.obfuscate_text(
        text=raw_text,
        mappings=req.mappings
    )

    # Process PDF redaction if PDF exists
    pdf_available = False
    pdf_download_url = None
    if req.redact_pdf and os.path.exists(pdf_path):
        try:
            with open(pdf_path, "rb") as f:
                pdf_bytes = f.read()
            
            redacted_pdf = ObfuscatorEngine.redact_pdf_bytes(pdf_bytes, req.mappings)
            out_pdf_path = os.path.join(OUTPUT_DIR, f"{doc_id}_obfuscated.pdf")
            with open(out_pdf_path, "wb") as f:
                f.write(redacted_pdf)

            pdf_available = True
            pdf_download_url = f"/api/download/pdf/{doc_id}"
        except Exception as e:
            logger.error(f"Error generating redacted PDF: {e}")

    # Save JSON mapping file
    map_data = {
        "document_id": doc_id,
        "total_replacements": total_replacements,
        "mappings": [m.dict() for m in req.mappings]
    }
    map_path = os.path.join(OUTPUT_DIR, f"{doc_id}_map.json")
    with open(map_path, "w", encoding="utf-8") as f:
        json.dump(map_data, f, indent=2, ensure_ascii=False)

    map_download_url = f"/api/download/map/{doc_id}"

    return ObfuscateResponse(
        document_id=doc_id,
        obfuscated_text=obfuscated_text,
        total_replacements=total_replacements,
        entities_count=len(req.mappings),
        pdf_available=pdf_available,
        pdf_download_url=pdf_download_url,
        map_download_url=map_download_url
    )

@app.get("/api/download/pdf/{doc_id}")
def download_pdf(doc_id: str):
    out_pdf_path = os.path.join(OUTPUT_DIR, f"{doc_id}_obfuscated.pdf")
    if not os.path.exists(out_pdf_path):
        raise HTTPException(status_code=404, detail="Obfuscated PDF file not found.")
    return FileResponse(
        out_pdf_path,
        media_type="application/pdf",
        filename=f"obfuscated_document_{doc_id[:8]}.pdf"
    )

@app.get("/api/download/map/{doc_id}")
def download_map(doc_id: str):
    map_path = os.path.join(OUTPUT_DIR, f"{doc_id}_map.json")
    if not os.path.exists(map_path):
        raise HTTPException(status_code=404, detail="Mapping file not found.")
    return FileResponse(
        map_path,
        media_type="application/json",
        filename=f"obfuscation_map_{doc_id[:8]}.json"
    )

@app.get("/api/sample")
async def load_sample_document():
    sample_path = os.path.abspath("example-data.pdf")
    if not os.path.exists(sample_path):
        raise HTTPException(status_code=404, detail="Sample PDF document not found.")
    
    with open(sample_path, "rb") as f:
        content = f.read()

    doc_id = "sample_doc"
    upload_path = os.path.join(UPLOAD_DIR, f"{doc_id}.pdf")
    with open(upload_path, "wb") as f:
        f.write(content)

    extracted = PDFExtractor.extract_from_bytes(content)
    full_text = extracted["full_text"]

    raw_text_path = os.path.join(UPLOAD_DIR, f"{doc_id}_raw.txt")
    with open(raw_text_path, "w", encoding="utf-8") as f:
        f.write(full_text)

    raw_predictions = gliner_manager.predict(
        text=full_text,
        labels=DEFAULT_LABELS,
        threshold=0.35,
        use_regex_fallback=True
    )

    entities = ObfuscatorEngine.create_entity_mappings(
        raw_text=full_text,
        predicted_entities=raw_predictions,
        page_offsets=extracted["page_offsets"]
    )

    return ExtractionResponse(
        document_id=doc_id,
        filename="example-data.pdf",
        total_pages=extracted["total_pages"],
        character_count=len(full_text),
        raw_text=full_text,
        entities=entities,
        suggested_labels=DEFAULT_LABELS
    )

# Mount static files
app.mount("/static", StaticFiles(directory="app/static"), name="static")

@app.get("/", response_class=HTMLResponse)
def index_page():
    html_file = os.path.join("app", "static", "index.html")
    if os.path.exists(html_file):
        with open(html_file, "r", encoding="utf-8") as f:
            return f.read()
    return "<h1>PPI Obfuscator Running</h1>"
