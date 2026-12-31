---
license: cc0-1.0
task_categories:
- other
tags:
- ocr
- document-processing
- synthetic
---
# OCR detector geometry checks
Five entirely synthetic geometric test cases; no documents or personal data. Each row describes a full-page, aspect-preserving OCR raster process, its rendering DPI, assumed detector longest-side limit, optional known full-page source raster limit, estimated physical text height and a configurable review threshold. Expected outputs are hand-checkable from min(render_dpi/25.4, detector_cap/long_side_mm, optional_source_cap/long_side_mm), multiplied by 25.4 for DPI and text_mm for pixel height. Review means estimated text pixels are below the threshold, not that recognition would fail. Values are rounded and should be checked within 1e-5 tolerance.
