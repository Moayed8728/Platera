"""Stateless context proposals. Java owns confirmation, identity and persistence."""
from typing import Literal
import re
from uuid import UUID

from pydantic import Field, model_validator

from app.knowledge import ALLERGEN_CODES
from app.parser_selection import parse_request
from app.snapshot import Ingredient, WireModel


class ContextFacts(WireModel):
    budget: str | None = Field(default=None, pattern=r"^(0|[1-9][0-9]{0,9})\.[0-9]{2}$")
    servings: int | None = Field(default=None, strict=True, ge=1, le=100)
    days: int | None = Field(default=None, strict=True, ge=1, le=3)
    maximumMinutes: int | None = Field(default=None, strict=True, ge=1, le=1440)
    requiredIngredientIds: frozenset[UUID] = Field(default_factory=frozenset, max_length=100)
    excludedIngredientIds: frozenset[UUID] = Field(default_factory=frozenset, max_length=100)
    preferredIngredientIds: frozenset[UUID] = Field(default_factory=frozenset, max_length=100)
    dietaryRestrictions: frozenset[Literal['vegan', 'vegetarian', 'halal']] = Field(default_factory=frozenset)
    allergyStatement: Literal['UNPROVIDED', 'USER_STATED_NONE', 'REPORTED'] = 'UNPROVIDED'
    allergies: frozenset[str] = Field(default_factory=frozenset, max_length=14)

    @model_validator(mode='after')
    def consistent_allergies(self):
        if not self.allergies <= ALLERGEN_CODES:
            raise ValueError('Unsupported allergy code')
        if bool(self.allergies) != (self.allergyStatement == 'REPORTED'):
            raise ValueError('Inconsistent allergy statement')
        return self


class ContextRequest(WireModel):
    text: str = Field(min_length=1, max_length=500)
    facts: ContextFacts
    ingredients: list[Ingredient] = Field(max_length=500)


class ContextChange(WireModel):
    field: str
    before: str | int | list[str] | None
    after: str | int | list[str] | None
    relaxesRestriction: bool


class ContextProposal(WireModel):
    outcome: Literal['PROPOSED', 'UNCHANGED', 'NEEDS_CLARIFICATION']
    facts: ContextFacts
    changes: list[ContextChange]
    openRestrictions: list[Literal['ALLERGY', 'DIET', 'EXCLUSION']]
    clarifications: list[str]


