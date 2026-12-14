"""Tiny PDF generators, so the tests need no binary fixtures in the repository."""
import struct
import subprocess
import tempfile
import zlib


def _document(objects):
    """Assemble numbered objects and a valid cross-reference table into a PDF."""
    out, offsets = b"%PDF-1.4\n", []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    size, xref = len(objects) + 1, len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % size
    out += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    return out + b"trailer<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % (size, xref)


def blank_page(width):
    """One blank page. Its width identifies it after a merge."""
    return _document([
        b"<</Type/Catalog/Pages 2 0 R>>",
        b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 %d 200]>>" % width,
    ])


def image_page(width, height, pixels, image_filter=b""):
    """One 200x200 page filled with an RGB image."""
    draw = b"q 200 0 0 200 0 0 cm /I Do Q"
    return _document([
        b"<</Type/Catalog/Pages 2 0 R>>",
        b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]/Contents 4 0 R"
        b"/Resources<</XObject<</I 5 0 R>>>>>>",
        b"<</Length %d>>stream\n%s\nendstream" % (len(draw), draw),
        b"<</Type/XObject/Subtype/Image/Width %d/Height %d/ColorSpace/DeviceRGB"
        b"/BitsPerComponent 8%s/Length %d>>stream\n%s\nendstream"
        % (width, height, image_filter, len(pixels), pixels),
    ])


def _png(width, height):
    rows = b"".join(b"\0" + bytes((x * 7 + y * 3 + (x * y) % 31) % 256 for x in range(width * 3))
                    for y in range(height))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows, 1)) + chunk(b"IEND", b""))


def scanned_page(width=1800, height=3000):
    """One page holding a high-resolution JPEG, shaped like a phone scan."""
    with tempfile.TemporaryDirectory() as workdir:
        png, jpg = workdir + "/scan.png", workdir + "/scan.jpg"
        with open(png, "wb") as handle:
            handle.write(_png(width, height))
        subprocess.check_output(
            ["sips", "-s", "format", "jpeg", "-s", "formatOptions", "95", png, "--out", jpg])
        with open(jpg, "rb") as handle:
            return image_page(width, height, handle.read(), b"/Filter/DCTDecode")
