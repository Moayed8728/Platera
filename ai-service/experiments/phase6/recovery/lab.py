"""Launch the PLATERA lab on loopback with explicit opt-in and local artifacts."""
import argparse
import base64
import binascii
import hmac
import json
import secrets
import sys
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

ROOT = Path(__file__).resolve().parents[4]
WEB = Path(__file__).with_name("lab_web")
sys.path.insert(0, str(ROOT / "ai-service"))
from app.snapshot import Ingredient
from app.understanding_v5 import understand_request as v5
from app.understanding_v7 import understand_request as v7
from app.understanding_v7_2 import understand_request as v7_2
from infer import load_matcher, load_vision, read
from splits import hash_file

PHOTO_CLASSES = ["brinjal", "carrot", "garlic", "ginger", "potato", "tomato"]
REQUEST_FIELDS = {
    "budget", "servings", "planning_days", "preparation_minutes", "meal_count",
    "preferred_ingredients", "required_ingredients", "excluded_ingredients", "allergies",
    "dietary_requirements", "allergy_statement", "pantry", "meal_types",
}
OUTCOMES = {
    "matching": {"MATCH", "NO_MATCH", "ASK"},
    "photo": {*PHOTO_CLASSES, "UNKNOWN"},
    "request": {"PARSED", "NEEDS_CLARIFICATION", "INVALID_INPUT"},
}
MAX_BODY = 7_100_000


def normalize_fields(fields):
    return {key: sorted(value, key=lambda item: json.dumps(item, sort_keys=True)) if isinstance(value, list) else value
            for key, value in fields.items()
            if value not in (None, [], "") and not (key == "allergy_statement" and value == "UNPROVIDED")}


def compare(kind, expected, prediction, catalog_ids):
    if expected is None:
        return None
    if not isinstance(expected, dict) or not isinstance(expected.get("outcome"), str) or expected["outcome"] not in OUTCOMES[kind]:
        raise ValueError("Choose a valid expected outcome")
    keys = {"outcome"}
    correct = expected["outcome"] == prediction["outcome"]
    if kind == "matching" and expected["outcome"] == "MATCH":
        keys.add("candidateId")
        candidate = expected.get("candidateId")
        if not isinstance(candidate, str) or candidate not in catalog_ids:
            raise ValueError("Choose an expected catalogue ingredient")
        correct = correct and candidate == prediction["candidateId"]
    if kind == "request" and "fields" in expected:
        keys.add("fields")
        fields = expected["fields"]
        if not isinstance(fields, dict) or not fields.keys() <= REQUEST_FIELDS:
            raise ValueError("Expected request fields must be a JSON object of supported fields")
        correct = correct and normalize_fields(fields) == normalize_fields(prediction["fields"])
    if not expected.keys() <= keys:
        raise ValueError("Unexpected comparison field")
    return correct


def request_prediction(method, version, text, foods):
    response = method(text, foods)
    values = response.model_dump()
    return {"outcome": response.outcome, "fields": normalize_fields({key: values[key] for key in REQUEST_FIELDS}),
            "clarifications": values["clarifications"], "version": version, "confidence": None}


class Lab:
    def __init__(self, args):
        self.token = secrets.token_urlsafe(24)
        self.lock = threading.Lock()
        self.candidates = {}
        self.loaded = {}
        catalog = read(args.match_data)["catalog"]
        self.catalog = [{"id": row["id"], "name": row["name"]} for row in catalog]
        self.catalog_ids = {row["id"] for row in catalog}
        foods = [Ingredient(id=UUID(int=i), name=row["name"], aliases=row["aliases"])
                 for i, row in enumerate(catalog, 1)]
        for label, version, method in (("V5 baseline", "en-ms-grammar-v5-dev1", v5),
                                       ("V7 quantity scope", "en-ms-grammar-v7-dev1", v7),
                                       ("V7 with regional request framing", "en-ms-grammar-v7-dev2", v7_2)):
            self.add("request", label, version,
                     lambda m=method, v=version: lambda text: request_prediction(m, v, text, foods))
        if args.match_run:
            self.add_match_run(args.match_run, args.match_data, args.pretrained / "e5")
        if args.extra_match_run:
            self.add_match_run(args.extra_match_run, args.extra_match_data, args.pretrained / "e5")
        if args.photo_run:
            self.add_photo_run(args.photo_run, args.pretrained)
        if args.extra_photo_run:
            self.add_photo_run(args.extra_photo_run, args.pretrained)

    def add_match_run(self, run, data, e5):
        kind = "E5 prototypes" if read(run / "configuration.json").get("trainOnlyPrototypes") else "E5"
        for method in ("ann", "dnn"):
            checkpoint = run / f"{method}-weights.json"
            version = f"{method}-{hash_file(checkpoint)[:12]}"
            config = SimpleNamespace(run=run, data=data, e5=e5, method=method)
            self.add("matching", f"{kind} + {method.upper()}", version, lambda c=config: load_matcher(c))

    def add_photo_run(self, run, pretrained):
        methods = read(run / "configuration.json")["methods"]
        for method, details in methods.items():
            checkpoint = run / f"{method}.safetensors"
            if checkpoint.is_file():
                for gate in ("energy+prototype", "energy-vs-unknown", "softmax"):
                    if gate not in details["settings"]:
                        continue
                    version = f"{method}-{hash_file(checkpoint)[:12]}-{gate}"
                    config = SimpleNamespace(run=run, pretrained=pretrained, method=method, gate=gate)
                    self.add("photo", f"{method} / {gate}", version, lambda c=config: load_vision(c))

    def add(self, kind, name, version, loader):
        self.candidates[version] = ({"kind": kind, "name": name, "version": version}, loader)

    def config(self):
        return {"candidates": [item[0] for item in self.candidates.values()],
                "catalog": self.catalog, "photoClasses": PHOTO_CLASSES}

    def evaluate(self, value):
        if not isinstance(value, dict) or not value.keys() <= {"candidate", "input", "expected"}:
            raise ValueError("Invalid evaluation request")
        name = value.get("candidate")
        if not isinstance(name, str) or name not in self.candidates:
            raise ValueError("Choose an available candidate")
        info, loader = self.candidates[name]
        kind, payload = info["kind"], value.get("input")
        limit = 160 if kind == "matching" else 500
        if not isinstance(payload, str) or not payload.strip() or (kind != "photo" and len(payload) > limit):
            raise ValueError("Provide a bounded development input")
        if kind == "photo":
            try:
                payload = base64.b64decode(payload, validate=True)
            except (ValueError, binascii.Error) as error:
                raise ValueError("Invalid encoded image") from error
            if not 1 <= len(payload) <= 5 * 1024 * 1024:
                raise ValueError("The photo must be at most 5 MiB")
        with self.lock:
            if name not in self.loaded:
                loaded = loader()
                self.loaded = {key: fn for key, fn in self.loaded.items() if self.candidates[key][0]["kind"] != kind}
                self.loaded[name] = loaded
            start = time.perf_counter()
            prediction = self.loaded[name](payload)
            elapsed = (time.perf_counter() - start) * 1000
        expected = value.get("expected")
        return {"candidate": info, "prediction": prediction, "expected": expected,
                "correct": compare(kind, expected, prediction, self.catalog_ids),
                "inferenceMs": round(elapsed, 3), "scope": "MANUAL_DEVELOPMENT"}


