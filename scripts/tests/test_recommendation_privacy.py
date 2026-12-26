"""The private recommendation service as a real process: who may call it, what it refuses and what it writes to its log.

Needs the ai-service environment: uv --directory ai-service run --locked pytest -q ../scripts/tests
"""
import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

pytest.importorskip("uvicorn")
ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = json.loads((ROOT / "docs/contracts/fixtures/phase4-recommendations.json").read_text(encoding="utf-8"))["snapshot"]
TOKEN = "synthetic-token-for-the-privacy-test-only"
RECOMMEND, PHOTO = "/internal/v1/recommendations", "/internal/v1/ingredient-recognitions"
SECRET = "zzprivatezz"


class Service:
    def __init__(self, folder):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.log = folder / "service.log"
        with self.log.open("wb") as output:
            self.process = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "app.main:create_app", "--factory", "--port", str(self.port),
                 "--log-level", "debug"], cwd=ROOT / "ai-service", stdout=output, stderr=subprocess.STDOUT,
                env={**os.environ, "COGNITIVE_SERVICE_TOKEN": TOKEN})

    def call(self, path, body=None, token=TOKEN, kind="application/json"):
        headers = {"Content-Type": kind} | ({"X-Service-Token": token} if token else {})
        request = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", body, headers)
        try:
            with urllib.request.urlopen(request, timeout=10) as answer:
                return answer.status, answer.read().decode()
        except urllib.error.HTTPError as error:
            return error.code, error.read().decode()


@pytest.fixture(scope="module")
def service(tmp_path_factory):
    running = Service(tmp_path_factory.mktemp("service"))
    try:
        for _ in range(100):
            try:
                running.call("/health/live")
                break
            except OSError:
                time.sleep(0.1)
        else:
            pytest.fail("The service did not start")
        yield running
    finally:
        running.process.terminate()
        running.process.wait(10)


def body(**changes):
    return json.dumps({**SNAPSHOT, **changes}).encode()


@pytest.mark.parametrize("path", [RECOMMEND, PHOTO])
@pytest.mark.parametrize("token", [None, "", "wrong", TOKEN + "x", TOKEN.upper()])
def test_calls_without_the_service_token_are_refused(service, path, token):
    assert service.call(path, body(), token)[0] == 401


def test_a_caller_without_a_token_learns_nothing_about_the_request(service):
    assert service.call(RECOMMEND, b"not json", None) == service.call(RECOMMEND, body(), None)


@pytest.mark.parametrize("field", ["userId", "customerId", "accountId", "email", "role"])
def test_an_identity_in_the_request_is_refused(service, field):
    assert service.call(RECOMMEND, body(**{field: SECRET})) == (422, '{"detail":"Invalid snapshot"}')


def test_no_documentation_page_describes_the_service(service):
    assert {service.call(path)[0] for path in ("/docs", "/redoc", "/openapi.json")} == {404}


def test_nothing_private_reaches_the_log_or_an_error(service):
    photo = b"\xff\xd8\xff" + SECRET.encode() * 50
    answers = [service.call(RECOMMEND, body(text=f"RM20 for two; allergic to peanut; {SECRET}")),
               service.call(RECOMMEND, body(text=SECRET * 100)),
               service.call(RECOMMEND, body(snapshotId=SECRET)),
               service.call(RECOMMEND, f'{{"text": "{SECRET}'.encode()),
               service.call(PHOTO, photo, kind="image/jpeg")]
    assert [status for status, _ in answers] == [200, 422, 422, 422, 503]
    assert not any(SECRET in text for _, text in answers)
    log = service.log.read_text(encoding="utf-8", errors="replace")
    assert log.count(RECOMMEND) >= 4  # the calls are in the log, their content is not
    assert SECRET not in log and TOKEN not in log and "peanut" not in log
