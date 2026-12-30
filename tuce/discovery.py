"""Find public permit notices and keep downloaded evidence pinned by content."""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from html.parser import HTMLParser
from urllib.parse import quote, urlencode, urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .sources import DEFAULT_CACHE, REPO_ROOT, SourceError, sha256_of

PORTAL = "https://nghean.gov.vn"
LIST = PORTAL + "/DesktopModule/UIArticleInMenu/ArticleInMenuPagination.aspx/LoadArticle"
HOSTS = {"nghean.gov.vn", "www.nghean.gov.vn", "datafiles.nghean.gov.vn"}


class NoMatchingPermit(SourceError):
    """The index was reachable but no candidate documents matched."""


def words(text):
    text = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return re.findall("[a-z0-9]+", "".join(c for c in text if not unicodedata.combining(c)))


def allowed(url):
    parts = urlsplit(url)
    return parts.scheme == "https" and parts.netloc in HOSTS


class Redirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed(newurl):
            raise SourceError("Redirect left the official filing archive.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(url, data=None, limit=3_000_000):
    if not allowed(url):
        raise SourceError("Unsupported filing host.")
    request = Request(url, data=data, headers={"User-Agent": "Tuce-research-client/0.2"})
    with build_opener(Redirects()).open(request, timeout=25) as response:
        payload = response.read(limit + 1)
    if len(payload) > limit:
        raise SourceError("Document exceeds download limit.")
    return payload


class Links(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.urls = []
        self.feed(html.decode("utf-8", "replace"))

    def handle_starttag(self, tag, attrs):
        attr = {"a": "href", "iframe": "src", "embed": "src"}.get(tag)
        value = dict(attrs).get(attr)
        if value:
            url = urljoin(PORTAL, value.strip())
            if allowed(url) and url not in self.urls:
                self.urls.append(url)


def listings():
    body = urlencode(dict(article_category_id=76121, site_id=4, page=1, page_size=300,
                          keyword="", date_begin="", date_end="", show_no="False",
                          show_post_date="False", num_of_text=0, show_view_count="False",
                          filter_order_in_list="False", is_default="False", new="False",
                          number_of_day=3, no=-10, articlelang="vi-VN")).encode()
    links = Links(download(LIST, body)).urls
    notices = [u for u in links if "/cong-khai-bao-cao-de-xuat-cap-giay-phep-moi-truong/" in u]
    if not notices:
        raise SourceError("No permit notices returned by the provincial archive.")
    return notices


def search(company, log, catalog=None, *, related=None, exclude=()):
    """Combine public index results with previously identified filings, never answers."""
    terms = set(words(company))
    if not terms:
        raise SourceError("Enter an operator or factory name.")
    candidates = {}
    if catalog is None:
        catalog = json.loads((REPO_ROOT / "tuce" / "filings.json").read_text())
    for record in catalog:
        if record["url"] not in exclude and terms <= set(words(record["title"])):
            candidates[record["url"]] = dict(record, origin="Indexed filing")
    try:
        notices = listings()
        log(f"Searched {len(notices)} Nghệ An permit notices")
        matches = [u for u in notices if u not in exclude and terms <= set(words(u.split("/")[-1]))]
        if related:
            product = set(words(related))
            # Broaden only candidate discovery. The document still has to
            # contain both the original company and product on a relevant page.
            other = [u for u in notices if u not in exclude and u not in matches
                     and product and product <= set(words(u.split("/")[-1]))]
            matches.extend(other)
            log(f"Found {len(matches)} additional notices by operator or product")
        for notice in matches[:4]:
            try:
                links = Links(download(notice)).urls
            except (OSError, SourceError):
                log("A permit notice was unavailable; continuing with the next candidate")
                continue
            for link in links:
                if urlsplit(link).path.lower().endswith(".pdf"):
                    url = quote(link, safe=":/%?=&-._~")
                    if url not in exclude:
                        candidates.setdefault(url, dict(url=url, notice=notice, origin="Live archive",
                                                       title=notice.split("/")[-1].replace("-", " ")))
    except (OSError, SourceError) as exc:
        log(f"Provincial search incomplete ({type(exc).__name__})")
        if not candidates:
            raise SourceError("Provincial search unavailable. Try again later.") from exc
    if not candidates and not related:
        raise NoMatchingPermit("No matching permit found. Try a shorter operator name in Nghệ An.")
    log(f"Found {len(candidates)} candidate PDF(s)")
    return list(candidates.values())


def acquire(record, cache=DEFAULT_CACHE):
    """New downloads receive an immutable identity. Never update a pin silently."""
    expected = record.get("sha256")
    raw = cache / "raw"
    if expected and (raw / f"{expected}.pdf").is_file():
        path = raw / f"{expected}.pdf"
        if sha256_of(path) != expected:
            raise SourceError("The cached permit differs from its archived version.")
        return path, expected, "cached"
    payload = download(record["url"], limit=45_000_000)
    if not payload.startswith(b"%PDF-"):
        raise SourceError("The archive did not return a readable PDF.")
    digest = hashlib.sha256(payload).hexdigest()
    if expected and digest != expected:
        raise SourceError("The publisher changed this filing. Review the new version first.")
    path = raw / f"{digest}.pdf"
    raw.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    return path, digest, "downloaded"
