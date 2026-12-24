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
    assert "/api/v1/admin/users/{userId}/status" not in paths
    assert "patch" not in paths["/api/v1/users/me"]
