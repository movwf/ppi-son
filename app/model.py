import os
import re
import torch
import logging
from typing import List, Dict, Any
from gliner import GLiNER

logger = logging.getLogger("ppi_obfuscator.model")

DEFAULT_MODEL_NAME = "urchade/gliner_large-v2.1"

DEFAULT_LABELS = [
    "person",
    "organization",
    "location",
    "address",
    "email",
    "phone number",
    "national ID number",
    "ip address",
    "date of birth",
    "credit card number",
    "bank account number",
    "passport number"
]

# Regex patterns for fallback / high-precision entity detection
REGEX_PATTERNS = {
    "email": (r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b', 0.99),
    "kep_address": (r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]*kep\.tr\b', 0.99),
    "ip address": (r'\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b', 0.98),
    "phone number": (r'(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{2}[-.\s]?\d{2}\b', 0.90),
    "national ID number": (r'\b[1-9][0-9]{10}\b', 0.85),  # TC Kimlik No format (11 digits starting with non-zero)
    "credit card number": (r'\b(?:\d[ -]*?){13,16}\b', 0.92),
}

class GLiNERManager:
    _instance = None

    def __init__(self, model_name: str = DEFAULT_MODEL_NAME):
        self.model_name = model_name
        self.model = None
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.is_loaded = False

    @classmethod
    def get_instance(cls, model_name: str = DEFAULT_MODEL_NAME) -> "GLiNERManager":
        if cls._instance is None:
            cls._instance = cls(model_name)
        return cls._instance

    def load_model(self):
        if self.is_loaded and self.model is not None:
            return
        
        logger.info(f"Loading GLiNER model '{self.model_name}' on device '{self.device}'...")
        try:
            self.model = GLiNER.from_pretrained(self.model_name)
            if self.device == "cuda":
                self.model = self.model.to(self.device)
            self.is_loaded = True
            logger.info(f"GLiNER model '{self.model_name}' loaded successfully.")
        except Exception as e:
            logger.error(f"Failed to load GLiNER model: {e}")
            raise e

    def predict(
        self,
        text: str,
        labels: List[str] = None,
        threshold: float = 0.35,
        use_regex_fallback: bool = True
    ) -> List[Dict[str, Any]]:
        if not self.is_loaded or self.model is None:
            self.load_model()

        if not labels:
            labels = DEFAULT_LABELS

        # Get GLiNER predictions
        raw_entities = self.model.predict_entities(text, labels, threshold=threshold)
        
        entities = []
        for ent in raw_entities:
            entities.append({
                "text": ent["text"],
                "label": ent["label"],
                "score": float(ent["score"]),
                "start": int(ent["start"]),
                "end": int(ent["end"]),
                "source": "gliner"
            })

        logger.info(f"GLiNER predictions: {raw_entities}")

        

        if use_regex_fallback:
            regex_entities = self._extract_regex_entities(text)
            # Merge regex entities (avoid overlapping duplicates)
            for r_ent in regex_entities:
                overlapping = False
                for g_ent in entities:
                    if not (r_ent["end"] <= g_ent["start"] or r_ent["start"] >= g_ent["end"]):
                        overlapping = True
                        # If regex is higher score or specialized type (like email/ip), prefer regex label
                        if r_ent["score"] > g_ent["score"]:
                            g_ent["label"] = r_ent["label"]
                            g_ent["score"] = r_ent["score"]
                        break
                if not overlapping:
                    entities.append(r_ent)

        # Sort by start index
        entities.sort(key=lambda x: x["start"])
        return entities

    def _extract_regex_entities(self, text: str) -> List[Dict[str, Any]]:
        results = []
        for label, (pattern, score) in REGEX_PATTERNS.items():
            for match in re.finditer(pattern, text):
                matched_text = match.group().strip()
                if len(matched_text) < 3 and label not in ["ip address"]:
                    continue
                results.append({
                    "text": matched_text,
                    "label": "email" if label == "kep_address" else label,
                    "score": score,
                    "start": match.start(),
                    "end": match.end(),
                    "source": "regex"
                })
        return results
