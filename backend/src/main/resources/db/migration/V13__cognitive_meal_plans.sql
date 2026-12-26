-- COG-011/010: versioned, private Cognitive meal plans.
CREATE TABLE meal_plan (
    id uuid PRIMARY KEY, owner_id uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
    version integer NOT NULL CHECK (version >= 0), expires_at timestamptz NOT NULL, selected_draft_id uuid
);
CREATE TABLE meal_plan_draft (
    id uuid PRIMARY KEY, plan_id uuid NOT NULL REFERENCES meal_plan(id) ON DELETE CASCADE,
    base_version integer NOT NULL CHECK (base_version >= 0), snapshot_id uuid NOT NULL, valid_until timestamptz NOT NULL,
    budget numeric(12,2) NOT NULL CHECK (budget > 0), servings integer NOT NULL CHECK (servings BETWEEN 1 AND 20),
    allergies text NOT NULL, diets text NOT NULL,
    first_meal_at timestamptz, store_id uuid, total numeric(12,2),
    CHECK ((store_id IS NULL) = (total IS NULL)),
    UNIQUE (plan_id, id)
);
ALTER TABLE meal_plan ADD FOREIGN KEY (id, selected_draft_id) REFERENCES meal_plan_draft(plan_id, id);
CREATE TABLE meal_plan_entry (
    draft_id uuid NOT NULL REFERENCES meal_plan_draft(id) ON DELETE CASCADE,
    day integer NOT NULL CHECK (day BETWEEN 1 AND 3), recipe_id uuid NOT NULL REFERENCES recipe(id),
    PRIMARY KEY (draft_id, day)
);
CREATE TABLE plan_allocation (
    draft_id uuid NOT NULL REFERENCES meal_plan_draft(id) ON DELETE CASCADE,
    day integer NOT NULL CHECK (day BETWEEN 0 AND 3),
    source_kind text NOT NULL CHECK (source_kind IN ('PANTRY', 'LISTING')), source_id uuid NOT NULL,
    ingredient_id uuid NOT NULL REFERENCES ingredient(id),
    unit text NOT NULL CHECK (unit IN ('G','ML','EACH')), quantity numeric(12,3) NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (draft_id, day, source_kind, source_id, ingredient_id, unit)
);
CREATE INDEX meal_plan_owner_idx ON meal_plan(owner_id, id);
CREATE INDEX meal_plan_expiry_idx ON meal_plan(expires_at);

CREATE TABLE meal_plan_purchase (
    draft_id uuid NOT NULL REFERENCES meal_plan_draft(id) ON DELETE CASCADE,
    listing_id uuid NOT NULL, packages integer NOT NULL CHECK (packages > 0),
    unit_price numeric(12,2) NOT NULL CHECK (unit_price > 0),
    PRIMARY KEY (draft_id, listing_id)
);
CREATE TABLE meal_plan_snapshot (
    id uuid PRIMARY KEY, owner_id uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
    expires_at timestamptz NOT NULL
);
CREATE INDEX meal_plan_snapshot_expiry_idx ON meal_plan_snapshot(expires_at);
CREATE TABLE meal_plan_confirmation (
    plan_id uuid NOT NULL REFERENCES meal_plan(id) ON DELETE CASCADE,
    idempotency_key uuid NOT NULL, draft_id uuid NOT NULL, snapshot_id uuid NOT NULL,
    base_version integer NOT NULL, expires_at timestamptz NOT NULL,
    PRIMARY KEY (plan_id, idempotency_key),
    FOREIGN KEY (plan_id, draft_id) REFERENCES meal_plan_draft(plan_id, id) ON DELETE CASCADE
);
CREATE INDEX meal_plan_confirmation_expiry_idx ON meal_plan_confirmation(expires_at);

-- Reviewed storage facts are distinct from a listing's sale/pickup expiry.
CREATE TABLE cognitive_listing_storage_evidence (
    listing_id uuid PRIMARY KEY REFERENCES listing(id) ON DELETE CASCADE,
    valid_until timestamptz NOT NULL, reviewed_at timestamptz NOT NULL, source text NOT NULL CHECK (length(source) > 0),
    CHECK (valid_until > reviewed_at)
);
