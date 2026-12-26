-- Disposable test schema for transactions prior to the merged V12 reservation.
CREATE TABLE pantry_entry (
    id uuid PRIMARY KEY, owner_id uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
    ingredient_id uuid NOT NULL REFERENCES ingredient(id), quantity numeric(12,3) NOT NULL CHECK (quantity >= 0),
    unit text NOT NULL CHECK (unit IN ('G', 'ML', 'EACH')), expires_at timestamptz,
    last_confirmed_at timestamptz NOT NULL, version integer NOT NULL CHECK (version >= 1),
    UNIQUE (id, owner_id)
);
CREATE TABLE pantry_create_capability (
    id uuid PRIMARY KEY, owner_id uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
    expires_at timestamptz NOT NULL, consumed_key uuid, command text,
    CHECK ((consumed_key IS NULL) = (command IS NULL))
);
CREATE TABLE pantry_consumption_receipt (
    event_id uuid PRIMARY KEY, owner_id uuid NOT NULL, entry_id uuid NOT NULL, idempotency_key uuid NOT NULL,
    expected_version integer NOT NULL, amount numeric(12,3) NOT NULL CHECK (amount > 0),
    result_version integer NOT NULL, remaining_quantity numeric(12,3) NOT NULL CHECK (remaining_quantity >= 0),
    expires_at timestamptz NOT NULL,
    UNIQUE (owner_id, entry_id, idempotency_key),
    FOREIGN KEY (entry_id, owner_id) REFERENCES pantry_entry(id, owner_id) ON DELETE CASCADE
);
