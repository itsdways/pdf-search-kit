"""Generate and grade a synthetic Nepali PDF OCR/search smoke benchmark."""
import argparse
from collections import Counter
import hashlib
from html import escape
from io import BytesIO
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unicodedata

DOCUMENTS = {
    "nepali-native": (
        "पोखराको बिहान",
        "शान्त तालको किनारमा बिहान हिँडौँ।",
        "परीक्षण क्रमाङ्क १२३ हो।",
        "नमुना क्याफेको कोड Café हो।",
    ),
    "nepali-scan": (
        "काठमाडौँको पुस्तकालय",
        "विद्यार्थीले नयाँ पुस्तक पढ्छन्।",
        "कृपया प्रश्नको उत्तर स्पष्ट लेख्नुहोस्।",
        "परीक्षण क्रमाङ्क १२८ हो।",
    ),
}
QUERIES = {
    "पोखराको बिहान": ["nepali-native"],
    "तालको किनारमा": ["nepali-native"],
    "परीक्षण क्रमाङ्क १२३": ["nepali-native"],
    "Cafe\u0301": ["nepali-native"],
    "काठमाडौँको पुस्तकालय": ["nepali-scan", "nepali-scan-soft"],
    "प्रश्नको उत्तर": ["nepali-scan", "nepali-scan-soft"],
    "परीक्षण क्रमाङ्क १२८": ["nepali-scan", "nepali-scan-soft"],
    "परीक्षण क्रमाङ्क १२९": [],
}


def normal(text):
    return " ".join(unicodedata.normalize("NFC", text).split())


def distance(a, b):
    """Levenshtein edit distance over Unicode code points."""
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, left in enumerate(a, 1):
        curr = [i]
        for j, right in enumerate(b, 1):
            curr.append(min(curr[-1] + 1, prev[j] + 1, prev[j-1] + (left != right)))
        prev = curr
    return prev[-1]


def score(manifest, transcripts):
    per_page, results = {}, {}
    totals = Counter()
    for name, entry in manifest["pages"].items():
        gold, received = normal(entry["text"]), normal(transcripts[name])
        edits = distance(gold, received)
        per_page[name] = {"edits": edits, "reference_codepoints": len(gold), "cer": edits / len(gold)}
        totals["edits"] += edits
        totals["reference_codepoints"] += len(gold)
    for query, expected in manifest["queries"].items():
        hits = sorted(name for name, value in transcripts.items() if normal(query) in normal(value))
        results[query] = {"expected": sorted(expected), "actual": hits, "pass": hits == sorted(expected)}
    return {
        "aggregate_cer": totals["edits"] / totals["reference_codepoints"],
        "passed_queries": sum(item["pass"] for item in results.values()),
        "total_queries": len(results), "pages": per_page, "queries": results,
    }


def render_html(chrome, font, lines, out, temp):
    # Use a fixed local URL and private temporary Chrome profile. No remote assets.
    shutil.copyfile(font, temp / "devanagari.ttf")
    html = temp / "layout.html"
    html.write_text(
        '<!doctype html><html lang="ne"><meta charset="utf-8"><style>'
        '@font-face{font-family:Nep;src:url(devanagari.ttf)}'
        '@page{size:A4;margin:24mm}body{color:#161616;font:20px Nep,sans-serif}'
        'h1{font-size:31px;font-weight:normal;margin:0 0 25px}p{margin:0 0 16px}'
        '</style>' + f"<h1>{escape(lines[0])}</h1>"
        + "".join(f"<p>{escape(line)}</p>" for line in lines[1:]), encoding="utf-8")
    subprocess.run([str(chrome), "--headless", f"--user-data-dir={temp / 'profile'}",
                    "--no-pdf-header-footer", f"--print-to-pdf={out}", html.as_uri()],
                   check=True, timeout=45, capture_output=True)
    if not out.is_file():
        raise ValueError("Chromium did not write a PDF.")