def propose_context(request: ContextRequest) -> ContextProposal:
    # Only a fully scoped follow-up prefix is normalized. Unknown remainder still
    # reaches the normal parser and must be clarified.
    text = re.sub(r'^(?:make it|change (?:it|the budget) to|jadikan|tukar kepada)\s+', '',
                  request.text.strip(), flags=re.I)
    allergy_clause = re.search(r'\b(?:allergic to|alergi kepada|alahan kepada)\s+([^;.!?]+)', text, re.I)
    explicit_codes = None
    if allergy_clause:
        aliases = {code.replace('-', ' '): code for code in ALLERGEN_CODES}
        aliases.update({'egg': 'eggs', 'peanut': 'peanuts'})
        words = re.split(r'\s+(?:and|dan)\s+|\s*,\s*', allergy_clause[1].lower().strip())
        if all(word in aliases for word in words):
            explicit_codes = sorted({aliases[word] for word in words})
            text = text[:allergy_clause.start()] + text[allergy_clause.end():]
    parsed = parse_request(text or ' ', request.ingredients)
    old = request.facts.model_dump(mode='json')
    updated = dict(old)
    names = {item.name: str(item.id) for item in request.ingredients}
    fields = {'budget': 'budget', 'servings': 'servings', 'planning_days': 'days',
              'preparation_minutes': 'maximumMinutes', 'required_ingredients': 'requiredIngredientIds',
              'excluded_ingredients': 'excludedIngredientIds', 'preferred_ingredients': 'preferredIngredientIds',
              'dietary_requirements': 'dietaryRestrictions', 'allergies': 'allergies',
              'allergy_statement': 'allergyStatement'}
    restrictions = {'allergies': 'ALLERGY', 'allergy_statement': 'ALLERGY',
                    'dietary_requirements': 'DIET', 'excluded_ingredients': 'EXCLUSION'}
    mentioned = {item.field for item in parsed.evidence + parsed.unresolved_mentions}
    opened = {restrictions[field] for field in mentioned if field in restrictions}
    for pattern, kind in ((r'\b(?:skip|taknak|without|exclude)\b', 'EXCLUSION'),
                          (r'\b(?:react to|allerg\w*|alah|alergi)\b', 'ALLERGY'),
                          (r'\b(?:halal|vegan|vegetarian|diet)\b', 'DIET')):
        if re.search(pattern, request.text, re.I):
            opened.add(kind)
    if re.search(r'\bpantang\b', request.text, re.I):
        opened.update(('ALLERGY', 'DIET'))
    if allergy_clause:
        opened.add('ALLERGY')
    errors = [f'{item.field}.{item.reason}' for item in parsed.clarifications
              if item.reason != 'MISSING']
    if explicit_codes is not None and not text.strip():
        errors = []
    if explicit_codes is not None and parsed.allergy_statement == 'USER_STATED_NONE':
        errors.append('allergies.CONFLICT')
    for source, target in fields.items():
        value = getattr(parsed, source)
        if source not in mentioned or value is None or value == []:
            continue
        if target.endswith('IngredientIds'):
            if any(name not in names for name in value):
                errors.append(f'{source}.UNKNOWN')
                continue
            value = sorted({names[name] for name in value})
        elif isinstance(value, list):
            if source == 'allergies':
                value = ['peanuts' if item == 'peanut' else item for item in value]
                if not set(value) <= ALLERGEN_CODES:
                    errors.append('allergies.UNKNOWN')
                    continue
            value = sorted(value)
        updated[target] = value
    if parsed.allergy_statement == 'REPORTED' and parsed.allergies:
        updated['allergyStatement'] = 'REPORTED'
    elif parsed.allergy_statement == 'USER_STATED_NONE':
        updated['allergyStatement'], updated['allergies'] = 'USER_STATED_NONE', []
    if explicit_codes is not None:
        updated['allergies'] = explicit_codes
        updated['allergyStatement'] = 'REPORTED'
    # Additions accumulate hard restrictions. Explicit retraction is a separate
    # confirmation operation in Java, never inferred from absent words.
    for field in ('excludedIngredientIds', 'dietaryRestrictions', 'allergies'):
        if field != 'allergies' or parsed.allergy_statement != 'USER_STATED_NONE':
            updated[field] = sorted(set(old[field]) | set(updated[field]))
    if set(updated['requiredIngredientIds']) & set(updated['excludedIngredientIds']):
        errors.append('ingredients.CONFLICT')
    if errors or parsed.outcome == 'INVALID_INPUT' and explicit_codes is None:
        # An unparsed remainder may contain another safety statement. A cue for
        # one kind cannot establish absence of the other kinds.
        if any(code.startswith(('text.', 'ingredients.')) for code in errors):
            opened.update(('ALLERGY', 'DIET', 'EXCLUSION'))
        return ContextProposal(outcome='NEEDS_CLARIFICATION', facts=request.facts,
            changes=[], openRestrictions=sorted(opened), clarifications=sorted(set(errors or ['text.INVALID'])))
    facts = ContextFacts.model_validate(updated)
    after = facts.model_dump(mode='json')
    changes = []
    for field, value in after.items():
        before = old[field]
        if isinstance(value, list):
            value, before = sorted(value), sorted(before)
        if before != value:
            relaxes = field in {'allergies', 'dietaryRestrictions', 'excludedIngredientIds'} and bool(set(before) - set(value))
            changes.append(ContextChange(field=field, before=before, after=value, relaxesRestriction=relaxes))
    recognized = bool(mentioned or explicit_codes is not None)
    outcome = 'PROPOSED' if changes else 'UNCHANGED' if recognized else 'NEEDS_CLARIFICATION'
    return ContextProposal(outcome=outcome, facts=facts, changes=changes,
        openRestrictions=[] if outcome == 'UNCHANGED' else sorted(opened),
        clarifications=[] if changes or recognized else ['text.UNKNOWN'])
