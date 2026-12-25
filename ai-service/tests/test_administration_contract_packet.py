from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator, FormatChecker, ValidationError


SPEC=yaml.safe_load((Path(__file__).parents[2]/"docs/contracts/business-draft.openapi.yaml").read_text())


def validate(name,value):
    Draft202012Validator({"$ref":f"#/components/schemas/{name}","components":SPEC["components"]},format_checker=FormatChecker()).validate(value)


BASE={"id":"10000000-0000-4000-8000-000000000101","email":"customer@example.invalid","role":"CUSTOMER",
      "status":"ACTIVE","createdAt":"2026-12-25T00:00:00Z"}


def test_directory_payloads_match_merged_dtos_and_forbid_secrets():
    validate("AdminUserSummary",BASE)
    validate("AdminUserDetail",BASE|{"hasPassword":True})
    validate("AdminUserPage",{"items":[BASE],"page":0,"size":20,"total":1})
    for secret in ("passwordHash","accessToken"):
        with pytest.raises(ValidationError):validate("AdminUserDetail",BASE|{"hasPassword":True,secret:"forbidden"})


def test_overview_additions_are_nonnegative_and_legacy_compatible():
    names=("customers","merchantsApproved","merchantsPending","merchantsRejected","admins","disabledAccounts","listingsVisible","listingsHidden")
    legacy=dict.fromkeys(names,0)
    validate("AdminOverview",legacy)
    validate("AdminOverview",legacy|{"storesActive":1,"listingsAvailable":3})
    for invalid in (-1,"3",True):
        with pytest.raises(ValidationError):validate("AdminOverview",legacy|{"storesActive":invalid})


def test_password_and_throttle_paths_are_documented_without_writer_activation():
    validate("PasswordChange",{"currentPassword":"old-synthetic-password","newPassword":"new-synthetic-password"})
    with pytest.raises(ValidationError):validate("PasswordChange",{"currentPassword":"old","newPassword":"short"})
    paths=SPEC["paths"]
    assert paths["/api/v1/auth/login"]["post"]["responses"]["429"]["$ref"].endswith("/Throttled")
    assert "204" in paths["/api/v1/users/me/password"]["post"]["responses"]
    assert "/api/v1/admin/users/{userId}" in paths
    assert "x-implementation-status" not in paths["/api/v1/admin/users/{userId}/status"]["patch"]
    assert paths["/api/v1/users/me"]["patch"]["x-implementation-status"] == "accepted-contract-pending-provider"


def test_profile_and_status_mutations_reject_privileged_and_blank_fields():
    validate("Profile", {key: BASE[key] for key in ("id", "email", "role")})
    validate("ProfileChange", {"displayName": None})
    validate("ProfileChange", {"displayName": "PLATERA test customer"})
    for payload in ({}, {"displayName": "  "}, {"displayName": "a\0b"}, {"displayName": None, "role": "ADMIN"}):
        with pytest.raises(ValidationError):
            validate("ProfileChange", payload)
    validate("AccountStatusChange", {"status": "DISABLED", "reason": "Synthetic moderation case"})
    with pytest.raises(ValidationError):
        validate("AccountStatusChange", {"status": "DISABLED", "reason": " "})


def test_checkout_intent_contract_cannot_accept_forged_owner_or_legacy_checkout():
    intent = {"id": BASE["id"], "cartRevision": BASE["id"], "expiresAt": "2026-12-26T00:00:00Z"}
    validate("CheckoutIntent", intent)
    legacy = {"pickupSlotId": BASE["id"], "expectedTotal": "12.50"}
    request = legacy | {"intentId": intent["id"]}
    validate("Checkout", request)
    for invalid in (legacy, request | {"customerId": BASE["id"]}, request | {"expectedTotal": 12.5}):
        with pytest.raises(ValidationError):
            validate("Checkout", invalid)
    checkout = SPEC["paths"]["/api/v1/checkout"]["post"]
    assert set(checkout["responses"]) >= {"200", "201", "404", "409", "410", "503"}
    assert checkout["parameters"] == [{"$ref": "#/components/parameters/IdempotencyKey"}]


def test_recognition_contract_requires_explicit_quantity_and_excludes_safety_claims():
    camera = yaml.safe_load((Path(__file__).parents[2] / "docs/contracts/recognition.openapi.yaml").read_text())
    schema = lambda name: Draft202012Validator({"$ref": f"#/components/schemas/{name}", "components": camera["components"]},
                                               format_checker=FormatChecker())
    unknown = {"recognitionId": BASE["id"], "ingredientId": None, "label": None, "outcome": "UNKNOWN",
               "confidence": .3, "modelVersion": "contract-fixture", "requiresConfirmation": True, "expiresAt": "2026-12-25T00:10:00Z"}
    schema("Recognition").validate(unknown)
    for invalid in (unknown | {"ingredientId": BASE["id"]}, unknown | {"allergySafe": True}, unknown | {"quantity": "1"}):
        with pytest.raises(ValidationError):
            schema("Recognition").validate(invalid)
    confirmed = {"ingredientId": BASE["id"], "quantity": "2", "unit": "EACH", "userConfirmed": True}
    schema("Confirmation").validate(confirmed)
    with pytest.raises(ValidationError):
        schema("Confirmation").validate(confirmed | {"quantity": "0.5"})


def test_recommendation_versions_distinguish_legacy_and_cannot_expose_incomplete_basket():
    validate("MealRequest", {"text": "Dinner for two"})
    validate("MealRequestV2", {"contractVersion": 2, "text": "Dinner for two"})
    with pytest.raises(ValidationError):
        validate("MealRequest", {"contractVersion": 2, "text": "Dinner for two"})
    payload = {"contractVersion": 2, "snapshotId": BASE["id"], "ruleVersion": "test-v2", "outcome": "INCOMPLETE",
               "parsed": {"allergyStatement": "UNPROVIDED", "observations": []}, "clarifications": [], "results": []}
    validate("RecommendationsV2", payload)
    with pytest.raises(ValidationError):
        validate("RecommendationsV2", payload | {"outcome": "RECOMMENDED"})
    with pytest.raises(ValidationError):
        validate("Recommendations", payload)
