"""End-to-end tests: real HTTP requests against the real macOS PDF engine."""
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import server  # noqa: E402
from pdf_fixtures import blank_page, image_page, scanned_page  # noqa: E402

PAGE_WIDTHS = """ObjC.import('Quartz');
function run(argv) {
  const doc = $.PDFDocument.alloc.initWithURL($.NSURL.fileURLWithPath(argv[0]));
  return Array.from({length: Number(doc.pageCount)},
    (_, i) => doc.pageAtIndex(i).boundsForBox($.kPDFDisplayBoxMediaBox).size.width).join(',');
}"""


def page_widths(data):
    """Read pages back through PDFKit; searching raw bytes also matches non-page boxes."""
    with tempfile.NamedTemporaryFile(suffix=".pdf") as handle:
        handle.write(data)
        handle.flush()
        output = subprocess.check_output(
            ["osascript", "-l", "JavaScript", "-e", PAGE_WIDTHS, handle.name])
    return [int(width) for width in output.split(b",")]


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        server.Handler.log_message = lambda *args: None
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:%d" % cls.httpd.server_address[1]
        cls.scan = scanned_page()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def request(self, path, body=None, headers=None):
        try:
            with urlopen(Request(self.base + path, body, headers or {})) as response:
                return response.status, response.read()
        except HTTPError as error:
            with error:
                return error.code, error.read()

    def merge(self, documents, level=None, content_type="application/pdf"):
        path = "/merge?sizes=" + ",".join(str(len(document)) for document in documents)
        if level:
            path += "&compress=%d" % level
        return self.request(path, b"".join(documents), {"Content-Type": content_type})

    def test_merge_keeps_the_requested_order(self):
        status, merged = self.merge([blank_page(300), blank_page(100), blank_page(200)])
        self.assertEqual(status, 200)
        self.assertEqual(page_widths(merged), [300, 100, 200])

    def test_unreadable_input_is_reported_by_position(self):
        self.assertEqual(self.merge([blank_page(100), b"not a pdf"]), (422, b"bad 1"))

    def test_raw_image_is_compressed(self):
        pixels = bytes((x // 8 + y // 8) % 256
                       for y in range(1000) for x in range(1000) for _ in range(3))
        original = image_page(1000, 1000, pixels)
        status, compressed = self.merge([original], level=1)
        self.assertEqual(status, 200)
        self.assertLess(len(compressed), len(original) / 2)

    def test_jpeg_scans_are_compressed_alone_and_merged(self):
        for documents in ([self.scan], [self.scan, self.scan]):
            with self.subTest(files=len(documents)):
                status, compressed = self.merge(documents, level=1)
                self.assertEqual(status, 200)
                self.assertLess(len(compressed), sum(map(len, documents)) / 2)
                self.assertEqual(page_widths(compressed), [200] * len(documents))

    def test_strong_level_is_smaller_than_standard(self):
        _, standard = self.merge([self.scan], level=1)
        _, strong = self.merge([self.scan], level=2)
        self.assertLess(len(strong), len(standard))

    def test_compression_never_grows_a_single_file(self):
        original = blank_page(100)
        _, result = self.merge([original], level=1)
        self.assertLessEqual(len(result), len(original))

    def test_other_content_types_are_rejected(self):
        self.assertEqual(self.merge([blank_page(100)], content_type="text/plain")[0], 403)

    def test_foreign_host_header_is_rejected(self):
        self.assertEqual(self.request("/", headers={"Host": "attacker.example"})[0], 404)

    def test_mismatched_sizes_are_rejected(self):
        status, _ = self.request("/merge?sizes=5", b"abc", {"Content-Type": "application/pdf"})
        self.assertEqual(status, 400)

    def test_only_listed_files_are_served(self):
        for path in server.STATIC:
            self.assertEqual(self.request(path)[0], 200)
        self.assertEqual(self.request("/engine.py")[0], 404)


if __name__ == "__main__":
    unittest.main()
