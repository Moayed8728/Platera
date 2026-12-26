-- A customer's confirmation of one curated swap in one recipe of one plan draft.
-- unit, ratio and condition are the exact rule they confirmed. A changed or withdrawn rule no longer matches it, so
-- the confirmation is never reused for a different rule. There is deliberately no foreign key to the rule.
CREATE TABLE meal_plan_substitution_consent (
    draft_id uuid NOT NULL REFERENCES meal_plan_draft(id) ON DELETE CASCADE,
    recipe_id uuid NOT NULL REFERENCES recipe(id),
    ingredient_id uuid NOT NULL REFERENCES ingredient(id),
    replacement_id uuid NOT NULL REFERENCES ingredient(id),
    unit text NOT NULL CHECK (unit IN ('G', 'ML', 'EACH')),
    ratio numeric(8,4) NOT NULL CHECK (ratio > 0),
    condition text NOT NULL CHECK (length(btrim(condition)) BETWEEN 1 AND 500),
    PRIMARY KEY (draft_id, recipe_id, ingredient_id),
    CHECK (ingredient_id <> replacement_id)
);
