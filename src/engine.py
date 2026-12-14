"""PDF merge and compression engine, built on the PDF frameworks that ship with macOS."""
import os
import subprocess
import tempfile
from typing import List, Optional

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "merge.js")

#: Compression level name to Quartz filter file.
FILTERS = {"1": "compress.qfilter", "2": "compress-strong.qfilter"}


class UnreadablePDF(Exception):
    """An input is damaged or password-protected."""

    def __init__(self, index: int):
        super().__init__("bad %d" % index)
        self.index = index


def merge(documents: List[bytes], level: Optional[str] = None) -> bytes:
    """Merge PDFs in order, optionally compressing the result.

    Args:
        documents: raw PDF files, first page first.
        level: a key of ``FILTERS``, or None to keep images untouched.

    Raises:
        UnreadablePDF: with the position of the first input that cannot be opened.
        RuntimeError: if macOS fails to write the output.
    """
    with tempfile.TemporaryDirectory() as workdir:
        inputs = []
        for index, document in enumerate(documents):
            inputs.append(os.path.join(workdir, "%d.pdf" % index))
            with open(inputs[-1], "wb") as handle:
                handle.write(document)

        output = os.path.join(workdir, "merged.pdf")
        _run_pdfkit(output, os.path.join(HERE, FILTERS[level]) if level else "", inputs)

        if level and os.path.getsize(output + ".small") < os.path.getsize(output):
            output += ".small"
        with open(output, "rb") as handle:
            result = handle.read()

    # Compressing one file must never hand back something bigger than the original.
    if level and len(documents) == 1 and len(result) >= len(documents[0]):
        return documents[0]
    return result


def _run_pdfkit(output: str, filter_path: str, inputs: List[str]) -> None:
    process = subprocess.run(
        ["osascript", "-l", "JavaScript", SCRIPT, output, filter_path] + inputs,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
    status = process.stdout.strip()
    if status.startswith("bad "):
        raise UnreadablePDF(int(status.split()[1]))
    if process.returncode or status != "ok":
        raise RuntimeError(process.stderr or status)
