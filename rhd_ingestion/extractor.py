"""Extract text and page numbers from PDF and HTML railway circulars."""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List
from bs4 import BeautifulSoup
import fitz  # PyMuPDF


def read_pdf_sections(file_path: Path) -> List[Dict[str, object]]:
    sections: List[Dict[str, object]] = []
    with fitz.open(file_path) as doc:
        for page_num, page in enumerate(doc, start=1):
            content = page.get_text("text").strip()
            if content:
                sections.append({"page": page_num, "text": content})
    return sections


def read_html_sections(file_path: Path) -> List[Dict[str, object]]:
    html_raw = file_path.read_text(encoding="utf-8", errors="ignore")
    parsed = BeautifulSoup(html_raw, "html.parser")
    for tag in parsed(["script", "style", "nav", "footer", "header"]):
        tag.decompose()
    lines = [line.strip() for line in parsed.get_text("\n").splitlines() if line.strip()]
    cleaned_text = "\n".join(lines)
    if not cleaned_text:
        return []
    return [{"page": None, "text": cleaned_text}]


def extract_document(path: str | Path) -> List[Dict[str, object]]:
    target = Path(path)
    ext = target.suffix.lower()
    if ext == ".pdf":
        return read_pdf_sections(target)
    if ext in {".html", ".htm"}:
        return read_html_sections(target)
    raise ValueError(f"Unsupported circular format: {ext}")
