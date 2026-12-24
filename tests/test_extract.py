"""Extraction plumbing without network: request building, response handling with a
fake client, and an end-to-end replay of a saved run (synthetic fixture)."""

import base64
import contextlib
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from tuce import __main__ as cli
from tuce.extract import ExtractionError, SCHEMA, build_request, call_model, run_record
from tuce.sources import DEFAULT_CACHE, raw_path
from tests.helpers import ROOT, sources

SRC = sources()["nghean-gpmt-luxshare-ict-nghean-2"]
FIXTURE = json.loads((ROOT / "tests" / "fixtures" / "luxshare-extraction-synthetic.json").read_text(encoding="utf-8"))
HAVE_PDF = raw_path(SRC).exists() and all(shutil.which(t) for t in ("pdftotext", "pdfseparate", "pdfunite", "pdfinfo"))


class FakeStream:
    def __init__(self, msg):
        self.msg = msg

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def get_final_message(self):
        return self.msg


def fake_client(content, stop_reason="end_turn"):
    msg = SimpleNamespace(model="claude-opus-5-5", stop_reason=stop_reason, content=content,
                          usage=SimpleNamespace(to_dict=lambda: {"input_tokens": 1, "output_tokens": 1}),
                          stop_details=SimpleNamespace(category="other"), _request_id="req_test")
    return SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(stream=lambda **kw: FakeStream(msg))))


def text(t):
    return SimpleNamespace(type="text", text=t)


class CallModel(unittest.TestCase):
    def test_parses_json(self):
        r = call_model(fake_client([text('{"facts": []}')]), {})
        self.assertEqual(r["output"], {"facts": []})
        self.assertEqual(r["request_id"], "req_test")

    def test_uses_text_after_last_fallback(self):
        blocks = [text('{"partial": '), SimpleNamespace(type="fallback"), text('{"ok": true}')]
        self.assertEqual(call_model(fake_client(blocks), {})["output"], {"ok": True})

    def test_refusal_and_truncation_raise(self):
        with self.assertRaises(ExtractionError):
            call_model(fake_client([], "refusal"), {})
        with self.assertRaises(ExtractionError):
            call_model(fake_client([text('{"a":')], "max_tokens"), {})


class Schema(unittest.TestCase):
    def test_every_object_is_closed(self):
        def walk(node):
            if isinstance(node, dict):
                if node.get("type") == "object":
                    self.assertIs(node.get("additionalProperties"), False)
                    self.assertEqual(sorted(node["required"]), sorted(node["properties"]))
                for v in node.values():
                    walk(v)
            elif isinstance(node, list):
                for v in node:
                    walk(v)
        walk(SCHEMA)


@unittest.skipIf(not HAVE_PDF, "permit PDF not cached or poppler tools missing")
class Request(unittest.TestCase):
    def test_request_has_pdf_slice_and_page_text(self):
        req = build_request(SRC, [1, 4, 5, 133, 134, 135], DEFAULT_CACHE)
        doc, pages, _ = req["messages"][0]["content"]
        pdf = base64.b64decode(doc["source"]["data"])
        self.assertTrue(pdf.startswith(b"%PDF"))
        with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
            f.write(pdf)
            f.flush()
            info = subprocess.run(["pdfinfo", f.name], capture_output=True, text=True, check=True).stdout
        self.assertIn("Pages:           6", info)
        self.assertIn('printed_page="134" pdf_page="144"', pages["text"])
        self.assertIn("chuyển 10 dây chuyền từ nhà xưởng D4 qua", pages["text"])
        self.assertEqual(req["model"], "claude-opus-5-5")
        self.assertEqual(req["fallbacks"], "default")

    def test_replay_end_to_end(self):
        req = build_request(SRC, [1, 4, 5, 133, 134, 135], DEFAULT_CACHE)
        run = run_record(SRC, [1, 4, 5, 133, 134, 135], req,
                         {"output": FIXTURE, "model": "synthetic", "stop_reason": "end_turn",
                          "request_id": None, "usage": None})
        with tempfile.TemporaryDirectory() as tmp:
            run_path = Path(tmp) / "run.json"
            run_path.write_text(json.dumps(run, ensure_ascii=False), encoding="utf-8")
            old = cli.EXTRACT_ROOT
            cli.EXTRACT_ROOT = Path(tmp) / "extracted"
            try:
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    self.assertEqual(cli.main(["extract", "--replay", str(run_path)]), 0)
                out = buf.getvalue()
                self.assertIn("accepted 9 facts, rejected 3", out)
                self.assertIn("ok   project.vn_investment_project_code", out)
                case_dir = cli.EXTRACT_ROOT / "luxshare-nghean-2" / "case"
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(cli.main(["report", "--case", str(case_dir), "--out", str(Path(tmp) / "r.md")]), 0)
                self.assertIn("keeps planned annual capacity", buf.getvalue())
            finally:
                cli.EXTRACT_ROOT = old


if __name__ == "__main__":
    unittest.main()
