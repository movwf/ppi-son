from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field

class EntityOccurrence(BaseModel):
    start: int
    end: int
    page: int = 1
    context: Optional[str] = None

class ExtractedEntity(BaseModel):
    id: str
    text: str
    label: str
    score: float
    count: int
    occurrences: List[EntityOccurrence] = []
    strategy: str = "synthetic"  # synthetic, token, redaction, hash, custom
    replacement: str

class ExtractionRequestOptions(BaseModel):
    labels: List[str] = [
        "person", "organization", "location", "address", 
        "email", "phone number", "national ID number", 
        "ip address", "date of birth", "credit card number"
    ]
    threshold: float = 0.35
    use_regex_fallback: bool = True

class ExtractionResponse(BaseModel):
    document_id: str
    filename: str
    total_pages: int
    character_count: int
    raw_text: str
    entities: List[ExtractedEntity]
    suggested_labels: List[str]

class EntityMappingItem(BaseModel):
    id: str
    text: str
    label: str
    strategy: str = "synthetic" # synthetic, token, redaction, hash, custom
    replacement: str
    enabled: bool = True

class ObfuscateRequest(BaseModel):
    document_id: str
    raw_text: Optional[str] = None
    mappings: List[EntityMappingItem]
    redact_pdf: bool = True

class ObfuscateResponse(BaseModel):
    document_id: str
    obfuscated_text: str
    total_replacements: int
    entities_count: int
    pdf_available: bool
    pdf_download_url: Optional[str] = None
    map_download_url: Optional[str] = None
