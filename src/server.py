#!/usr/bin/env python3
"""Loopback-only HTTP front end for the engine. Run: python3 src/server.py [--no-open]"""
import logging
import os
import sys
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import engine

PORT = 8790
# shortcut: uploads are held in memory; stream to disk if this limit ever needs raising.
MAX_BYTES = 500 * 1024 * 1024
UPLOAD_TYPE = "application/pdf"

#: The only files this server will ever read from disk, keyed by request path.
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}

log = logging.getLogger("pdftools")


class Handler(BaseHTTPRequestHandler):
    """GET serves the UI; POST /merge and POST /quit drive it."""

    def do_GET(self):
        if not self._is_local() or self.path not in STATIC:
            return self._reply(HTTPStatus.NOT_FOUND, b"Not found")
        name, content_type = STATIC[self.path]
        with open(os.path.join(engine.HERE, name), "rb") as handle:
            self._reply(HTTPStatus.OK, handle.read(), content_type)

    def do_POST(self):
        url = urlparse(self.path)
        # A non-simple Content-Type forces a CORS preflight, so other websites cannot post here.
        if not self._is_local() or self.headers.get("Content-Type") != UPLOAD_TYPE:
            return self._reply(HTTPStatus.FORBIDDEN, b"Forbidden")
        if url.path == "/merge":
            return self._merge(parse_qs(url.query))
        if url.path == "/quit":
            return self._quit()
        self._reply(HTTPStatus.NOT_FOUND, b"Not found")

    def _merge(self, query):
        """The body is every file back to back; ``sizes`` says where each one ends."""
        try:
            sizes = [int(size) for size in query["sizes"][0].split(",")]
            length = int(self.headers["Content-Length"])
        except (KeyError, TypeError, ValueError):
            return self._reply(HTTPStatus.BAD_REQUEST, b"Bad request")
        if length > MAX_BYTES:
            return self._reply(HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                               b"Files are larger than 500 MB in total")
        if min(sizes) < 0 or sum(sizes) != length:
            return self._reply(HTTPStatus.BAD_REQUEST, b"Bad request")

        documents = [self.rfile.read(size) for size in sizes]
        level = query.get("compress", [""])[0]
        try:
            merged = engine.merge(documents, level if level in engine.FILTERS else None)
        except engine.UnreadablePDF as error:
            return self._reply(HTTPStatus.UNPROCESSABLE_ENTITY, str(error).encode())
        except Exception:
            log.exception("merge failed")
            return self._reply(HTTPStatus.INTERNAL_SERVER_ERROR,
                               b"Merge failed. See the log for details.")
        self._reply(HTTPStatus.OK, merged, UPLOAD_TYPE)

    def _quit(self):
        self._reply(HTTPStatus.OK, b"bye")
        # shutdown() blocks until serve_forever returns, so it needs its own thread.
        threading.Thread(target=self.server.shutdown).start()

    def _is_local(self):
        """Reject DNS-rebinding: the Host header must name the loopback address."""
        port = self.server.server_address[1]
        return self.headers.get("Host") in ("127.0.0.1:%d" % port, "localhost:%d" % port)

    def _reply(self, status, body, content_type="text/plain; charset=utf-8"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s")
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    url = "http://127.0.0.1:%d" % PORT
    print("PDF Tools running at %s (Ctrl+C to stop)" % url, flush=True)
    if "--no-open" not in sys.argv:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
