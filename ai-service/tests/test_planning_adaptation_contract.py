"""CORE-005 wire and fixture checks, without enabling a provider."""
from decimal import Decimal
import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
import pytest
from referencing import Registry
from referencing.jsonschema import DRAFT202012
import yaml

ROOT = Path(__file__).resolve().parents[2] / "docs" / "contracts"
DOCUMENT = ROOT / "planning-adaptation-draft.openapi.yaml"
SPEC = yaml.safe_load(DOCUMENT.read_text(encoding="utf-8"))
REGISTRY = Registry().with_resources(
    (path.as_uri(), DRAFT202012.create_resource(yaml.safe_load(path.read_text(encoding="utf-8"))))
    for path in ROOT.glob("*.yaml")
)
FIXTURES = json.loads((ROOT / "fixtures/planning-adaptation.json").read_text(encoding="utf-8"))
REQUEST = FIXTURES["request"]
DRAFT = FIXTURES["draft"]
SNAPSHOT = {**FIXTURES["snapshot"], "constraints": REQUEST}
PLAN = {"snapshotId": REQUEST["snapshotId"], "outcome": "DRAFT", "plan": None, "drafts": [DRAFT], "reasons": []}
REFERENCE = {"snapshotId": REQUEST["snapshotId"], "expectedVersion": 4}


def valid(name, payload):
    return Draft202012Validator(
        {"$ref": DOCUMENT.as_uri() + "#/components/schemas/" + name},
        registry=REGISTRY,
        format_checker=FormatChecker(),
    ).is_valid(payload)


def refs(node):
    if isinstance(node, dict):
        if "$ref" in node:
            yield node["$ref"]
        for value in node.values():
            yield from refs(value)
    if isinstance(node, list):
        for value in node:
            yield from refs(value)


def test_contract_references_and_security():
    for ref in refs(SPEC):
        REGISTRY.resolver(DOCUMENT.as_uri()).lookup(ref)
    assert SPEC["security"] == [{"Bearer": []}]
    workflow_path = SPEC["paths"]["/internal/v1/meal-plan-workflow"]["$ref"]
    workflow = REGISTRY.resolver(DOCUMENT.as_uri()).lookup(workflow_path).contents["post"]
    assert workflow["security"] == [{"ServiceToken": []}]
    statuses = SPEC["paths"]["/api/v1/meal-plans/{planId}/confirm"]["post"]["responses"]
    problem = Draft202012Validator(
        {"$ref": (ROOT / "business-draft.openapi.yaml").as_uri() + "#/components/schemas/Problem"},
        registry=REGISTRY,
    )
    for fixture in FIXTURES["problems"].values():
        assert str(fixture["status"]) in statuses
        problem.validate(fixture)


def test_positive_plan_and_conservation_fixture():
    assert valid("NewPlan", REQUEST)
    assert valid("WorkflowSnapshot", SNAPSHOT)
    assert valid("PlanResult", PLAN)
    allocations = [row for entry in DRAFT["entries"] for row in entry["allocations"]] + DRAFT["leftovers"]
    assert len({(row["sourceId"], row["unit"]) for row in allocations}) == 1
    assert {entry["day"] for entry in DRAFT["entries"]} == {1, 2}
    assert sum(Decimal(row["quantity"]) for row in allocations) == Decimal(SNAPSHOT["pantry"][0]["quantity"])


@pytest.mark.parametrize("outcome,reason", [("INFEASIBLE", "EXPIRY"), ("NEEDS_CLARIFICATION", "UNVERIFIED_FACT")])
def test_failed_plan_cannot_expose_a_draft(outcome, reason):
    assert valid("PlanResult", {**PLAN, "outcome": outcome, "drafts": [], "reasons": [reason]})
    assert not valid("PlanResult", {**PLAN, "outcome": outcome, "reasons": [reason]})


