-- COG-012: consent generations, preference weights and idempotent feedback.
CREATE TABLE adaptation_consent (
    owner_id uuid PRIMARY KEY REFERENCES app_user(id) ON DELETE CASCADE,
    enabled boolean NOT NULL DEFAULT false, version integer NOT NULL DEFAULT 0 CHECK (version >= 0),
    learning_revision bigint NOT NULL DEFAULT 0 CHECK (learning_revision >= 0),
    updated_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE adaptive_preference_state (
    owner_id uuid NOT NULL REFERENCES adaptation_consent(owner_id) ON DELETE CASCADE,
    ingredient_id uuid NOT NULL REFERENCES ingredient(id),
    weight integer NOT NULL CHECK (weight BETWEEN -5 AND 5), PRIMARY KEY (owner_id, ingredient_id)
);
CREATE TABLE feedback_event (
    owner_id uuid NOT NULL REFERENCES adaptation_consent(owner_id) ON DELETE CASCADE,
    idempotency_key uuid NOT NULL, recommendation_id uuid NOT NULL, recommendation_version integer NOT NULL,
    kind text NOT NULL CHECK (kind IN ('ACCEPT', 'REJECT', 'CORRECT')), correction uuid REFERENCES ingredient(id),
    replay_until timestamptz NOT NULL, expires_at timestamptz NOT NULL,
    PRIMARY KEY (owner_id, idempotency_key), CHECK ((kind = 'CORRECT') = (correction IS NOT NULL))
);
CREATE INDEX feedback_event_expiry_idx ON feedback_event(expires_at);
