-- Disposable schema for testing plan transactions before V13 allocation merges.
CREATE TABLE meal_plan (
    id uuid PRIMARY KEY, owner_id uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
    version integer NOT NULL CHECK (version >= 0), expires_at timestamptz NOT NULL, selected_draft_id uuid
);
CREATE TABLE meal_plan_draft (
    id uuid PRIMARY KEY, plan_id uuid NOT NULL REFERENCES meal_plan(id) ON DELETE CASCADE,
    base_version integer NOT NULL CHECK (base_version >= 0), snapshot_id uuid NOT NULL, valid_until timestamptz NOT NULL,
    budget numeric(12,2) NOT NULL CHECK (budget > 0), servings integer NOT NULL CHECK (servings BETWEEN 1 AND 20),
    allergies text NOT NULL, diets text NOT NULL,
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
