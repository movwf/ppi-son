import re
import fitz  # PyMuPDF
import hashlib
from typing import List, Dict, Any, Tuple
from faker import Faker
from app.schemas import ExtractedEntity, EntityOccurrence, EntityMappingItem

fake = Faker()

# Category counters for token generation e.g. [PERSON_1], [ORGANIZATION_1]
LABEL_TOKEN_MAP = {
    "person": "PERSON",
    "organization": "ORG",
    "location": "LOCATION",
    "address": "ADDRESS",
    "email": "EMAIL",
    "phone number": "PHONE",
    "national ID number": "NATIONAL_ID",
    "ip address": "IP_ADDR",
    "date of birth": "DOB",
    "credit card number": "CARD_NO",
    "bank account number": "BANK_ACC",
    "passport number": "PASSPORT"
}

class ObfuscatorEngine:
    @staticmethod
    def generate_synthetic_value(label: str, seed: str = None) -> str:
        """Generates realistic synthetic replacement data using Faker."""
        label_lower = label.lower()
        if "person" in label_lower or "name" in label_lower:
            return fake.name()
        elif "organization" in label_lower or "company" in label_lower:
            return fake.company()
        elif "email" in label_lower:
            return fake.company_email()
        elif "phone" in label_lower:
            return fake.phone_number()
        elif "address" in label_lower or "location" in label_lower:
            return fake.address().replace("\n", ", ")
        elif "ip" in label_lower:
            return fake.ipv4()
        elif "id" in label_lower or "national" in label_lower:
            return str(fake.random_number(digits=11, fix_len=True))
        elif "date" in label_lower or "birth" in label_lower:
            return fake.date_of_birth().strftime("%d.%m.%Y")
        elif "card" in label_lower or "bank" in label_lower:
            return fake.credit_card_number()
        else:
            return f"[ANONYMIZED_{label.upper().replace(' ', '_')}]"

    @classmethod
    def create_entity_mappings(
        cls,
        raw_text: str,
        predicted_entities: List[Dict[str, Any]],
        page_offsets: List[Tuple[int, int, int]] = None
    ) -> List[ExtractedEntity]:
        """Groups raw GLiNER entity predictions into unique entity mapping objects."""
        # Deduplicate and group by lowercased text string
        grouped: Dict[str, Dict[str, Any]] = {}
        type_counters: Dict[str, int] = {}

        for ent in predicted_entities:
            text = ent["text"].strip()
            if not text:
                continue
            
            clean_key = text.lower()
            label = ent["label"]
            score = ent["score"]
            start = ent["start"]
            end = ent["end"]

            # Determine page number
            page_num = 1
            if page_offsets:
                for p_start, p_end, p_no in page_offsets:
                    if p_start <= start <= p_end:
                        page_num = p_no
                        break

            context_start = max(0, start - 30)
            context_end = min(len(raw_text), end + 30)
            context_snippet = raw_text[context_start:context_end].replace("\n", " ")

            occurrence = EntityOccurrence(
                start=start,
                end=end,
                page=page_num,
                context=f"...{context_snippet}..."
            )

            if clean_key not in grouped:
                # Assign counter for token generation
                token_tag = LABEL_TOKEN_MAP.get(label, label.upper().replace(" ", "_"))
                type_counters[token_tag] = type_counters.get(token_tag, 0) + 1
                token_val = f"[{token_tag}_{type_counters[token_tag]}]"

                synthetic_val = cls.generate_synthetic_value(label, clean_key)

                grouped[clean_key] = {
                    "id": f"ent_{hashlib.md5(clean_key.encode()).hexdigest()[:8]}",
                    "text": text,
                    "label": label,
                    "score": score,
                    "occurrences": [occurrence],
                    "token_val": token_val,
                    "synthetic_val": synthetic_val
                }
            else:
                grouped[clean_key]["occurrences"].append(occurrence)
                # Keep highest confidence score
                if score > grouped[clean_key]["score"]:
                    grouped[clean_key]["score"] = score

        extracted_entities = []
        for key, item in grouped.items():
            extracted_entities.append(
                ExtractedEntity(
                    id=item["id"],
                    text=item["text"],
                    label=item["label"],
                    score=round(item["score"], 3),
                    count=len(item["occurrences"]),
                    occurrences=item["occurrences"],
                    strategy="synthetic",  # Default strategy
                    replacement=item["synthetic_val"]
                )
            )

        # Sort entities by label then frequency/length
        extracted_entities.sort(key=lambda x: (x.label, -len(x.text)))
        return extracted_entities

    @classmethod
    def obfuscate_text(cls, text: str, mappings: List[EntityMappingItem]) -> Tuple[str, int]:
        """
        Replaces entity strings in the raw text with mapped replacement tokens.
        Sorts mappings by length descending to prevent partial replacements.
        """
        # Filter enabled mappings
        active_mappings = [m for m in mappings if m.enabled and m.text.strip()]
        
        # Sort by text length descending so longer phrases match before substrings
        active_mappings.sort(key=lambda m: len(m.text), reverse=True)

        obfuscated_text = text
        total_replacements = 0

        for item in active_mappings:
            target_str = item.text
            replacement_val = item.replacement

            if item.strategy == "redaction":
                replacement_val = "█" * min(len(target_str), 12)
            elif item.strategy == "hash":
                h = hashlib.sha256(target_str.encode()).hexdigest()[:8]
                replacement_val = f"[HASH-{h}]"
            elif item.strategy == "token" and not replacement_val.startswith("["):
                token_tag = LABEL_TOKEN_MAP.get(item.label, item.label.upper().replace(" ", "_"))
                replacement_val = f"[{token_tag}]"

            # Escape special regex characters in target_str
            pattern = re.compile(re.escape(target_str), re.IGNORECASE)
            
            # Count matches
            matches = len(pattern.findall(obfuscated_text))
            if matches > 0:
                obfuscated_text = pattern.sub(replacement_val, obfuscated_text)
                total_replacements += matches

        return obfuscated_text, total_replacements

    @classmethod
    def redact_pdf_bytes(
        cls,
        pdf_bytes: bytes,
        mappings: List[EntityMappingItem],
        redact_fill_color: Tuple[float, float, float] = (0.1, 0.1, 0.1)
    ) -> bytes:
        """
        Applies redactions/swaps to a PDF document using PyMuPDF (fitz).
        Draws redaction annotations over sensitive target entities.
        """
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")

        active_mappings = [m for m in mappings if m.enabled and m.text.strip()]
        active_mappings.sort(key=lambda m: len(m.text), reverse=True)

        for page in doc:
            for item in active_mappings:
                target_str = item.text
                replacement_val = item.replacement
                
                # Search for target_str bounding boxes on current page
                rects = page.search_for(target_str)
                for rect in rects:
                    if item.strategy == "redaction":
                        # Solid blackout annotation
                        page.add_redact_annot(rect, fill=redact_fill_color)
                    else:
                        # Redact and add replacement text annotation
                        page.add_redact_annot(
                            rect,
                            text=replacement_val,
                            fontsize=9,
                            fill=(0.95, 0.95, 0.98),
                            text_color=(0.1, 0.2, 0.6)
                        )
            
            # Apply all redactions to current page
            page.apply_redactions()

        output_bytes = doc.tobytes()
        doc.close()
        return output_bytes