def test_confirmation_requires_accepted_draft_and_exact_revision():
    accepted = {**REFERENCE, "draftId": DRAFT["draftId"], "userConfirmed": True}
    assert valid("ConfirmDraft", accepted)
    assert not valid("ConfirmDraft", {**accepted, "userConfirmed": False})
    assert not valid("ConfirmDraft", {**accepted, "expectedVersion": -1})
    assert not valid("ConfirmDraft", {**accepted, "customerId": REQUEST["snapshotId"]})


def test_alternatives_and_private_snapshot_reject_unapproved_inputs():
    alternative = {**REFERENCE, "change": {"budget": "13.00"}}
    assert valid("AlternativeRequest", alternative)
    assert not valid("AlternativeRequest", {**alternative, "change": {"allergies": []}})
    assert not valid("NewPlan", {**REQUEST, "allergyStatement": "REPORTED"})
    assert not valid("WorkflowSnapshot", {**SNAPSHOT, "accountId": REQUEST["snapshotId"]})
    assert not valid("WorkflowSnapshot", {**SNAPSHOT, "operation": "REPAIR"})
    assert valid("WorkflowSnapshot", {**SNAPSHOT, "operation": "REPAIR", "previousDraft": DRAFT})


def test_feedback_is_structured_and_consent_starts_off():
    correction = {"event": "CORRECT", "recommendationVersion": 1,
                  "correction": {"ingredientId": SNAPSHOT["pantry"][0]["ingredientId"]}}
    assert valid("Feedback", correction)
    assert not valid("Feedback", {**correction, "event": "REJECT"})
    assert not valid("Feedback", {**correction, "notes": "raw text"})
    assert valid("Preferences", {"enabled": False, "version": 0, "hasLearnedState": False})
    assert not valid("Preferences", {"enabled": False, "version": 0, "hasLearnedState": True})


def test_changed_draft_cites_before_state_and_rule_evidence():
    changed = {**PLAN, "outcome": "CHANGED", "reasons": ["STOCK"]}
    assert not valid("PlanResult", changed)
    evidence = {"reason": "STOCK", "ruleVersion": "draft-rules-v1", "subjectId": REQUEST["snapshotId"]}
    assert valid("PlanResult", {**changed, "previousDraftId": DRAFT["draftId"], "evidence": [evidence]})


def test_planning_privacy_revision():
    for path, operations in SPEC["paths"].items():
        if path.startswith("/api/"):
            for method in ("get", "post", "patch", "delete"):
                if method in operations:
                    assert operations[method]["x-required-role"] == "customer"
    issuer = SPEC["paths"]["/api/v1/meal-plan-snapshots"]["post"]
    assert "201" in issuer["responses"]
    delete = SPEC["paths"]["/api/v1/meal-plans/{planId}"]["delete"]
    assert {"204", "404", "409"}.issubset(delete["responses"])
    assert not valid("NewPlan", {**REQUEST, "acceptedStorageNoticeVersion": "unapproved"})
    assert not valid("NewPlan", {**REQUEST, "allergyStatement": "REPORTED", "allergies": ["free text"]})
    assert valid("NewPlan", {**REQUEST, "allergyStatement": "REPORTED", "allergies": ["peanuts"]})
    assert not valid("NewPlan", {**REQUEST, "dietaryRestrictions": ["anything"]})


def test_swap_needs_the_shown_condition_and_confirmation():
    ids = [f"00000000-0000-4000-8000-00000000001{index}" for index in range(3)]
    shown = dict(zip(("recipeId", "ingredientId", "replacementId"), ids, strict=True), condition="Synthetic condition")
    swap = {**shown, "confirmed": True}

    def request(change):
        return valid("AlternativeRequest", {**REFERENCE, "change": change})

    assert request({"substitution": swap})
    assert not request({"substitution": {**swap, "confirmed": False}})
    assert not request({"substitution": shown})
    assert not request({"substitution": swap, "servings": 2})
    assert valid("PlanResult", {**PLAN, "drafts": [{**DRAFT, "substitutions": [shown]}]})
    assert not valid("PlanResult", {**PLAN, "drafts": [{**DRAFT, "substitutions": [swap]}]})
