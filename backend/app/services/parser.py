from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from bs4 import BeautifulSoup
from docx import Document as DocxDocument
from pypdf import PdfReader


@dataclass
class ParsedSection:
    text: str
    page_number: int | None = None


MAX_HTML_CHARS = 30000


def parse_document(file_path: Path) -> list[ParsedSection]:
    suffix = file_path.suffix.lower()
    if suffix == '.pdf':
        return _parse_pdf(file_path)
    if suffix == '.docx':
        return _parse_docx(file_path)
    if suffix in {'.html', '.htm'}:
        return _parse_html(file_path)
    if suffix in {'.txt', '.md'}:
        return _parse_text(file_path)
    raise ValueError(f'Unsupported file type: {suffix}')


def _parse_pdf(file_path: Path) -> list[ParsedSection]:
    reader = PdfReader(str(file_path))
    sections: list[ParsedSection] = []
    for index, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ''
        text = _normalize_text(text)
        if text:
            sections.append(ParsedSection(text=text, page_number=index))
    return sections


def _parse_docx(file_path: Path) -> list[ParsedSection]:
    document = DocxDocument(str(file_path))
    paragraphs = [paragraph.text.strip() for paragraph in document.paragraphs if paragraph.text.strip()]
    text = _normalize_text('\n'.join(paragraphs))
    return [ParsedSection(text=text, page_number=None)] if text else []


def _parse_html(file_path: Path) -> list[ParsedSection]:
    html = file_path.read_text(encoding='utf-8', errors='ignore')
    soup = BeautifulSoup(html, 'html.parser')

    for tag in soup([
        'script',
        'style',
        'noscript',
        'svg',
        'iframe',
        'header',
        'footer',
        'nav',
        'aside',
        'form',
        'button',
        'input',
        'select',
        'textarea',
    ]):
        tag.decompose()

    junk_selectors = [
        '[role="navigation"]',
        '[role="banner"]',
        '[role="contentinfo"]',
        '[role="complementary"]',
        '.sidebar',
        '.nav',
        '.navbar',
        '.menu',
        '.footer',
        '.header',
        '.cookie',
        '.cookies',
        '.advert',
        '.ads',
        '.promo',
        '.popup',
        '.modal',
        '.breadcrumb',
        '.breadcrumbs',
    ]
    for selector in junk_selectors:
        for tag in soup.select(selector):
            tag.decompose()

    root = soup.find('main') or soup.find('article') or soup.body or soup

    blocks: list[str] = []

    if soup.title and soup.title.string:
        title = _normalize_text(soup.title.string)
        if title:
            blocks.append(title)

    for tag in root.find_all(['h1', 'h2', 'h3', 'h4', 'p', 'li']):
        text = _normalize_text(tag.get_text(' ', strip=True))
        if not text:
            continue

        if len(text) < 25 and tag.name not in {'h1', 'h2', 'h3', 'h4'}:
            continue

        # Skip lines that are mostly just URLs or link-like junk
        if _looks_like_url_junk(text):
            continue

        blocks.append(text)

    if not blocks:
        raw_text = root.get_text('\n', strip=True)
        normalized = _normalize_text(raw_text)
        if normalized:
            blocks.append(normalized)

    deduped_blocks = _dedupe_preserve_order(blocks)
    combined = '\n\n'.join(deduped_blocks)

    # Remove raw URLs that often repeat in headers/footers
    combined = re.sub(r'https?://\S+', '', combined)
    combined = re.sub(r'www\.\S+', '', combined)

    # Remove duplicate lines after URL cleanup
    combined = _dedupe_lines(combined)

    # Hard cap to avoid huge noisy prompts from long webpages
    combined = combined[:MAX_HTML_CHARS].strip()
    combined = _normalize_text(combined)

    return [ParsedSection(text=combined, page_number=None)] if combined else []


def _parse_text(file_path: Path) -> list[ParsedSection]:
    text = file_path.read_text(encoding='utf-8', errors='ignore')
    text = _normalize_text(text)
    return [ParsedSection(text=text, page_number=None)] if text else []


def _normalize_text(text: str) -> str:
    lines = [line.strip() for line in text.splitlines()]
    cleaned = [line for line in lines if line]
    return '\n'.join(cleaned).strip()


def _dedupe_preserve_order(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []

    for item in items:
        key = item.strip().lower()
        if not key or key in seen:
            continue
        seen.add(key)
        result.append(item)

    return result


def _dedupe_lines(text: str) -> str:
    seen: set[str] = set()
    cleaned: list[str] = []

    for line in text.splitlines():
        normalized = line.strip()
        if not normalized:
            continue
        key = normalized.lower()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(normalized)

    return '\n'.join(cleaned)


def _looks_like_url_junk(text: str) -> bool:
    lowered = text.strip().lower()

    if lowered.startswith('http://') or lowered.startswith('https://') or lowered.startswith('www.'):
        return True

    if re.fullmatch(r'[\w\-/.:?=&%#]+', lowered) and ('.com' in lowered or '.org' in lowered or '.net' in lowered):
        return True

    return False