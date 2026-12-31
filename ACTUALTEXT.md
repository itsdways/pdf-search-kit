# Nepali PDF semantic extraction fixtures

Some PDFs carry the intended reading text in marked content named `/ActualText` rather than in the glyph mapping. This small, independently generated fixture set tests whether search/extraction honors that text. It does **not** benchmark Devanagari shaping, native fonts, rendering fidelity or OCR. The visible content is deliberately a Latin placeholder, so no proprietary font or private PDF is required. The semantic text is UTF-16BE with BOM.

## Reproduce

```sh
python actualtext_fixture.py --output actualtext-fixtures
python -m unittest -v test_actualtext_fixture
# Optional extractors: install individually as needed (no paid service).
python -m pip install pdfminer.six pypdf PyMuPDF
# Poppler's pdftotext is optional (install via system package manager).
python verify_actualtext.py
python verify_actualtext.py --require-pass Poppler
```

The generator writes four tiny PDFs and an expected JSON file. No third-party PDFs, network requests, OCR or assets are required at runtime. Do not assume that byte-correct search text describes visible glyphs precisely; these are intentionally divergent synthetic cases.

## Verified result

December 31, 2026 (UTC): extracted output after trimming outer whitespace; exact Unicode comparison, no normalization or substitution.

| Case | Expected | pdfminer.six master | pypdf main | PyMuPDF 1.26.6 | Poppler 25.03.0 |
|---|---|---|---|---|---|
| Nepali word | नमस्ते | X | X | नमस्ते | नमस्ते |
| Conjunct | क्ष | YZ | YZ | क्ष | क्ष |
| English ligature | ffi | W | W | ffi | ffi |
| Unmarked control | XY | XY | XY | XY | XY |

Source checkouts tested: [pdfminer.six 0bd9253](https://github.com/pdfminer/pdfminer.six/commit/0bd92531dde2a51931503ddfacf26d8c529c0b63) and [pypdf 9d1700f](https://github.com/py-pdf/pypdf/commit/9d1700fddeea4884328407d6e52bf996d33bc733), using their source on PYTHONPATH and the existing Python dependencies. Also observed identical outcomes with installed pdfminer.six 20251230 and pypdf 6.21.4. No claim about all readers/versions, nested spans, geometry or production documents.

The known glyph-name overflow reported in [pypdf #4700](https://github.com/py-pdf/pypdf/issues/4700) is already addressed by another contributor's pending [PR #4310](https://github.com/py-pdf/pypdf/pull/4310). That is a separate problem. This synthetic test independently extends the semantic-text issue reported in [pdfminer.six #1288](https://github.com/pdfminer/pdfminer.six/issues/1288) with Nepali Unicode cases. It diagnoses the gap; it is not an upstream fix or a claim that any maintainer has accepted it.

## Upstream candidate check

The existing [pdfminer.six PR #1375](https://github.com/pdfminer/pdfminer.six/pull/1375) was also tested at [5516cc9](https://github.com/pdfminer/pdfminer.six/commit/5516cc9ed3b67bb65a272d2a7802c431aedfc339). Running the checkout with `PYTHONPATH` reproduced all four expected strings (4/4), including both Nepali cases; master passed only the unmarked control (1/4). This is independent test evidence for the contributor's patch, not a new patch or a full upstream test-suite review.
