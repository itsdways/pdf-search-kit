"""Original synthetic PDFs that exercise each searchability signal."""
import http.client
import json
from pathlib import Path
import sys
import threading
import unittest

try:
    import pymupdf
except ModuleNotFoundError:
    pymupdf = None

if pymupdf is not None:
    from check_searchability import report
    from searchability_server import serve

LINE = "Lavender lanterns light a quiet bookshop beside the silver river."
EXPECTED = ["embedded_text", "likely_image_only", "likely_scan_with_marginal_text",
            "mixed_with_embedded_text", "uncertain", "uncertain"]


def sample_pdf():
    with pymupdf.open() as canvas:
        page = canvas.new_page(width=560, height=600)
        page.insert_text((50, 100), "Original scan fixture")
        page.insert_text((50, 130), LINE)
        image = page.get_pixmap().tobytes("png")
    with pymupdf.open() as pdf:
        typed = pdf.new_page(width=560, height=800)
        typed.insert_text((50, 250), LINE)
        for variant in ("image", "footer", "mixed", "sparse"):
            page = pdf.new_page(width=560, height=800)
            page.insert_image(pymupdf.Rect(0, 0, 560, 600), stream=image)
            if variant == "footer":
                page.insert_text((50, 760), "Archive page 17")
            if variant == "mixed":
                page.insert_text((50, 350), LINE)
            if variant == "sparse":
                page.insert_text((50, 350), "Bookshop")
        pdf.new_page(width=560, height=800).insert_text((50, 40), "Title")
        return pdf.tobytes()


@unittest.skipUnless(pymupdf is not None, "install requirements-nepali.txt for searchability tests")
class SearchabilityTests(unittest.TestCase):
    def test_categories(self):
        pdf = sample_pdf()
        rows = report(pdf)["pages"]
        self.assertEqual([p["category"] for p in rows], EXPECTED)
        self.assertEqual(rows[2]["words"], 3)
        self.assertEqual(rows[2]["body_words"], 0)
        self.assertGreater(rows[2]["raster_coverage"], .65)
        self.assertNotIn(LINE, json.dumps(rows))

    def test_invalid_file(self):
        with self.assertRaises(ValueError):
            report(b"this is not a PDF")

    def test_protected_pdf(self):
        with pymupdf.open() as page:
            page.new_page()
            encrypted = page.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256,
                                     user_pw="demo", owner_pw="demoadmin")
        with self.assertRaisesRegex(ValueError, "Password-protected"):
            report(encrypted)

    def test_local_server_and_ui_contract(self):
        with serve() as server:
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            try:
                conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                self.addCleanup(conn.close)
                conn.request("GET", "/")
                home = conn.getresponse()
                self.assertEqual(home.status, 200)
                self.assertIn(b"Choose a PDF", home.read())
                conn.request("POST", "/check", body=sample_pdf(),
                             headers={"Origin":server.url,"Content-Type":"application/pdf"})
                posted=conn.getresponse()
                self.assertEqual(posted.status, 200)
                self.assertEqual(posted.getheader("Cache-Control"),"no-store")
                self.assertEqual([p["category"] for p in json.loads(posted.read())["pages"]], EXPECTED)
            finally:
                server.shutdown()
                t.join()


if __name__=="__main__":
    if len(sys.argv)==3 and sys.argv[1]=="--write-demo":
        if pymupdf is None:
            raise SystemExit("Install requirements-nepali.txt to generate the demo.")
        data = sample_pdf()
        with Path(sys.argv[2]).open("xb") as demo:
            demo.write(data)
    else:
        unittest.main()
