"""Check every citation's verbatim anchors against the cached page text.

An anchor passes if it occurs, after whitespace normalisation, in either the raw or
the layout extraction of the cited page. Table cells wrap across columns, so a full
quote is often split; each fragment must still be verbatim on that page.
"""

from __future__ import annotations

from dataclasses import dataclass

from .evidence import Case
from .sources import Source, SourceError, normalise, page_text


@dataclass
class CitationCheck:
    owner_id: str
    source_id: str
    printed_page: int | None
    pdf_page: int
    anchor: str
    ok: bool
    error: str | None = None


def _citations(case: Case):
    for e in case.entities:
        yield e["id"], e["citation"]
    for f in case.facts:
        yield f["id"], f["citation"]


def check_citations(case: Case, sources: dict[str, Source]) -> list[CitationCheck]:
    results = []
    for owner, cit in _citations(case):
        src = sources.get(cit["source_id"])
        if src is None:
            results.append(CitationCheck(owner, cit["source_id"], cit.get("printed_page"), -1, "",
                                         False, "unknown source id"))
            continue
        pdf_page = src.cited_pdf_page(cit)
        if not cit.get("anchors"):
            results.append(CitationCheck(owner, src.id, cit.get("printed_page"), pdf_page, "",
                                         False, "citation has no anchors"))
            continue
        try:
            texts = [normalise(page_text(src, pdf_page, m)) for m in ("raw", "layout")]
        except SourceError as exc:
            for a in cit["anchors"]:
                results.append(CitationCheck(owner, src.id, cit.get("printed_page"), pdf_page, a, False, str(exc)))
            continue
        for a in cit["anchors"]:
            ok = any(normalise(a) in t for t in texts)
            results.append(CitationCheck(owner, src.id, cit.get("printed_page"), pdf_page, a, ok,
                                         None if ok else "anchor not found on cited page"))
    return results
