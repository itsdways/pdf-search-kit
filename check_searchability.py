"""Estimate which PDF pages may need OCR, without publishing document contents."""
import argparse
import json
from pathlib import Path
import sys
import unicodedata

import pymupdf

MAX_BYTES = 25 * 1024 * 1024
MAX_PAGES = 300
GRID = 28


def has_letters(text):
    return any(unicodedata.category(c).startswith(("L", "N")) for c in text)


def raster_coverage(page_rect, images):
    """Approximate the visible union (not sum) of raster image bounding boxes."""
    covered = set()
    for image in images:
        box = pymupdf.Rect(image["bbox"]) & page_rect
        if box.is_empty:
            continue
        def index(value, offset, length):
            return max(0, min(GRID, round(GRID * (value-offset)/length)))
        cols = range(index(box.x0, page_rect.x0, page_rect.width),
                     index(box.x1, page_rect.x0, page_rect.width))
        rows = range(index(box.y0, page_rect.y0, page_rect.height),
                     index(box.y1, page_rect.y0, page_rect.height))
        covered.update((row, col) for row in rows for col in cols)
        if len(covered) == GRID**2:
            break
    return len(covered) / GRID**2


def inspect_page(page):
    # PyMuPDF reports content coordinates before page rotation.
    rect = page.rect * page.derotation_matrix
    if not (0 < rect.width < 100000 and 0 < rect.height < 100000):
        return "uncertain", "Unexpected page dimensions.", 0, 0, 0.0
    words = [w for w in page.get_text("words")
             if not (pymupdf.Rect(w[:4]) & rect).is_empty and has_letters(w[4])]
    body = []
    for word in words:
        rel_y = ((word[1] + word[3])/2 - rect.y0) / rect.height
        if .15 <= rel_y <= .85:
            body.append(word)
    images = page.get_image_info()
    if len(images) > 2000:
        return "uncertain", "Too many image objects to estimate coverage.", len(words), len(body), 0.0
    coverage = raster_coverage(rect, images)
    body_chars = sum(sum(c.isalnum() for c in w[4]) for w in body)
    if coverage >= .32 and not words:
        label, why = "likely_image_only", "A large raster image is present with no usable embedded words."
    elif coverage >= .32 and not body and 0 < len(words) <= 18:
        label, why = "likely_scan_with_marginal_text", (
            "A large raster image is present; only a small amount of top or bottom text was found.")
    elif coverage >= .32 and (len(body) < 8 or body_chars < 45):
        label, why = "uncertain", "A large image and limited body text coexist; try a phrase from the body."
    elif coverage >= .32:
        label, why = "mixed_with_embedded_text", (
            "Body text and a large image coexist; image text may still be missing.")
    elif len(body) >= 8 and body_chars >= 45:
        label, why = "embedded_text", "Extractable words are present in the main page area."
    else:
        label, why = "uncertain", "Sparse or unrecognized content; could be a figure, title page, or outlined text."
    return label, why, len(words), len(body), coverage


def report(pdf):
    if not pdf or len(pdf) > MAX_BYTES:
        raise ValueError("Select a PDF up to 25 MiB.")
    if not pdf.startswith(b"%PDF-"):
        raise ValueError("The file does not start with a PDF header.")
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        if doc.needs_pass:
            raise ValueError("Password-protected PDFs are not supported.")
        if not 1 <= len(doc) <= MAX_PAGES:
            raise ValueError(f"Select a PDF with 1–{MAX_PAGES} pages.")
        rows = []
        for i, page in enumerate(doc, 1):
            category, reason, words, body_words, coverage = inspect_page(page)
            rows.append(dict(page=i, category=category, reason=reason, words=words,
                             body_words=body_words, raster_coverage=round(coverage, 2)))
    return {"pages": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    try:
        with args.file.open("rb") as stream:
            result = report(stream.read(MAX_BYTES+1))
        print(json.dumps(result, indent=2))
    except (ValueError, RuntimeError, OSError) as exc:
        print(f"Could not inspect PDF: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
