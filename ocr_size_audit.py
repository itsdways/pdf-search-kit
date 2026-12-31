"""Estimate OCR detector sampling from page geometry; no OCR inference."""
import argparse
import json
import math
from pathlib import Path


def audit(width_mm, height_mm, render_dpi, detector_max_side_px,
          text_mm=2.5, min_text_px=10, source_max_side_px=None):
    values = (width_mm, height_mm, render_dpi, detector_max_side_px,
              text_mm, min_text_px)
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or
           not math.isfinite(v) or v <= 0 for v in values):
        raise ValueError("Geometry, resolution, cap and text threshold must be positive finite numbers")
    if source_max_side_px is not None and (
            isinstance(source_max_side_px, bool) or
            not isinstance(source_max_side_px, (int, float)) or
            not math.isfinite(source_max_side_px) or source_max_side_px <= 0):
        raise ValueError("Source cap must be positive and finite")
    long_mm = max(width_mm, height_mm)
    limits = {"render": render_dpi / 25.4,
              "detector": detector_max_side_px / long_mm}
    if source_max_side_px is not None:
        limits["source"] = source_max_side_px / long_mm
    px_mm = min(limits.values())
    text_px = text_mm * px_mm
    return {
        "width_mm": width_mm, "height_mm": height_mm,
        "effective_dpi": px_mm * 25.4,
        "estimated_text_px": text_px,
        "limited_by": [name for name, value in limits.items()
                       if math.isclose(value, px_mm, rel_tol=1e-9, abs_tol=0)],
        "review": text_px < min_text_px,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--pdf", type=Path, help="Inspect displayed page geometry locally")
    group.add_argument("--sheet", type=float, nargs=2, metavar=("WIDTH_MM", "HEIGHT_MM"))
    parser.add_argument("--render-dpi", type=float, required=True)
    parser.add_argument("--detector-max-side-px", type=float, required=True)
    parser.add_argument("--source-max-side-px", type=float,
                        help="Optional known effective full-page image long side")
    parser.add_argument("--text-mm", type=float, default=2.5)
    parser.add_argument("--min-text-px", type=float, default=10)
    args = parser.parse_args()
    try:
        if args.sheet:
            sizes = [args.sheet]
        else:
            import fitz
            with fitz.open(args.pdf) as doc:
                if doc.needs_pass:
                    raise ValueError("Password-protected PDF is unsupported")
                sizes = [(p.rect.width * 25.4 / 72, p.rect.height * 25.4 / 72)
                         for p in doc]
        pages = [{"page": i, **audit(*size, args.render_dpi,
                                    args.detector_max_side_px, args.text_mm,
                                    args.min_text_px, args.source_max_side_px)}
                 for i, size in enumerate(sizes, 1)]
        print(json.dumps({"pages": pages}, indent=2, allow_nan=False))
        return 0  # informational warnings, not recognition results
    except (ValueError, OverflowError, RuntimeError, ImportError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())
