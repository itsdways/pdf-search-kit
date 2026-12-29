# Nepali OCR and PDF search smoke benchmark

This extension is not an OCR engine. It tests whether an existing reader or engine preserves enough Nepali text to find a heading, a phrase, or a specific identification number. The original typed source is our ground truth; OCR output is never promoted to ground truth.

## Run locally

Use Python 3.10+, Chrome or Chromium, a Nepali-capable TTF with PDF embedding permission, and Tesseract with the official **nep** model for the baseline. The original English kit does not require Chrome or Tesseract.

1. Install `python -m pip install -r requirements-nepali.txt`. A separate environment is fine.
2. Obtain an embeddable [Noto Sans Devanagari TTF](https://github.com/notofonts/noto-fonts/tree/main/hinted/ttf/NotoSansDevanagari) and review its [SIL OFL license](https://github.com/notofonts/noto-fonts/blob/main/LICENSE). The tested file was the hinted regular TTF. The kit does not ship fonts or models.
3. Run the generator with absolute executable and font paths:

   ```sh
   python nepali.py generate --chrome /path/to/chromium --font /path/to/NotoSansDevanagari-Regular.ttf
   ```

4. With `nep` listed by `tesseract --list-langs`, run `python nepali.py baseline`. If it is absent, get the official [tessdata_fast Nepali file](https://github.com/tesseract-ocr/tessdata_fast/blob/main/nep.traineddata), put it in a dedicated folder, and use `python nepali.py baseline --tessdata /path/to/model-folder`.

The generator uses a temporary Chrome profile. It writes native text, raster-only clean and softened scans, and an answer key under `fixtures/nepali`. Import the three PDFs into your app to test visible search results. For a custom OCR engine, export one UTF-8 text file per PDF (matching the PDF stem), then use `python nepali.py score /path/to/text-files`. This grades exported text; it does **not** test an app's indexing UI for you.

## What is measured

- **Native extraction:** Can the extractor recover the typed Nepali without OCR?
- **Scan recognition:** Can an OCR engine recover text without a pre-existing text layer?
- **Search:** For each literal substring after NFC and whitespace normalization, does the exact set of fixture pages match the answer key? An absent number tests false positives; neighboring Devanagari digits must stay distinct. The accented Latin query deliberately uses a decomposed form.
- **CER:** Levenshtein edits divided by reference Unicode code points after normalization. This is not grapheme-cluster accuracy; punctuation and code point differences count. Aggregate CER pools edits and reference lengths.

### One reference run

Noto Sans Devanagari Regular, Chrome `159.0.8154.113` (see generated manifest in your run for exact Chromium version), PyMuPDF `1.26.3`, Tesseract `5.5.1` with the fast Nepali model (SHA-256 `280ba9450b4f21afbf5985e0de87857b75a972577c50ef0603c141ddde4f1cb8`): native **0/100** edits, clean **2/118**, softened **2/118**; **4/336 (1.19%)** pooled; **8/8** queries passed. This is three one-page synthetic fixtures, two based on the same text. It is not evidence of real-world OCR accuracy, handwriting coverage, or end-user search quality.

## Existing tools and the gap

- [Tesseract](https://github.com/tesseract-ocr/tesseract) and its [language files](https://github.com/tesseract-ocr/tessdoc/blob/main/Data-Files.md) handle OCR and already support Nepali. This kit does not replace them.
- [OCRmyPDF](https://github.com/ocrmypdf/OCRmyPDF) adds searchable text layers to scanned PDFs. A search regression can also happen on a born-digital PDF, with no OCR involved.
- [PaddleOCR's multilingual PP-OCRv5 documentation](https://github.com/PaddlePaddle/PaddleOCR/blob/main/docs/version3.x/algorithm/PP-OCRv5/PP-OCRv5_multi_languages.en.md) lists Nepali under its Devanagari model. It was not run here; its accuracy cannot be inferred from this baseline.
- [A prior Devanagari OCR comparison](https://github.com/proustpunk/test_ocr_nepali_learn) already evaluates synthetic recognition. The added focus here is page-level query expectations on matched native and scan fixtures, including an absent-query check.

Good next contributions are small, synthetic reproductions of actual search failures: font substitutions, more numeral neighbors, ligatures and vowel signs, PDF generations that scramble reading order, or exam-style two-column layouts with fabricated text. Do not submit private notes or scans.

## Same-page hybrid regression

A PDF page can have *some* selectable text even when its main content is an image. This extra case places the synthetic Nepali body in an image and puts the selectable English marker `Archive page A-017` in the footer. It checks literal search hits in two distinct page regions:

- **Before OCR:** the English footer appears exactly once; the three Nepali body queries cannot be found in the text layer.
- **After successful mixed-page OCR:** all three Nepali body queries appear once in the body, the English footer still appears exactly once in the footer, and the wrong serial number `१२९` remains absent.

Generate the Nepali fixtures first, then run:

```sh
python hybrid.py generate
python hybrid.py inspect fixtures/nepali/hybrid.pdf --stage before
ocrmypdf -l nep+eng --redo-ocr --output-type pdf --optimize 0 fixtures/nepali/hybrid.pdf fixtures/nepali/hybrid-redo.pdf
python hybrid.py inspect fixtures/nepali/hybrid-redo.pdf --stage after
```

Install OCRmyPDF and ensure both Tesseract languages are available in your normal tessdata folder. If you set a custom `TESSDATA_PREFIX`, it must also include Tesseract configuration files for tools that use hOCR. OCRmyPDF already [supports mixed-content re-OCR](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/advanced.md); `--redo-ocr` is the spelling supported by the tested version (16.11.1), while recent versions document `--mode redo`. This kit verifies the resulting search behavior rather than replacing OCRmyPDF. Its [mixed-content discussion](https://github.com/ocrmypdf/OCRmyPDF/issues/258) explains why even a typed page number matters.

Reference run using OCRmyPDF 16.11.1 and Tesseract 5.5.1: **10/10 before and 10/10 after** with redo; **7/10** after skip mode, which preserved the digital marker but missed all three raster-body phrases. Results are specific to this synthetic fixture. The checker does not rewrite or repair existing PDFs; only run the example OCR command on the generated fixture.
