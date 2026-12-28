"""New synthetic language/personalization integration controls; no cart/order writes."""
import argparse
import json
import secrets
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def probe(origin):
    if not origin.startswith(("http://127.0.0.1:", "http://localhost:")):
        raise ValueError("Isolated loopback development stack required")
    token = None

    def call(path, body=None):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = "Bearer " + token
        request = Request(origin + path, data=None if body is None else json.dumps(body).encode(), headers=headers)
        try:
            response = urlopen(request, timeout=12)
        except HTTPError as error:
            response = error
        with response:
            raw = response.read()
            return response.status, json.loads(raw) if raw else {}

    for _ in range(90):
        try:
            if call("/api/v1/health/ready")[0] == 200:
                break
        except OSError:
            pass
        time.sleep(1)
    else:
        raise RuntimeError("Isolated stack did not become ready")
    credentials = {"email": "language-control-" + secrets.token_hex(8) + "@example.test", "password": secrets.token_urlsafe(24)}
    assert call("/api/v1/auth/register", credentials)[0] == 201
    status, session = call("/api/v1/auth/login", credentials)
    assert status == 200
    token = session["accessToken"]
    status, initial_preferences = call("/api/v1/cognitive-preferences")
    assert status == 200 and not initial_preferences["enabled"] and not initial_preferences["hasLearnedState"]
    controls = (
        ("soft-request-preference", "RM30 for two with broccoli", "RECOMMENDED"),
        ("complex-malay", "Bajet RM20 untuk dua orang; guna dada ayam; tanpa kubis bunga; dalam 30 minit; sebenarnya RM30", "RECOMMENDED"),
        ("explicit-budget-revision", "RM10 for two; actually RM30", "RECOMMENDED"),
        ("explicit-servings-revision", "RM30 for three; actually for two", "RECOMMENDED"),
        ("unmarked-budget-conflict", "RM20 for two; RM30", "NEEDS_CLARIFICATION"),
        ("negated-allergy", "RM30 for two; no broccoli allergy", "NEEDS_CLARIFICATION"),
        ("unconfirmed-pantry", "RM30 for two; pantry contains 250 g broccoli", "NEEDS_CLARIFICATION"),
        ("multiday-routing", "RM30 for two planning for three days", "NEEDS_CLARIFICATION"),
    )
    results = []
    for name, text, expected in controls:
        status, body = call("/api/v1/recommendations", {"contractVersion": 2, "text": text})
        assert status == 200 and body["outcome"] == expected, (name, status, body.get("outcome"))
        if expected == "RECOMMENDED":
            assert body["parsed"]["budget"] == "30.00" and body["parsed"]["servings"] == 2
            assert body["results"] and all(r["requiresConfirmation"] and len(r["explanation"]) <= 500 for r in body["results"])
            if name == "soft-request-preference":
                assert body["parsed"]["preferredIngredientIds"] and "request preferences" in body["results"][0]["explanation"]
        else:
            assert not body["results"]
        results.append({"case": name, "status": status, "outcome": body["outcome"], "clarifications": body.get("clarifications", []), "passed": True})
    status, final_preferences = call("/api/v1/cognitive-preferences")
    assert status == 200 and final_preferences == initial_preferences, "Request text must not fabricate learned behavior or consent"
    return {"scope": "Original synthetic controls on isolated live Java/PostgreSQL/FastAPI; no protected inputs, cart/order writes or human acceptance",
            "passed": 9, "cases": results, "requestPreferencesDidNotCreateLearning": True, "contextStored": False}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--origin", required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    if args.out.exists():
        p.error("Refusing to overwrite evidence")
    result = probe(args.origin)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8", newline="\n") as output:
        json.dump(result, output, indent=2); output.write("\n")
    print(json.dumps({"passed": result["passed"], "contextStored": False}))
