from uuid import UUID

import pytest
from pydantic import ValidationError

from app.conversation import ContextFacts, ContextRequest, propose_context
from app.snapshot import Ingredient


FOOD = Ingredient(id=UUID(int=1), name='broccoli', aliases=[])


def propose(text, facts=None):
    return propose_context(ContextRequest(text=text, facts=facts or ContextFacts(
        budget='20.00', servings=2), ingredients=[FOOD]))


@pytest.mark.parametrize('text', ['make it RM30', 'tukar kepada RM30', 'RM30'])
def test_budget_followup_preserves_confirmed_restrictions(text):
    before = ContextFacts(budget='20.00', servings=2, allergies={'milk'},
                          allergyStatement='REPORTED', excludedIngredientIds={FOOD.id},
                          dietaryRestrictions={'halal'})
    answer = propose(text, before)
    assert answer.outcome == 'PROPOSED'
    assert answer.facts.budget == '30.00'
    assert answer.facts.servings == 2
    assert answer.facts.allergies == {'milk'}
    assert answer.facts.excludedIngredientIds == {FOOD.id}
    assert answer.facts.dietaryRestrictions == {'halal'}
    assert [change.field for change in answer.changes] == ['budget']
    assert before.budget == '20.00'


def test_followup_servings_and_ingredient_exclusion():
    answer = propose('for four people')
    assert answer.facts.servings == 4 and answer.facts.budget == '20.00'
    answer = propose('without broccoli', answer.facts)
    assert answer.facts.excludedIngredientIds == {FOOD.id}
    assert answer.openRestrictions == ['EXCLUSION']


@pytest.mark.parametrize('text', ['allergic to kiwi', 'allergic to nuts', 'without unknownfood', 'make it a bit more'])
def test_unknown_followup_never_changes_confirmed_facts(text):
    before = ContextFacts(budget='20.00', servings=2)
    answer = propose(text, before)
    assert answer.outcome == 'NEEDS_CLARIFICATION'
    assert answer.facts == before and not answer.changes
    if 'allergic' in text:
        assert 'ALLERGY' in answer.openRestrictions


def test_fixed_allergy_codes_and_explicit_retraction_proposal():
    answer = propose('allergic to milk and eggs')
    assert answer.facts.allergies == {'milk', 'eggs'}
    assert answer.openRestrictions == ['ALLERGY']
    cleared = propose('no allergies', answer.facts)
    assert cleared.facts.allergyStatement == 'USER_STATED_NONE'
    assert not cleared.facts.allergies
    assert next(c for c in cleared.changes if c.field == 'allergies').relaxesRestriction
    # This is a proposal, with no side effect on the existing restrictions.
    assert answer.facts.allergies == {'milk', 'eggs'}


def test_new_context_never_inherits_allergies():
    assert not propose('RM25', ContextFacts()).facts.allergies
    with pytest.raises(ValidationError):
        ContextFacts(allergyStatement='REPORTED', allergies={'raw medical statement'})


def test_conflicting_allergy_statements_require_clarification():
    answer = propose('allergic to milk. no allergies')
    assert answer.outcome == 'NEEDS_CLARIFICATION'
    assert answer.openRestrictions == ['ALLERGY']
    assert not answer.changes


def test_boolean_servings_rejected():
    with pytest.raises(ValidationError):
        ContextFacts(servings=True)


@pytest.mark.parametrize('text', ['RM20', 'allergic to milk'])
def test_repeated_confirmed_fact_is_unchanged_without_reopening_restrictions(text):
    facts = ContextFacts(budget='20.00', allergies={'milk'}, allergyStatement='REPORTED')
    answer = propose(text, facts)
    assert answer.outcome == 'UNCHANGED'
    assert not answer.changes and not answer.clarifications and not answer.openRestrictions


@pytest.mark.parametrize('text,kind', [('skip peanuts', 'EXCLUSION'), ('taknak udang', 'EXCLUSION'),
                                    ('i react to nuts', 'ALLERGY'), ('pantang telur', 'ALLERGY')])
def test_unrecognized_restriction_wording_names_the_open_question(text, kind):
    answer = propose(text)
    assert answer.outcome == 'NEEDS_CLARIFICATION'
    assert kind in answer.openRestrictions


def test_private_context_endpoint_requires_token_and_returns_no_transcript(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import create_app
    token = 'synthetic-context-service-token-for-tests'
    monkeypatch.setenv('COGNITIVE_SERVICE_TOKEN', token)
    client = TestClient(create_app())
    payload = ContextRequest(text='make it RM30', facts=ContextFacts(budget='20.00'),
                             ingredients=[]).model_dump(mode='json')
    assert client.post('/internal/v1/conversations/propose', json=payload).status_code == 401
    response = client.post('/internal/v1/conversations/propose', json=payload,
                           headers={'X-Service-Token': token})
    assert response.status_code == 200
    assert response.json()['facts']['budget'] == '30.00'
    assert 'make it' not in response.text
    payload['owner'] = 'unexpected'
    assert client.post('/internal/v1/conversations/propose', json=payload,
                       headers={'X-Service-Token': token}).status_code == 422
