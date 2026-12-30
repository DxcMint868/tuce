"""Match cited words to the original, digest-checked PDF page."""
import base64
import re
import subprocess
from functools import lru_cache
from xml.etree import ElementTree

from .sources import DEFAULT_CACHE, SourceError, normalise, sha256_of


@lru_cache(maxsize=8)
def _page(path, number, digest, mtime):
    if sha256_of(path) != digest:
        raise SourceError("The cached PDF version changed.")
    pages = ["-f", str(number), "-l", str(number)]
    xml = subprocess.run(["pdftotext", *pages, "-bbox-layout", str(path), "-"],
                         capture_output=True, check=True, timeout=20).stdout
    page = ElementTree.fromstring(xml).find(".//{*}page")
    if page is None:
        raise SourceError("Page unavailable.")
    image = subprocess.run(["pdftoppm", *pages, "-singlefile", "-scale-to", "1850",
                            "-png", str(path)], capture_output=True, check=True, timeout=25).stdout
    return page, base64.b64encode(image).decode("ascii")


def locate(page, record, related=()):
    """Read words in visual row order, not PDF stream or column order."""
    width, height = float(page.get("width")), float(page.get("height"))
    rows = []
    for word in sorted(page.findall(".//{*}word"), key=lambda w: float(w.get("yMax"))):
        x, y, right, bottom = (float(word.get(k)) for k in ("xMin", "yMin", "xMax", "yMax"))
        if not rows or abs(rows[-1][0] - bottom) > 2.5:
            rows.append((bottom, []))
        rows[-1][1].append((x, y, right, bottom, normalise(word.text or "")))
    tokens = [word for _, row in rows for word in sorted(row)]
    def clean(value):
        return value.strip(".,;:()")

    quote = list(map(clean, normalise(record["quote"]).split()))
    text = [clean(w[-1]) for w in tokens]
    starts = [i for i in range(len(text)) if text[i:i+len(quote)] == quote]
    # Repeated equal cells: another citation can establish the row, not which
    # column owns a given figure. Mark both cells rather than guessing.
    if len(starts) > 1 and len(quote) > 1 and len(set(quote)) == 1:
        anchors = set()
        for other in related:
            if other["page"] != record["page"] or other["value"] != record["value"]:
                continue
            context = list(map(clean, normalise(other["quote"]).split()))
            if len(set(context)) > 1:
                anchors.update(i for i in starts if text[max(0,i+1-len(context)):i+1] == context)
        starts = sorted(anchors)
    if not starts or not quote or len(starts) > 5:
        return []
    indexes = [i for i, word in enumerate(quote) if word.strip(".,;:()") == record["value"].strip()]
    # When the quote itself contains two equal amounts, show the whole cited span.
    targets = indexes if indexes else range(len(quote))
    return [[x/width, y/height, (r-x)/width, (b-y)/height]
            for start in starts for i in targets for x, y, r, b, _ in [tokens[start+i]]]


def page_image(document, number, cache=DEFAULT_CACHE):
    digest = document["digest"]
    if not re.fullmatch("[0-9a-f]{64}", digest) or type(number) is not int or number < 1:
        raise SourceError("Invalid filing identity.")
    path = cache / "raw" / f"{digest}.pdf"
    return _page(path, number, digest, path.stat().st_mtime_ns)


def preview(document, record, cache=DEFAULT_CACHE):
    page, image = page_image(document, record["page"], cache)
    return {"png": image, "boxes": locate(page, record, document["analysis"]["records"])}
