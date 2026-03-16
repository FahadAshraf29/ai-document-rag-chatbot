from __future__ import annotations

import re
from dataclasses import dataclass

from app.services.parser import ParsedSection


@dataclass
class TextChunk:
    text: str
    chunk_index: int
    page_number: int | None = None


def chunk_sections(sections: list[ParsedSection], chunk_size: int, overlap: int) -> list[TextChunk]:
    chunks: list[TextChunk] = []
    chunk_index = 0

    for section in sections:
        normalized = re.sub(r'\s+', ' ', section.text).strip()
        if not normalized:
            continue

        start = 0
        while start < len(normalized):
            end = min(len(normalized), start + chunk_size)
            chunk_text = normalized[start:end].strip()
            if chunk_text:
                chunks.append(TextChunk(text=chunk_text, chunk_index=chunk_index, page_number=section.page_number))
                chunk_index += 1
            if end >= len(normalized):
                break
            start = max(0, end - overlap)

    return chunks
