"""Source retrieval: download, hash-check and extract page text from cached PDFs.

Fetched documents are untrusted data. Nothing here interprets their text; it only
stores bytes and the output of pdftotext.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import unicodedata
import urllib.request
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CACHE = REPO_ROOT / ".cache"
USER_AGENT = "Tuce-research-client/0.1"


class SourceError(Exception):
    pass


@dataclass(frozen=True)
class Source:
    id: str
    title: str
    url: str
    sha256: str
    cache_path: str
    pdf_page_offset: int
    retrieved: str
    language: str = ""
    publisher: str = ""

    def pdf_page(self, printed_page: int) -> int:
        return printed_page + self.pdf_page_offset

    def page_url(self, printed_page: int) -> str:
        return f"{self.url}#page={self.pdf_page(printed_page)}"

    def cited_pdf_page(self, citation: dict) -> int:
        """PDF page of a citation; an explicit pdf_page wins (e.g. an unnumbered cover)."""
        return citation.get("pdf_page") or self.pdf_page(citation["printed_page"])

    def cited_url(self, citation: dict) -> str:
        return f"{self.url}#page={self.cited_pdf_page(citation)}"

    @staticmethod
    def cited_label(citation: dict) -> str:
        if citation.get("printed_page") is not None:
            return f"p. {citation['printed_page']}"
        return f"PDF p. {citation['pdf_page']}"


def load_sources(case_dir: Path) -> dict[str, Source]:
    data = json.loads((case_dir / "sources.json").read_text(encoding="utf-8"))
    fields = Source.__dataclass_fields__
    return {
        s["id"]: Source(**{k: v for k, v in s.items() if k in fields})
        for s in data["sources"]
    }


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def raw_path(source: Source, cache: Path = DEFAULT_CACHE) -> Path:
    return cache / "raw" / source.cache_path


def fetch(source: Source, cache: Path = DEFAULT_CACHE, force: bool = False) -> Path:
    """Download a source into the cache and check it against the recorded hash."""
    dest = raw_path(source, cache)
    if dest.exists() and not force:
        status = "cached"
    else:
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(dest.suffix + ".part")
        req = urllib.request.Request(source.url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=120) as resp, tmp.open("wb") as out:
            shutil.copyfileobj(resp, out)
        tmp.replace(dest)
        status = "downloaded"
    digest = sha256_of(dest)
    if digest != source.sha256:
        raise SourceError(
            f"{source.id}: {status} file hash {digest} does not match recorded "
            f"{source.sha256}. The publisher may have replaced the document; "
            "review the new version before updating sources.json."
        )
    return dest


def normalise(text: str) -> str:
    """NFC-normalise and collapse whitespace so layout differences do not matter."""
    return " ".join(unicodedata.normalize("NFC", text).split())


def page_text(source: Source, pdf_page: int, mode: str, cache: Path = DEFAULT_CACHE) -> str:
    """Return extracted text of one PDF page. mode is 'raw' or 'layout'."""
    if mode not in ("raw", "layout"):
        raise ValueError(mode)
    out = cache / "text" / source.id / f"p{pdf_page:04d}.{mode}.txt"
    if out.exists():
        return out.read_text(encoding="utf-8")
    pdf = raw_path(source, cache)
    if not pdf.exists():
        raise SourceError(f"{source.id}: not cached at {pdf}; run `python3 -m tuce fetch`")
    if shutil.which("pdftotext") is None:
        raise SourceError("pdftotext not found; install poppler (brew install poppler)")
    args = ["pdftotext", "-f", str(pdf_page), "-l", str(pdf_page)]
    if mode == "layout":
        args.append("-layout")
    result = subprocess.run(args + [str(pdf), "-"], capture_output=True, text=True, check=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(result.stdout, encoding="utf-8")
    return result.stdout
