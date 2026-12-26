"""Text-only Chat Completions adapter for hosted and local models."""

import json
import os
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from .extract import SCHEMA, SYSTEM, ExtractionError, page_prompt


def build_request(source, pages, cache, model, response_format):
    if not model or not model.strip():
        raise ExtractionError("set --model or OPENAI_MODEL to the endpoint's model ID")
    texts, instruction = page_prompt(source, pages, cache)
    system = SYSTEM + "\nReturn only the extraction as one JSON object."
    request = {"model": model}
    if response_format == "json_schema":
        request["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "permit_extraction", "strict": True, "schema": SCHEMA},
        }
    else:
        system += "\nFollow this JSON schema:\n" + json.dumps(SCHEMA)
    request["messages"] = [
        {"role": "system", "content": system},
        {"role": "user", "content": texts + "\n\n" + instruction},
    ]
    return request


def call_model(request, base_url):
    try:
        from jsonschema import Draft202012Validator
    except ImportError as exc:
        raise ExtractionError("install requirements-openai.txt to validate model output") from exc

    url = urlsplit(base_url)
    if (url.scheme not in ("http", "https") or not url.hostname or url.username is not None
            or url.query or url.fragment):
        raise ExtractionError("use a base URL such as https://api.openai.com/v1 without credentials or query")
    key = os.getenv("OPENAI_API_KEY", "").strip()
    if not key and url.hostname == "api.openai.com":
        raise ExtractionError("set OPENAI_API_KEY or specify a compatible server with --base-url")
    req = Request(base_url.rstrip("/") + "/chat/completions",
                  data=json.dumps(request, ensure_ascii=False).encode(),
                  headers={"Content-Type": "application/json"})
    if key:
        req.add_unredirected_header("Authorization", f"Bearer {key}")
    try:
        with urlopen(req, timeout=600) as response:
            data = json.load(response)
            request_id = response.headers.get("x-request-id")
    except HTTPError as exc:
        raise ExtractionError(f"chat endpoint returned HTTP {exc.code}; check the base URL, "
                              "key, model and response format") from exc
    except OSError as exc:
        raise ExtractionError("could not reach the chat endpoint; check --base-url and server availability") from exc
    except ValueError as exc:
        raise ExtractionError("chat endpoint did not return JSON") from exc

    try:
        choice = data["choices"][0]
        message = choice["message"]
        reason = choice.get("finish_reason")
        if message.get("refusal") or reason == "content_filter":
            raise ExtractionError("model declined the extraction")
        if reason == "length":
            raise ExtractionError("model output was truncated; request fewer pages")
        if reason not in (None, "stop"):
            raise ExtractionError("model stopped without a completed answer")
        output = json.loads(message["content"])
    except (KeyError, IndexError, TypeError, AttributeError, ValueError) as exc:
        raise ExtractionError("expected a JSON object in choices[0].message.content") from exc
    error = next(Draft202012Validator(SCHEMA).iter_errors(output), None)
    if error:
        raise ExtractionError(f"invalid extraction at {error.json_path}: failed {error.validator} validation")
    return {"output": output, "model": data.get("model") or request["model"], "stop_reason": reason,
            "request_id": request_id or data.get("id"), "usage": data.get("usage")}
