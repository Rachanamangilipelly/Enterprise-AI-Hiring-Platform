"""Section-aware overlapping text chunker preserving page and heading metadata."""

import re
from dataclasses import dataclass

from app.ai.rag.pdf_extractor import ExtractedPage

SECTION_HEADINGS = (
    "summary",
    "profile",
    "experience",
    "work experience",
    "skills",
    "technical skills",
    "education",
    "projects",
    "certifications",
    "requirements",
    "responsibilities",
)


@dataclass
class TextChunk:
    """Single chunk ready for embedding and pgvector storage."""

    chunk_index: int
    page_num: int
    section_name: str
    content: str


def _detect_section(line: str, current_section: str) -> str:
    normalized = re.sub(r"[:\-_]+$", "", line.strip().lower())
    if len(normalized) <= 40 and normalized in SECTION_HEADINGS:
        return normalized
    return current_section


def chunk_pages(
    pages: list[ExtractedPage],
    max_chars: int = 700,
    overlap_chars: int = 120,
) -> list[TextChunk]:
    """Split extracted pages into section-aware overlapping chunks."""
    chunks: list[TextChunk] = []
    chunk_idx = 0
    current_section = "general"

    for page in pages:
        lines = [ln.strip() for ln in page.text.splitlines() if ln.strip()]
        buffer: list[str] = []
        buffer_len = 0

        for line in lines:
            detected = _detect_section(line, current_section)
            if detected != current_section and buffer:
                content = "\n".join(buffer).strip()
                if content:
                    chunks.append(
                        TextChunk(
                            chunk_index=chunk_idx,
                            page_num=page.page_num,
                            section_name=current_section,
                            content=content,
                        )
                    )
                    chunk_idx += 1
                buffer = []
                buffer_len = 0
            current_section = detected

            if buffer_len + len(line) + 1 > max_chars and buffer:
                content = "\n".join(buffer).strip()
                if content:
                    chunks.append(
                        TextChunk(
                            chunk_index=chunk_idx,
                            page_num=page.page_num,
                            section_name=current_section,
                            content=content,
                        )
                    )
                    chunk_idx += 1
                # Keep trailing overlap
                tail = content[-overlap_chars:] if overlap_chars > 0 else ""
                buffer = [tail, line] if tail else [line]
                buffer_len = sum(len(x) for x in buffer) + 1
            else:
                buffer.append(line)
                buffer_len += len(line) + 1

        if buffer:
            content = "\n".join(buffer).strip()
            if content:
                chunks.append(
                    TextChunk(
                        chunk_index=chunk_idx,
                        page_num=page.page_num,
                        section_name=current_section,
                        content=content,
                    )
                )
                chunk_idx += 1

    return chunks


def chunk_plain_text(
    text: str,
    max_chars: int = 700,
    overlap_chars: int = 120,
) -> list[TextChunk]:
    """Convenience helper to chunk plain text (such as a Job Description)."""
    return chunk_pages(
        [ExtractedPage(page_num=1, text=text)], max_chars=max_chars, overlap_chars=overlap_chars
    )