def generate(out, chrome, font):
    import fitz
    from PIL import Image, ImageFilter
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if not font.is_file():
        raise ValueError("Provide a Devanagari font file via --font.")
    with TemporaryDirectory() as work:
        temp = Path(work)
        native = out / "nepali-native.pdf"
        render_html(chrome, font, DOCUMENTS["nepali-native"], native, temp)
        scan_source = temp / "source.pdf"
        render_html(chrome, font, DOCUMENTS["nepali-scan"], scan_source, temp)
        with fitz.open(scan_source) as source:
            page = source[0]
            page_size = page.rect
            pix = page.get_pixmap(dpi=180, alpha=False)
            clean = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        scaled = clean.resize((clean.width * 2 // 3, clean.height * 2 // 3), Image.Resampling.LANCZOS)
        softened = scaled.filter(ImageFilter.GaussianBlur(.45)).convert("L")
        for name, bitmap, dpi in [("nepali-scan", clean, 180), ("nepali-scan-soft", softened, 120)]:
            buf = BytesIO()
            bitmap.save(buf, "PNG")
            data = buf.getvalue()
            (out / (name + ".png")).write_bytes(data)
            with fitz.open() as scan:
                p = scan.new_page(width=page_size.width, height=page_size.height)
                p.insert_image(p.rect, stream=data)
                scan.save(out / (name + ".pdf"))
    manifest = {
        "version": 1,
        "font_sha256": hashlib.sha256(font.read_bytes()).hexdigest(),
        "chromium_version": subprocess.check_output([str(chrome), "--version"], text=True, timeout=15).strip(),
        "pages": {
            name: {"page": 1, "kind": "native" if name.endswith("native") else "scan",
                   "text": "\n".join(DOCUMENTS["nepali-native" if name.endswith("native") else "nepali-scan"])}
            for name in ("nepali-native", "nepali-scan", "nepali-scan-soft")
        },
        "queries": QUERIES,
    }
    (out / "nepali-answers.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def baseline(folder, tessdata=None):
    import fitz
    manifest = json.loads((folder / "nepali-answers.json").read_text(encoding="utf-8"))
    transcripts = {}
    for name, record in manifest["pages"].items():
        with fitz.open(folder / (name + ".pdf")) as document:
            layer = document[0].get_text()
        if record["kind"] == "native":
            transcripts[name] = layer
            continue
        if layer.strip():
            raise ValueError(f"{name} unexpectedly has a PDF text layer")
        cmd = ["tesseract", "stdin", "stdout",
               "-l", "nep", "--psm", "6"]
        if tessdata is not None:
            cmd += ["--tessdata-dir", str(tessdata)]
        # Stdin handles platforms whose OCR runtime cannot open sandboxed file paths.
        result = subprocess.run(cmd, input=(folder / (name + ".png")).read_bytes(),
                                capture_output=True, check=True, timeout=45)
        transcripts[name] = result.stdout.decode("utf-8")
    result = score(manifest, transcripts)
    result["engine"] = {
        "native": f"PyMuPDF {fitz.VersionBind}",
        "scan": subprocess.check_output(["tesseract", "--version"], text=True, timeout=15).splitlines()[0],
        "language": "nep",
        "model_sha256": hashlib.sha256((tessdata / "nep.traineddata").read_bytes()).hexdigest() if tessdata else None,
    }
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, default=Path("fixtures") / "nepali")
    commands = p.add_subparsers(dest="command", required=True)
    build = commands.add_parser("generate")
    build.add_argument("--chrome", type=Path, required=True)
    build.add_argument("--font", type=Path, required=True)
    bench = commands.add_parser("baseline")
    bench.add_argument("--tessdata", type=Path, help="optional directory containing nep.traineddata")
    custom = commands.add_parser("score")
    custom.add_argument("transcripts", type=Path, help="directory of UTF-8 transcripts; one <fixture stem>.txt per PDF")
    args = p.parse_args()
    try:
        if args.command == "generate":
            generate(args.output, args.chrome, args.font)
            return
        if args.command == "baseline":
            result = baseline(args.output, args.tessdata)
        else:
            manifest = json.loads((args.output / "nepali-answers.json").read_text(encoding="utf-8"))
            result = score(manifest, {name: (args.transcripts / (name + ".txt")).read_text(encoding="utf-8")
                                      for name in manifest["pages"]})
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        details = getattr(exc, "stderr", b"") or b""
        if isinstance(details, bytes):
            details = details.decode("utf-8", errors="replace")
        p.exit(1, f"Nepali benchmark: {exc}\n{details}")


if __name__ == "__main__":
    main()
