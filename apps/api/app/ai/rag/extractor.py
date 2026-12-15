"""PDF & text extraction with PyMuPDF + pdfplumber fallback and text cleaning."""

import io
import re
from dataclasses import dataclass


@dataclass
class ExtractedPage:
    """Cleaned text extracted from a single document page."""

    page_num: int
    text: str


def clean_extracted_text(raw: str) -> str:
    """Normalize whitespace and remove noisy control characters while keeping headings."""
    cleaned = raw.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def extract_pdf_pages(pdf_bytes: bytes) -> list[ExtractedPage]:
    """Extract text page-by-page using PyMuPDF first, enriching with pdfplumber if sparse."""
    pages: list[ExtractedPage] = []
    try:
        import fitz  # PyMuPDF

        with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
            for idx, page in enumerate(doc, start=1):
                text = clean_extracted_text(page.get_text("text") or "")
                pages.append(ExtractedPage(page_num=idx, text=text))
    except Exception:
        pages = []

    if not pages or all(len(p.text) < 20 for p in pages):
        try:
            import pdfplumber

            plumber_pages: list[ExtractedPage] = []
            with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
                for idx, page in enumerate(pdf.pages, start=1):
                    text = clean_extracted_text(page.extract_text() or "")
                    plumber_pages.append(ExtractedPage(page_num=idx, text=text))
            if any(p.text for p in plumber_pages):
                pages = plumber_pages
        except Exception:
            pass

    return [p for p in pages if p.text]


def extract_plain_text(text: str) -> list[ExtractedPage]:
    """Wrap raw text as a single cleaned ExtractedPage."""
    cleaned = clean_extracted_text(text)
    return [ExtractedPage(page_num=1, text=cleaned)] if cleaned else []
