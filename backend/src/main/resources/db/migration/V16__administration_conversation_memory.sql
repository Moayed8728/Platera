-- Conversation memory (ADR 0006): opt-in, at most three short conversations for each customer.
-- Typed facts only. No column can hold a message, free text or open JSON.
CREATE DOMAIN remembered_ingredients AS uuid[] NOT NULL DEFAULT '{}'
    CHECK (cardinality(VALUE) <= 100 AND array_position(VALUE, NULL) IS NULL);
CREATE DOMAIN remembered_diets AS text[] NOT NULL DEFAULT '{}'
    CHECK (cardinality(VALUE) <= 3 AND VALUE <@ ARRAY['vegan', 'vegetarian', 'halal']);
CREATE DOMAIN remembered_allergies AS text[] NOT NULL DEFAULT '{}'
    CHECK (cardinality(VALUE) <= 14 AND VALUE <@ ARRAY['celery', 'cereals-containing-gluten', 'crustaceans', 'eggs',
        'fish', 'lupin', 'milk', 'molluscs', 'mustard', 'peanuts', 'sesame', 'soy', 'sulphites', 'tree-nuts']);
CREATE DOMAIN restriction_kinds AS text[] NOT NULL DEFAULT '{}'
    CHECK (cardinality(VALUE) <= 3 AND VALUE <@ ARRAY['ALLERGY', 'DIET', 'EXCLUSION']);

CREATE TABLE conversation_memory_setting (
    owner_id uuid PRIMARY KEY REFERENCES app_user(id) ON DELETE CASCADE,
    enabled boolean NOT NULL DEFAULT false,
    version integer NOT NULL DEFAULT 0 CHECK (version >= 0),
    updated_at timestamptz NOT NULL
);

CREATE TABLE conversation (
    id uuid PRIMARY KEY,
    owner_id uuid NOT NULL REFERENCES conversation_memory_setting(owner_id) ON DELETE CASCADE,
    -- The unique place makes the limit of three hold even if two requests arrive together.
    place smallint NOT NULL CHECK (place BETWEEN 1 AND 3),
    consent_version integer NOT NULL CHECK (consent_version > 0),
    -- revision grows with every message and confirmation, facts_revision only when the confirmed facts change.
    revision integer NOT NULL DEFAULT 0,
    facts_revision integer NOT NULL DEFAULT 0 CHECK (facts_revision BETWEEN 0 AND revision),
    -- A message is being read, or could not be read or understood: it may hold a restriction, so no search.
    unread boolean NOT NULL DEFAULT false,
    open_restrictions restriction_kinds,
    budget numeric(12, 2) CHECK (budget >= 0),
    servings smallint CHECK (servings BETWEEN 1 AND 100),
    days smallint CHECK (days BETWEEN 1 AND 3),
    maximum_minutes smallint CHECK (maximum_minutes BETWEEN 1 AND 1440),
    required_ingredient_ids remembered_ingredients,
    excluded_ingredient_ids remembered_ingredients,
    preferred_ingredient_ids remembered_ingredients,
    diets remembered_diets,
    allergy_statement text NOT NULL DEFAULT 'UNPROVIDED'
        CHECK (allergy_statement IN ('UNPROVIDED', 'USER_STATED_NONE', 'REPORTED')),
    allergies remembered_allergies,
    created_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL,
    UNIQUE (owner_id, place),
    CHECK ((allergy_statement = 'REPORTED') = (cardinality(allergies) > 0)),
    CHECK (expires_at > created_at AND expires_at <= created_at + interval '2 hours')
);
CREATE INDEX conversation_expiry_idx ON conversation(expires_at);

-- The primary key allows one open proposal for each conversation.
CREATE TABLE conversation_proposal (
    conversation_id uuid PRIMARY KEY REFERENCES conversation(id) ON DELETE CASCADE,
    id uuid NOT NULL UNIQUE,
    base_revision integer NOT NULL CHECK (base_revision >= 0),
    -- The open questions that confirming this proposal answers, and whether it gives up an older one.
    answers restriction_kinds,
    drops_open boolean NOT NULL DEFAULT false,
    budget numeric(12, 2) CHECK (budget >= 0),
    servings smallint CHECK (servings BETWEEN 1 AND 100),
    days smallint CHECK (days BETWEEN 1 AND 3),
    maximum_minutes smallint CHECK (maximum_minutes BETWEEN 1 AND 1440),
    required_ingredient_ids remembered_ingredients,
    excluded_ingredient_ids remembered_ingredients,
    preferred_ingredient_ids remembered_ingredients,
    diets remembered_diets,
    allergy_statement text NOT NULL
        CHECK (allergy_statement IN ('UNPROVIDED', 'USER_STATED_NONE', 'REPORTED')),
    allergies remembered_allergies,
    expires_at timestamptz NOT NULL,
    CHECK ((allergy_statement = 'REPORTED') = (cardinality(allergies) > 0))
);
CREATE INDEX conversation_proposal_expiry_idx ON conversation_proposal(expires_at);

-- Used idempotency keys. No facts and no checksum, because short messages can be guessed from a checksum.
-- There is deliberately no foreign key to the conversation: the key outlives it, so a late retry of "create" cannot
-- bring a deleted conversation back.
CREATE TABLE conversation_used_key (
    owner_id uuid NOT NULL REFERENCES conversation_memory_setting(owner_id) ON DELETE CASCADE,
    idempotency_key uuid NOT NULL,
    operation text NOT NULL CHECK (operation IN ('CREATE', 'CONFIRM', 'DROP')),
    conversation_id uuid NOT NULL,
    proposal_id uuid,
    result_revision integer NOT NULL CHECK (result_revision >= 0),
    expires_at timestamptz NOT NULL,
    PRIMARY KEY (owner_id, idempotency_key),
    CHECK ((operation = 'CONFIRM') = (proposal_id IS NOT NULL))
);
CREATE INDEX conversation_used_key_expiry_idx ON conversation_used_key(expires_at);
