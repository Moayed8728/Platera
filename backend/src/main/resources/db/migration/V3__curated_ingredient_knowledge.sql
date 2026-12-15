CREATE TABLE ingredient_alias (
    alias text PRIMARY KEY CHECK (alias = lower(btrim(alias)) AND length(alias) BETWEEN 1 AND 100),
    ingredient_id uuid NOT NULL REFERENCES ingredient(id)
);
CREATE INDEX ingredient_alias_ingredient_idx ON ingredient_alias (ingredient_id);

CREATE TABLE ingredient_substitution (
    ingredient_id uuid NOT NULL REFERENCES ingredient(id),
    replacement_id uuid NOT NULL REFERENCES ingredient(id),
    unit text NOT NULL CHECK (unit IN ('G', 'ML', 'EACH')),
    ratio numeric(8,4) NOT NULL CHECK (ratio > 0),
    condition text NOT NULL CHECK (length(btrim(condition)) BETWEEN 1 AND 500),
    rationale text NOT NULL CHECK (length(btrim(rationale)) BETWEEN 1 AND 500),
    PRIMARY KEY (ingredient_id, replacement_id),
    CHECK (ingredient_id <> replacement_id)
);
