"""Check the draft commerce packet without treating it as a provider."""

from decimal import Decimal
import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
import pytest
from referencing import Registry
from referencing.jsonschema import DRAFT202012
import yaml


CONTRACTS = Path(__file__).resolve().parents[2] / "docs" / "contracts"
BUSINESS = (CONTRACTS / "business-draft.openapi.yaml").as_uri() + "#/components/schemas/"
PROPOSAL = (CONTRACTS / "cart-quote-proposal.schema.yaml").as_uri() + "#/$defs/"
REGISTRY = Registry().with_resources(
    (path.as_uri(), DRAFT202012.create_resource(yaml.safe_load(path.read_text(encoding="utf-8"))))
    for path in (CONTRACTS / "cart-quote-proposal.schema.yaml", CONTRACTS / "business-draft.openapi.yaml")
)
FIXTURE = json.loads((CONTRACTS / "fixtures/cart-quote-proposal.json").read_text(encoding="utf-8"))


def validator(ref):
    return Draft202012Validator({"$ref": ref}, registry=REGISTRY, format_checker=FormatChecker())


def test_quote_projects_to_the_existing_basket_and_cart_wire_formats():
    quote = FIXTURE["quote"]
    confirmation = FIXTURE["confirmation"]
    cart = FIXTURE["cart"]
    validator(PROPOSAL + "Quote").validate(quote)
    validator(PROPOSAL + "Confirmation").validate(confirmation)
    validator(BUSINESS + "Cart").validate(cart)
    lines = [{key: val for key, val in line.items() if key != "unitPrice"} for line in quote["items"]]
    basket = {"items": lines, "storeId": quote["storeId"], "total": quote["total"]}
    validator(BUSINESS + "BasketCandidate").validate(basket)
    assert cart["items"] == lines and cart["total"] == quote["total"]
    assert confirmation["recommendationQuoteId"] == quote["id"]
    assert cart["revision"] != confirmation["expectedCartRevision"]
    assert sum(Decimal(line["unitPrice"]) * line["packages"] for line in quote["items"]) == Decimal(quote["total"])
    assert len({line["listingId"] for line in quote["items"]}) == len(quote["items"])


@pytest.mark.parametrize("update", [
    {"confirmed": False},
    {"customerId": "10000000-0000-4000-8000-000000000101"},
    {"items": FIXTURE["cart"]["items"]},
    {"unitPrice": "0.01"},
    {"expectedCartRevision": "old"},
])
def test_confirmation_requires_explicit_consent_and_opaque_references(update):
    assert not validator(PROPOSAL + "Confirmation").is_valid(FIXTURE["confirmation"] | update)


def test_proposal_examples_cover_per_line_price_checks_and_existing_problem_shape():
    quote = FIXTURE["quote"]
    changed = FIXTURE["changedPrices"]
    assert all(Decimal(changed[line["listingId"]]) != Decimal(line["unitPrice"]) for line in quote["items"])
    assert sum(Decimal(changed[line["listingId"]]) * line["packages"] for line in quote["items"]) == Decimal(quote["total"])
    for problem in FIXTURE["problems"].values():
        validator(BUSINESS + "Problem").validate(problem)
    spec = yaml.safe_load((CONTRACTS / "business-draft.openapi.yaml").read_text(encoding="utf-8"))
    cart_body = spec["paths"]["/api/v1/cart"]["put"]["requestBody"]["content"]["application/json"]["schema"]
    assert cart_body == {"$ref": "#/components/schemas/CartChange"}
