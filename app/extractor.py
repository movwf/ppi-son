import fitz  # PyMuPDF
import os
import uuid
from typing import Dict, Any, List, Tuple

class PDFExtractor:
    @staticmethod
    def extract_from_bytes(pdf_bytes: bytes) -> Dict[str, Any]:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        pages_text = []
        full_text = ""
        page_offsets = []

        current_offset = 0
        for i, page in enumerate(doc):
            p_text = page.get_text()
            pages_text.append({
                "page": i + 1,
                "text": p_text,
                "start_char": current_offset,
                "end_char": current_offset + len(p_text)
            })
            page_offsets.append((current_offset, current_offset + len(p_text), i + 1))
            full_text += p_text
            current_offset += len(p_text)

        doc.close()
        return {
            "total_pages": len(pages_text),
            "full_text": full_text,
            "pages": pages_text,
            "page_offsets": page_offsets
        }

    @staticmethod
    def get_page_for_char_index(index: int, page_offsets: List[Tuple[int, int, int]]) -> int:
        for start, end, page_num in page_offsets:
            if start <= index <= end:
                return page_num
        return 1