def handler_for(lab, authority):
    origin = f"http://{authority}"
    assets = {"/": ("index.html", "text/html; charset=utf-8"),
              "/lab.js": ("lab.js", "text/javascript; charset=utf-8"),
              "/lab.css": ("lab.css", "text/css; charset=utf-8")}

    class Handler(BaseHTTPRequestHandler):
        timeout = 20

        def log_message(self, *args):
            return

        def send_content(self, status, content_type, payload):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; img-src 'self' blob:; media-src 'self' blob:; frame-ancestors 'none'; form-action 'none'")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Permissions-Policy", "camera=(self), microphone=(), geolocation=()")
            self.end_headers()
            self.wfile.write(payload)

        def send_json(self, status, value):
            self.send_content(status, "application/json", json.dumps(value, allow_nan=False).encode())

        def do_GET(self):
            if self.headers.get("Host") != authority:
                return self.send_json(HTTPStatus.FORBIDDEN, {"error": "Open the printed loopback URL"})
            if self.path == "/api/config":
                return self.send_json(HTTPStatus.OK, lab.config())
            if self.path in assets:
                name, content_type = assets[self.path]
                raw = (WEB / name).read_bytes()
                if self.path == "/":
                    raw = raw.replace(b"__LAB_TOKEN__", lab.token.encode())
                return self.send_content(HTTPStatus.OK, content_type, raw)
            return self.send_json(HTTPStatus.NOT_FOUND, {"error": "Unknown lab route"})

        def do_POST(self):
            nonce = self.headers.get("X-Platera-Lab", "")
            if (self.headers.get("Host") != authority or self.headers.get("Origin") != origin
                    or not nonce.isascii() or not hmac.compare_digest(nonce, lab.token)):
                return self.send_json(HTTPStatus.FORBIDDEN, {"error": "Use the local evaluation page"})
            if self.path != "/api/evaluate":
                return self.send_json(HTTPStatus.NOT_FOUND, {"error": "Unknown lab route"})
            raw_size = self.headers.get("Content-Length", "")
            if not raw_size.isascii() or not raw_size.isdecimal() or len(raw_size) > 8:
                return self.send_json(HTTPStatus.LENGTH_REQUIRED, {"error": "Provide a bounded body"})
            size = int(raw_size)
            if not 1 <= size <= MAX_BODY:
                return self.send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "The input is too large"})
            if self.headers.get_content_type() != "application/json":
                return self.send_json(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"error": "Provide JSON"})
            try:
                return self.send_json(HTTPStatus.OK, lab.evaluate(json.loads(self.rfile.read(size))))
            except (ValueError, UnicodeError, OSError) as error:
                # Do not echo untrusted image decoder detail or local artifact paths.
                if isinstance(error, (UnicodeError, OSError, json.JSONDecodeError)):
                    return self.send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid input or unavailable model artifact"})
                return self.send_json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
            except Exception:
                return self.send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "Candidate failed; verify the local artifacts and environment"})

    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--development", action="store_true", required=True)
    parser.add_argument("--port", type=int, default=8769)
    old = ROOT / "artifacts/phase6-recovery"
    parser.add_argument("--match-data", type=Path, default=old / "matching-data-v2.json")
    parser.add_argument("--match-run", type=Path, default=old / "matching-run-v2")
    parser.add_argument("--extra-match-run", type=Path)
    parser.add_argument("--extra-match-data", type=Path)
    parser.add_argument("--photo-run", type=Path, default=old / "vision-run-v3")
    parser.add_argument("--extra-photo-run", type=Path)
    parser.add_argument("--pretrained", type=Path, default=ROOT / "artifacts/phase6/candidate-bundle-v4/pretrained")
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("Choose a port from 1024 to 65535")
    if bool(args.extra_match_run) != bool(args.extra_match_data):
        parser.error("Provide both the extra matching run and its matching data")
    import torch
    torch.set_num_threads(4)
    lab = Lab(args)
    authority = f"127.0.0.1:{args.port}"
    with ThreadingHTTPServer(("127.0.0.1", args.port), handler_for(lab, authority)) as server:
        print(f"PLATERA development lab: http://{authority}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
