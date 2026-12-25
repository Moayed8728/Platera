"""Validate live Phase 2 responses against the checked-in OpenAPI, without changing catalog data."""
import argparse
import json
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from jsonschema import Draft202012Validator, FormatChecker
import yaml


def verify(origin):
    spec = yaml.safe_load((Path(__file__).resolve().parents[1] / "docs/contracts/business-draft.openapi.yaml").read_text())

    def request(path, *, method="GET", data=None, headers=None):
        encoded = None if data is None else json.dumps(data).encode()
        req = Request(origin + path, data=encoded, method=method, headers=headers or {})
        try:
            response = urlopen(req, timeout=8)
        except HTTPError as error:
            response = error
        with response:
            raw = response.read()
            # Spring's CORS protocol rejection is text; business successes/problems below must validate as JSON.
            body = json.loads(raw) if raw and response.headers.get_content_type() in (
                "application/json", "application/problem+json") else raw.decode()
            return response.status, response.headers, body

    def check(path, schema, expected=200):
        status, headers, body = request(path)
        assert status == expected, (path, status)
        if expected >= 400:
            assert headers.get_content_type() == "application/problem+json"
        Draft202012Validator({"$ref": f"#/components/schemas/{schema}", "components": spec["components"]},
                            format_checker=FormatChecker()).validate(body)
        return body

    stores = check("/api/v1/stores?size=100", "StorePage")
    assert stores["items"], "Synthetic dev stores must be available in the isolated stack"
    for store in stores["items"]:
        store_id = store["id"]
        listings = check(f"/api/v1/stores/{store_id}/listings?sort=PRICE_ASC&size=100", "ListingPage")
        check(f"/api/v1/stores/{store_id}/pickup-slots", "PickupPage")
        for listing in listings["items"]:
            detail = check(f'/api/v1/listings/{listing["id"]}', "Listing")
            batches = detail.pop("alternateBatches", [])
            assert detail == listing
            assert all(batch["storeId"] == store_id and batch["productId"] == detail["productId"]
                       and batch["id"] != detail["id"] and batch["availablePackages"] > 0 for batch in batches)
            assert len({batch["id"] for batch in batches}) == len(batches)
            assert detail["availablePackages"] > 0
        filtered = check(f"/api/v1/stores/{store_id}/listings?maxPrice=0.00&q=missing", "ListingPage")
        assert filtered["items"] == [] and filtered["total"] == 0
    check("/api/v1/stores?size=101", "Problem", 400)
    check("/api/v1/stores?page=-1", "Problem", 400)
    check("/api/v1/listings/not-a-uuid", "Problem", 400)
    check("/api/v1/listings/00000000-0000-4000-8000-000000000000", "Problem", 404)

    # Existing dev fixture credentials; never use these accounts outside disposable dev infrastructure.
    status, _, session = request("/api/v1/auth/login", method="POST",
        data={"email": "customer@example.invalid", "password": "platera-demo-2026"},
        headers={"Content-Type": "application/json"})
    assert status == 200
    bearer = {"Authorization": "Bearer " + session["accessToken"]}
    assert request("/api/v1/users/me", headers=bearer)[2]["role"] == "CUSTOMER"
    assert request("/api/v1/admin/overview", headers=bearer)[0] == 403
    assert request("/api/v1/stores", method="POST", headers=bearer)[0] == 403
    assert request("/api/v1/stores", headers={"Authorization": "Bearer invalid"})[0] == 401
    origin_header = "http://127.0.0.1:7357"
    status, headers, _ = request("/api/v1/auth/login", method="OPTIONS", headers={
        "Origin": origin_header, "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "content-type"})
    assert status == 200 and headers.get("Access-Control-Allow-Origin") == origin_header
    assert request("/api/v1/stores", headers={"Origin": "http://untrusted.invalid"})[0] == 403
    print("Live browse OpenAPI, identity, authorization and development CORS checks passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", default="http://127.0.0.1:8080")
    verify(parser.parse_args().origin.rstrip("/"))
