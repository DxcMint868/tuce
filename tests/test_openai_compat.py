"""Exercise the compatible endpoint locally, without credentials or a live model."""

import contextlib
import importlib.util
import io
import json
import os
import tempfile
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread
from unittest.mock import patch

from tests.test_extract import FIXTURE, HAVE_PDF, SRC
from tuce import __main__ as cli
from tuce import openai_compat as compat
from tuce.extract import ExtractionError


@unittest.skipUnless(importlib.util.find_spec("jsonschema"), "install requirements-openai.txt")
class CompatibleEndpoint(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"OPENAI_API_KEY": "", "TUCE_PROVIDER": "openai"}))
        self.calls = []
        self.choice = {"finish_reason": "stop", "message": {"content": ""}}
        test = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                test.calls.append((self.path, self.headers.get("Authorization"), payload))
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"model": "served", "choices": [test.choice],
                                             "usage": {"total_tokens": 123}}).encode())

            def log_message(self, *args):
                pass

        server = self.enterContext(HTTPServer(("127.0.0.1", 0), Handler))
        thread = Thread(target=server.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        self.base = f"http://127.0.0.1:{server.server_port}/v1/"

    @unittest.skipUnless(HAVE_PDF, "fetch the permit and install Poppler")
    def test_cli_to_report_and_offline_replay(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(cli, "REPO_ROOT", root))
        for name in ("TUCE_PROVIDER", "OPENAI_BASE_URL", "OPENAI_RESPONSE_FORMAT"):
            os.environ.pop(name, None)
        os.environ.update(OPENAI_MODEL="default", OPENAI_API_KEY="test-secret")
        (root / ".env").write_text(f"TUCE_PROVIDER=openai\nOPENAI_BASE_URL={self.base}\n"
                                  "OPENAI_API_KEY=ignored-file-key\nOPENAI_RESPONSE_FORMAT=json_schema\n")
        # Remove annotations, but keep deliberately incorrect facts to exercise ingestion.
        output = json.loads(json.dumps(FIXTURE), object_hook=lambda d: {
            k: v for k, v in d.items() if not k.startswith("_")})
        self.choice["message"]["content"] = json.dumps(output)
        self.enterContext(patch.object(cli, "EXTRACT_ROOT", root))
        log = self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.enterContext(contextlib.redirect_stderr(io.StringIO()))
        self.assertEqual(cli.main(["extract", "--model", "override", "--pages", "1,4-5,133-135"]), 0)
        path, auth, payload = self.calls[0]
        self.assertEqual((path, auth), ("/v1/chat/completions", "Bearer test-secret"))
        self.assertEqual(payload["model"], "override")
        self.assertEqual(payload["response_format"]["type"], "json_schema")
        self.assertIn("chuyển 10 dây chuyền", payload["messages"][1]["content"])
        run_path = next(root.glob("*/runs/*.json"))
        self.assertNotIn("test-secret", run_path.read_text())
        run = json.loads(run_path.read_text())
        self.assertEqual((run["provider"], run["model"], run["usage"]["total_tokens"]), ("openai", "served", 123))
        self.assertEqual(cli.main(["extract", "--replay", str(run_path)]), 0)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(log.getvalue().count("accepted 9 facts, rejected 3"), 2)
        case = run_path.parents[1] / "case"
        self.assertEqual(cli.main(["report", "--case", str(case), "--out", str(root / "report.md")]), 0)
        self.assertIn("keeps planned annual capacity", log.getvalue())

    def test_keyless_prompt_mode(self):
        with patch.object(compat, "page_prompt", return_value=("page", "instruction")):
            req = compat.build_request(SRC, [1], None, "local", "prompt")
        self.choice["message"]["content"] = '{"entities":null,"facts":[],"tables":[],"notes":[]}'
        compat.call_model(req, self.base)
        _, auth, body = self.calls[0]
        self.assertIsNone(auth)
        self.assertNotIn("response_format", body)
        self.assertIn("product_label", body["messages"][0]["content"])

    def test_invalid_results_never_reach_ingestion(self):
        for reason, content, error in [("length", "{}", "truncated"), ("stop", "{}", "validation"),
                                       ("stop", "not json", "JSON"), ("content_filter", "", "declined")]:
            self.choice.update(finish_reason=reason, message={"content": content})
            with self.assertRaisesRegex(ExtractionError, error):
                compat.call_model({}, self.base)
