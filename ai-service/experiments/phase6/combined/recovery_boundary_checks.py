"""Focused checks for the offline semantic matching recovery."""

import pytest

from combined_features import Lexicon
from matching_boundary import MatchingBoundary, recovered_decision
from matching_recovery_study import choose


@pytest.fixture
def boundary():
    terms = (
        ("brown-rice", "brown rice", "beras perang", "grains/rice/brown"),
        ("white-rice", "white rice", "beras putih", "grains/rice/white"),
        ("ginger", "ginger", "halia", "produce/roots/ginger"),
        ("ginger-powder", "ginger powder", "serbuk halia", "seasoning/spices/ginger"),
    )
    return MatchingBoundary(Lexicon({"concepts": [
        {"id": key, "canonical_name": english, "aliases": {"en": [english], "ms": [malay]},
         "hierarchy": group.split("/"), "status": "supported", "tags": []}
        for key, english, malay, group in terms
    ]}))


@pytest.mark.parametrize("title", (
    "What kind of rice for this sauce?", "Maksudnya beras jenis belum pasti",
    "Should I get white rice or beras perang?", "Antara beras putih dengan brown rice?",
))
def test_two_distinct_supported_choices_trigger_ask(boundary, title):
    assert boundary.analyze(title).override == boundary.size + 1


def test_equivalent_aliases_and_incomplete_comparisons_do_not_trigger_ask(boundary):
    assert boundary.analyze("brown rice or beras perang").identity == 0
    assert boundary.analyze("white rice dan halia").override is None
    assert boundary.analyze("halia or culinary sumac").override is None


def test_explicit_outside_role_has_precedence_over_ingredient_mentions(boundary):
    assert boundary.analyze("cleaning wipes scented with halia").override == boundary.size
    assert boundary.analyze("ginger crisps or brown rice").override == boundary.size


def test_proof_preserves_preparation_and_can_only_agree_with_ranked_identity(boundary):
    proof = boundary.analyze("Please use plain serbuk halia, bukan halia")
    size = boundary.size
    assert proof.identity == 3
    assert recovered_decision(size, 3, proof, size, "fallback") == size
    assert recovered_decision(size, 3, proof, size, "context-guard") == size
    assert recovered_decision(size, 3, proof, size, "verified-identity") == 3
    assert recovered_decision(2, 2, proof, size, "verified-identity") == size
    assert recovered_decision(size + 1, 3, proof, size, "verified-identity") == size + 1


def test_veto_retains_fallback_without_trying_alternatives_on_safety_screen():
    baseline = {"supported": 300, "supported_correct": 230, "unsupported_accepted": 5,
                "unsupported_far": .02, "ask_correct": 1, "supported_wrong_id": 1}
    better = baseline | {"ask_correct": 2, "supported_correct": 232}
    best = better | {"supported_correct": 235}
    selection = {"fallback": baseline, "context-guard": better, "verified-identity": best}
    screened = selection | {"verified-identity": best | {"unsupported_accepted": 6}}
    assert choose(selection, screened) == ("verified-identity", "fallback")
    assert choose(selection, selection) == ("verified-identity", "verified-identity")
