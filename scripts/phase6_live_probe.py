"""New bilingual/time integration checks in an isolated synthetic development stack.

Creates one synthetic customer; never stores credentials/tokens or imports a cart.
"""
import argparse
import json
import secrets
import time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError


def probe(origin):
    if not origin.startswith(("http://127.0.0.1:", "http://localhost:")):
        raise ValueError("Use an isolated loopback development stack")
    token = None

    def call(path, data=None, content_type="application/json"):
        headers = {"Content-Type": content_type}
        if token:
            headers["Authorization"] = "Bearer " + token
        req = Request(origin + path, data=data if isinstance(data, bytes) else None if data is None else json.dumps(data).encode(), headers=headers)
        started = time.perf_counter()
        try:
            response = urlopen(req, timeout=12)
        except HTTPError as error:
            response = error
        with response:
            raw = response.read()
            return response.status, json.loads(raw) if raw else {}, (time.perf_counter() - started) * 1000

    for _ in range(90):
        try:
            if call("/api/v1/health/ready")[0] == 200:
                break
        except OSError:
            pass
        time.sleep(1)
    else:
        raise RuntimeError("Isolated stack did not become ready")
    credentials = {"email": "phase6-" + secrets.token_hex(8) + "@example.test", "password": secrets.token_urlsafe(24)}
    assert call("/api/v1/auth/register", credentials)[0] == 201
    status, session, _ = call("/api/v1/auth/login", credentials)
    assert status == 200
    token = session["accessToken"]
    pairs = [
        ("budget", "RM30 for 2", "Bajet RM30 untuk dua orang"),
        ("time", "RM30 for 2 within 30 minutes", "Bajet RM30 untuk dua orang dalam 30 minit"),
        ("exclusion", "RM30 for 2 without broccoli", "Bajet RM30 untuk dua orang tanpa brokoli"),
        ("allergy-refusal", "RM30 for 2 allergic to broccoli", "Bajet RM30 untuk dua orang alergi kepada brokoli"),
    ]
    results = []

    def comparable(body):
        return {"outcome": body.get("outcome"), "clarifications": body.get("clarifications", []),
                "baskets": [{"recipeId": r["recipeId"], "storeId": r["storeId"], "total": r["total"], "items": r["items"]}
                            for r in body.get("results", [])]}

    for name, english, malay in pairs:
        answers = []
        for language, text in (("en", english), ("ms", malay)):
            status, body, ms = call("/api/v1/recommendations", {"contractVersion": 2, "text": text})
            assert status == 200, (name, language, status)
            answers.append(comparable(body))
            results.append({"case": name, "language": language, "status": status, "milliseconds": ms,
                            "result": comparable(body), "explanationsBounded": all(len(r["explanation"]) <= 500 for r in body.get("results", []))})
        assert answers[0] == answers[1], (name, "Bilingual provider disagreement")
        if name in ("budget", "time"):
            assert answers[0]["outcome"] == "RECOMMENDED", (name, answers)
        if name == "allergy-refusal":
            assert answers[0]["outcome"] == "NEEDS_CLARIFICATION" and not answers[0]["baskets"]
    status, _, _ = call("/api/v1/ingredient-recognitions", b"withheld-body-not-decoded", "image/jpeg")
    assert status == 503, "Recognition must remain withheld"
    return {"scope": "New synthetic customer, live Java/PostgreSQL/FastAPI; no cart/order mutation or model activation",
            "checks": 9, "passed": 9, "bilingualPairs": 4, "recognitionStatus": status, "requests": results,
            "humanAcceptance": False, "credentialsRecorded": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Refusing to overwrite integration evidence")
    result = probe(args.origin)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"passed": result["passed"], "checks": result["checks"], "recognitionStatus": result["recognitionStatus"]}))
