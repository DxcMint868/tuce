"""Local-only analyst workspace. Serve only explicit assets and public evidence."""
import argparse
import json
import re
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from uuid import uuid4

from . import chinese
from .research import investigate, report
from .findings import review
from .filing_figures import figures
from .pdf_evidence import page_image, preview
from .sources import DEFAULT_CACHE, SourceError

STATIC = Path(__file__).with_name("web")
HISTORY = DEFAULT_CACHE / "investigations"
ASSETS = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
          "/language.js": ("language.js", "text/javascript"),
          "/evidence.js": ("evidence.js", "text/javascript"),
          "/tuce.svg": ("tuce.svg", "image/svg+xml"),
          "/app.css": ("app.css", "text/css")}
for font in ("onest", "onest-vi", "jetbrains"):
    ASSETS[f"/{font}.woff2"] = (f"{font}.woff2", "font/woff2")


def save(result):
    HISTORY.mkdir(parents=True, exist_ok=True)
    path = HISTORY / (result["id"] + ".json")
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def saved():
    items = [json.loads(f.read_text(encoding="utf-8")) for f in HISTORY.glob("*.json")]
    return sorted(items, key=lambda x: x["retrieved"], reverse=True)


def import_run(path):
    """Import a saved [discovery, response] pair, re-checking its citations."""
    data, answer = json.loads(path.read_text(encoding="utf-8"))
    if len(data["documents"]) != 1:
        raise ValueError("A saved response must correspond to exactly one filing")
    doc = data["documents"][0]
    doc["analysis"] = report(doc, answer)
    data.update(id=uuid4().hex, state="done", events=["Replayed saved extraction", "Checked source quotations"])
    save(data)


class Workspace(ThreadingHTTPServer):
    def __init__(self, port):
        super().__init__(("127.0.0.1", port), Handler)
        self.lock = threading.Lock()
        self.jobs = {job["id"]: job for job in saved()}

    def run(self, job):
        def log(message):
            with self.lock:
                job["events"].append(message)
        try:
            result = investigate(job["company"], job["product"], log)
            complete = job.copy()
            complete.update(result, state="done")
            save(complete)
            with self.lock:
                self.jobs[job["id"]] = complete
        except Exception as exc:
            message = str(exc) if isinstance(exc, SourceError) else "Could not complete extraction. Check your model settings and retry."
            print("Investigation failed:", type(exc).__name__, flush=True)
            with self.lock:
                job.update(state="error", error=message)


class Handler(BaseHTTPRequestHandler):
    def send(self, data, status=200, mime="application/json"):
        if isinstance(data, dict) and "error" in data:
            data = dict(data, error_zh=chinese.message(data["error"]))
            data["error_hant"] = chinese.hant(data["error_zh"])
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; object-src 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)

    def local(self):
        hosts = [f"{host}:{self.server.server_port}" for host in ("localhost", "127.0.0.1")]
        host = self.headers.get("Host")
        return host in hosts and self.headers.get("Origin", f"http://{host}") == f"http://{host}"

    def do_GET(self):
        if not self.local():
            return self.send({}, 403)
        if self.path in ASSETS:
            name, mime = ASSETS[self.path]
            return self.send((STATIC / name).read_bytes(), mime=mime)
        match = re.fullmatch(r"/api/investigations/([a-f0-9]{32})/(evidence|figures)/(\d{1,3})/(\d{1,4})", self.path)
        if match:
            job_id, kind, filing, index = match.groups()
            try:
                with self.server.lock:
                    job = self.server.jobs[job_id]
                    doc = job["documents"][int(filing)]
                if kind == "figures":
                    figure = figures(doc, job["product"])[int(index)]
                    _, image = page_image(doc, figure["page"])
                    result = {"png": image, "boxes": []}
                else:
                    result = preview(doc, doc["analysis"]["records"][int(index)])
            except (KeyError, IndexError, OSError, SourceError, subprocess.SubprocessError, ValueError):
                return self.send({"error": "Page unavailable. Open the original filing."}, 404)
            return self.send(result)
        if self.path == "/api/investigations":
            with self.server.lock:
                items = []
                for job in self.server.jobs.values():
                    if job["state"] == "error":
                        continue
                    item = {k: job.get(k) for k in ("id", "company", "product", "state", "retrieved")}
                    item["zh"] = chinese.display_names(job)
                    docs = job.get("documents", [])
                    if len(docs) == 1:
                        item["verdict"] = docs[0]["analysis"]["verdict"]
                    elif docs:
                        item["verdict"] = f"{len(docs)} filings"
                    items.append(item)
            return self.send(sorted(items, key=lambda i: i["retrieved"] or "z", reverse=True))
        if re.fullmatch(r"/api/investigations/[a-f0-9]{32}", self.path):
            with self.server.lock:
                job = self.server.jobs.get(self.path.split("/")[-1])
                if job:
                    result = dict(job, events=job["events"].copy())
            if job:
                result["zh"] = chinese.display_names(result)
                result["events_zh"] = [chinese.message(event) for event in result["events"]]
                result["events_hant"] = [chinese.hant(event) for event in result["events_zh"]]
                if result["state"] == "done":
                    result = review(result)
                    for doc in result["documents"]:
                        doc["figures"] = figures(doc, result["product"])
                return self.send(result)
        self.send({}, 404)

    def do_POST(self):
        if not self.local() or self.headers.get_content_type() != "application/json":
            return self.send({}, 403)
        if self.path != "/api/investigations":
            return self.send({}, 404)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 2048:
                raise ValueError
            data = json.loads(self.rfile.read(size))
            fields = {}
            for key in ("company", "product"):
                value = data[key]
                if not isinstance(value, str) or not 1 <= len(value.strip()) <= 100:
                    raise ValueError
                fields[key] = value.strip()
            fields["company"], fields["product"] = chinese.search_terms(**fields)
            for key, value in fields.items():
                if len(value) < 2 or re.search(r"[\u3400-\u9fff]", value):
                    return self.send({"error": "Enter a company and product.", "field": key,
                                      "code": "unsupported_term"}, 400)
        except (ValueError, TypeError, KeyError):
            return self.send({"error": "Enter a company and product."}, 400)
        with self.server.lock:
            if any(j["state"] == "running" for j in self.server.jobs.values()):
                return self.send({"error": "An investigation is in progress. Open it in the sidebar."}, 409)
            job = dict(fields, id=uuid4().hex, state="running", events=["Searching the provincial permit archive"])
            self.server.jobs[job["id"]] = job
        threading.Thread(target=self.server.run, args=(job,), daemon=True).start()
        self.send({"id": job["id"], **fields, "zh": chinese.display_names(job)}, 202)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--import-run", type=Path, nargs="+")
    args = parser.parse_args()
    if args.import_run:
        for path in args.import_run:
            import_run(path)
    else:
        with Workspace(args.port) as server:
            print(f"Tuce: http://127.0.0.1:{server.server_port}", flush=True)
            server.serve_forever()
