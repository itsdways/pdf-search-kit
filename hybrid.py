"""Verify page-level search on a synthetic raster Nepali body with a digital footer."""
import argparse
import json
from pathlib import Path

from nepali import normal

FOOTER = "Archive page A-017"
BODY_QUERIES = (
    "काठमाडौँको पुस्तकालय",
    "प्रश्नको उत्तर",
    "परीक्षण क्रमाङ्क १२८",
)
DECOY = "परीक्षण क्रमाङ्क १२९"


def build(scan, out):
    import fitz
    from PIL import Image
    from io import BytesIO

    if out.resolve() == scan.resolve():
        raise ValueError("Refusing to overwrite the input image.")
    # Use the top half of the prepared synthetic Nepali scan. The lower band
    # is separately constructed digital text, never rasterized into the body.
    with Image.open(scan) as bitmap:
        crop = bitmap.crop((0, 0, bitmap.width, bitmap.height // 2)).convert("RGB")
        buffer = BytesIO()
        crop.save(buffer, format="PNG")
    out.parent.mkdir(parents=True, exist_ok=True)
    with fitz.open() as doc:
        page = doc.new_page(width=595, height=842)
        page.insert_image(fitz.Rect(0, 0, 595, 421), stream=buffer.getvalue())
        page.insert_text((48, 790), FOOTER, fontsize=14, fontname="helv")
        doc.save(out)


def inspect(pdf, after):
    import fitz

    with fitz.open(pdf) as doc:
        if len(doc) != 1:
            raise ValueError("Expected exactly one synthetic fixture page.")
        page = doc[0]
        regions = {"body": [], "footer": []}
        for x0, y0, x1, y1, token, *_ in page.get_text("words", sort=True):
            midpoint = (y0 + y1) / 2
            name = "body" if midpoint < page.rect.height * .60 else "footer"
            regions[name].append(token)
        texts = {name: normal(" ".join(tokens)) for name, tokens in regions.items()}

    checks = []
    def add(region, query, expected):
        count = texts[region].count(normal(query))
        checks.append(dict(region=region, query=query, expected_count=expected,
                           actual_count=count, passed=count == expected))

    add("footer", FOOTER, 1)
    add("body", FOOTER, 0)
    for query in BODY_QUERIES:
        add("body", query, int(after))
        add("footer", query, 0)
    add("body", DECOY, 0)
    add("footer", DECOY, 0)
    return {"stage": "after" if after else "before", "checks": checks,
            "passed": all(item["passed"] for item in checks)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    make = sub.add_parser("generate", help="combine the generated synthetic Nepali scan with a digital footer")
    make.add_argument("--scan", type=Path, default=Path("fixtures/nepali/nepali-scan.png"))
    make.add_argument("--output", type=Path, default=Path("fixtures/nepali/hybrid.pdf"))
    check = sub.add_parser("inspect", help="require the expected region hits; nonzero on mismatch")
    check.add_argument("pdf", type=Path)
    check.add_argument("--stage", choices=["before", "after"], required=True)
    args = p.parse_args()
    try:
        if args.command == "generate":
            build(args.scan, args.output)
            return
        result = inspect(args.pdf, args.stage == "after")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if not result["passed"]:
            p.exit(1)
    except (OSError, ValueError, RuntimeError) as exc:
        p.exit(1, f"Hybrid check: {exc}\n")


if __name__ == "__main__":
    main()
