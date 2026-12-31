"""Generate small, synthetic PDFs with explicit /ActualText replacements.

The visible placeholders are intentionally Latin; this is a semantic PDF
extraction regression, not a Devanagari font/shaping or OCR benchmark.
"""
from pathlib import Path
import json

CASES = {
    'nepali_replacement': ('नमस्ते', 'X', True),
    'nepali_conjunct': ('क्ष', 'YZ', True),
    'english_ligature': ('ffi', 'W', True),
    'no_actualtext_control': ('XY', 'XY', False),
}

def fixture(actual: str, shown: str, marked: bool) -> bytes:
    # Latin placeholders make the visual layer portable and deterministic.
    # A UTF-16BE BOM identifies a PDF Unicode text string.
    tag = b'/Span << /ActualText <' + (b'\xfe\xff' + actual.encode('utf-16-be')).hex().upper().encode('ascii') + b'> >> BDC\n'
    stream = b'BT /F1 18 Tf 40 100 Td\n' + (tag if marked else b'') + b'(' + shown.encode('ascii') + b') Tj\n' + (b'EMC\n' if marked else b'') + b'ET\n'
    objs = [b'<< /Type /Catalog /Pages 2 0 R >>', b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>', b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 150] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>', b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>', f'<< /Length {len(stream)} >>\nstream\n'.encode()+stream+b'endstream']
    out = bytearray(b'%PDF-1.7\n%\xe2\xe3\xcf\xd3\n')
    offsets = [0]
    for i,obj in enumerate(objs,1):
        offsets.append(len(out)); out += f'{i} 0 obj\n'.encode()+obj+b'\nendobj\n'
    xref = len(out); out += f'xref\n0 {len(offsets)}\n0000000000 65535 f \n'.encode()
    for offset in offsets[1:]: out += f'{offset:010d} 00000 n \n'.encode()
    out += f'trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode()
    return bytes(out)

def generate(output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    for name,(actual, shown, marked) in CASES.items():
        (output / f'{name}.pdf').write_bytes(fixture(actual, shown, marked))
    (output / 'expected.json').write_text(json.dumps({name: actual for name,(actual,_,_) in CASES.items()},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

if __name__ == '__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,default=Path('actualtext-fixtures'));generate(p.parse_args().output)
