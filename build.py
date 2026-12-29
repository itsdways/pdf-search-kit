"""Build a deterministic, synthetic PDF-search corpus with page-level answers."""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfReader
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

HEADING = "Comet Index Protocol"
EXACT = "violet harbor lantern"
OCR = "silver orchard beacon"
CASES = [
    {"id": "heading", "query": HEADING, "expected": ["text.pdf:1"], "mode": "text"},
    {"id": "exact-phrase", "query": EXACT, "expected": ["text.pdf:1"], "mode": "text"},
    {"id": "scan-text-layer", "query": OCR, "expected": [], "mode": "text"},
    {"id": "scan-with-ocr", "query": OCR, "expected": ["scan.pdf:1"], "mode": "ocr"},
]

def build(out, filler_pages=0):
    out.mkdir(parents=True, exist_ok=True)
    text = Canvas(str(out / "text.pdf"), pagesize=(612, 792), invariant=1)
    text.setTitle("Synthetic search fixtures")
    for number, (heading, lines) in enumerate([
        (HEADING, ["Test signal: " + EXACT, "Do not confuse word matches with a phrase match."]),
        ("Reference Cross-check", ["The violet lantern stands near the harbor.", "This page contains the words in a different order."]),
        ("OCR Confusables", ["Test signal: silver 0rchard beacon", "The first character in 0rchard is a zero."]),
    ] + [(f"Synthetic filler {i+1:04}", ["Redwood assembly notes. No test signals on this page."])
         for i in range(filler_pages)], start=1):
        text.setFont("Helvetica-Bold", 25)
        text.drawString(52, 726, heading)
        text.setFont("Helvetica", 13)
        for row, line in enumerate(lines):
            text.drawString(52, 682-row*24, line)
        text.drawString(52, 48, f"Synthetic fixture  /  {number}")
        text.showPage()
    text.save()

    # Pillow's bundled default font avoids machine-specific font paths.
    bitmap = Image.new("RGB", (1275, 1650), "white")
    draw = ImageDraw.Draw(bitmap)
    draw.text((108, 138), "Scan-only reference", fill="black", font=ImageFont.load_default(size=64))
    draw.text((108, 260), OCR, fill="black", font=ImageFont.load_default(size=52))
    scan = Canvas(str(out / "scan.pdf"), pagesize=(612, 792), invariant=1)
    scan.setTitle("Synthetic raster-only fixture")
    scan.drawImage(ImageReader(bitmap), 0, 0, width=612, height=792)
    scan.showPage()
    scan.save()
    (out / "answers.json").write_text(json.dumps(CASES, indent=2)+"\n", encoding="utf-8")

def verify(out):
    pages = {}
    for pdf in sorted(out.glob("*.pdf")):
        for number, page in enumerate(PdfReader(pdf).pages, start=1):
            pages[f"{pdf.name}:{number}"] = " ".join((page.extract_text() or "").casefold().split())
    if not {"text.pdf:1", "text.pdf:2", "text.pdf:3", "scan.pdf:1"} <= set(pages):
        raise SystemExit("Missing fixture pages")
    if pages.get("scan.pdf:1"):
        raise SystemExit("Scan unexpectedly contains a searchable text layer")
    cases = json.loads((out / "answers.json").read_text(encoding="utf-8"))
    for case in cases:
        if case["mode"] == "ocr":
            continue
        hits = [name for name, content in pages.items() if case["query"].casefold() in content]
        if hits != case["expected"]:
            raise SystemExit(f"{case['id']}: got {hits}; expected {case['expected']}")
    print(f"Verified baseline text extraction across {len(pages)} pages (OCR checked separately).")

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, default=Path("fixtures"))
    p.add_argument("--filler-pages", type=int, default=0, choices=range(0, 1001), metavar="0–1000")
    p.add_argument("--verify", action="store_true", help="verify existing fixtures rather than generating them")
    args = p.parse_args()
    if args.verify:
        verify(args.output)
    else:
        build(args.output, args.filler_pages)
