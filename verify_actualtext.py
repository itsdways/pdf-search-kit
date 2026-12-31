"""Compare installed extractors on generated semantic PDF fixtures."""
from pathlib import Path
import argparse
import importlib.metadata
import json
import shutil
import subprocess
import tempfile

from actualtext_fixture import CASES, generate


def run() -> dict:
    readers, unavailable = {}, {}
    try:
        from pdfminer.high_level import extract_text
        readers["pdfminer.six"] = (importlib.metadata.version("pdfminer.six"),
                                   lambda p: extract_text(p).strip())
    except ImportError:
        unavailable["pdfminer.six"] = "not installed"
    try:
        from pypdf import PdfReader
        readers["pypdf"] = (importlib.metadata.version("pypdf"),
                            lambda p: PdfReader(p).pages[0].extract_text().strip())
    except ImportError:
        unavailable["pypdf"] = "not installed"
    try:
        import pymupdf
        def mupdf_read(p):
            with pymupdf.open(p) as doc:
                return doc[0].get_text().strip()
        readers["PyMuPDF"] = (importlib.metadata.version("PyMuPDF"), mupdf_read)
    except ImportError:
        unavailable["PyMuPDF"] = "not installed"
    if shutil.which("pdftotext"):
        version = subprocess.run(["pdftotext", "-v"], capture_output=True,
                                 text=True, check=False).stderr.splitlines()[0]
        readers["Poppler"] = (version, lambda p: subprocess.check_output(
            ["pdftotext", str(p), "-"], text=True, encoding="utf-8").strip())
    else:
        unavailable["Poppler"] = "pdftotext not installed"
    results = {}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        generate(root)
        for name, (version, read) in readers.items():
            cases = {}
            for key, (expected, _, _) in CASES.items():
                try:
                    result = read(root / f"{key}.pdf")
                    cases[key] = {"expected": expected, "actual": result, "pass": result == expected}
                except Exception as exc:
                    cases[key] = {"expected": expected, "error": type(exc).__name__, "pass": False}
            results[name] = {"installed_distribution": version, "cases": cases,
                             "passed": sum(row["pass"] for row in cases.values())}
    return {"scope": "Synthetic semantic replacement; not OCR or shaping accuracy",
            "results": results, "unavailable": unavailable}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-pass", help="Fail if named reader is unavailable or any case fails")
    args = parser.parse_args()
    report = run()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if args.require_pass:
        reader = report["results"].get(args.require_pass)
        raise SystemExit(0 if reader and reader["passed"] == len(CASES) else 1)
