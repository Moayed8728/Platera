CREATE TABLE app_user (
    id uuid PRIMARY KEY,
    email text NOT NULL UNIQUE CHECK (email = lower(btrim(email)) AND length(email) BETWEEN 3 AND 254),
    role text NOT NULL CHECK (role IN ('CUSTOMER', 'MERCHANT', 'ADMIN')),
    created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE store (
    id uuid PRIMARY KEY,
    merchant_id uuid NOT NULL REFERENCES app_user(id),
    name text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 120),
    city text NOT NULL CHECK (length(btrim(city)) BETWEEN 1 AND 100)
);
CREATE INDEX store_merchant_idx ON store (merchant_id);

CREATE TABLE ingredient (
    id uuid PRIMARY KEY,
    canonical_name text NOT NULL UNIQUE CHECK (canonical_name = lower(btrim(canonical_name)) AND canonical_name <> '')
);

CREATE TABLE product (
    id uuid PRIMARY KEY,
    ingredient_id uuid REFERENCES ingredient(id),
    name text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 160),
    package_quantity numeric(12,3) NOT NULL CHECK (package_quantity > 0),
    package_unit text NOT NULL CHECK (package_unit IN ('G', 'ML', 'EACH')),
    CHECK (package_unit <> 'EACH' OR package_quantity = trunc(package_quantity))
);
CREATE INDEX product_ingredient_idx ON product (ingredient_id);

CREATE TABLE listing (
    id uuid PRIMARY KEY,
    store_id uuid NOT NULL REFERENCES store(id),
    product_id uuid NOT NULL REFERENCES product(id),
    original_price numeric(12,2) NOT NULL CHECK (original_price > 0),
    discounted_price numeric(12,2) NOT NULL CHECK (discounted_price > 0 AND discounted_price < original_price),
    expires_at timestamptz NOT NULL,
    active boolean NOT NULL DEFAULT false,
    UNIQUE (store_id, product_id, expires_at)
);
CREATE INDEX listing_store_active_expiry_idx ON listing (store_id, expires_at) WHERE active;
CREATE INDEX listing_product_idx ON listing (product_id);

CREATE TABLE inventory (
    listing_id uuid PRIMARY KEY REFERENCES listing(id),
    on_hand integer NOT NULL CHECK (on_hand >= 0),
    reserved integer NOT NULL DEFAULT 0 CHECK (reserved >= 0 AND reserved <= on_hand)
);

CREATE TABLE recipe (
    id uuid PRIMARY KEY,
    name text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 160),
    base_servings integer NOT NULL CHECK (base_servings > 0),
    preparation_minutes integer NOT NULL CHECK (preparation_minutes > 0),
    provenance text NOT NULL CHECK (length(btrim(provenance)) > 0)
);

CREATE TABLE recipe_ingredient (
    recipe_id uuid NOT NULL REFERENCES recipe(id),
    ingredient_id uuid NOT NULL REFERENCES ingredient(id),
    quantity numeric(12,3) NOT NULL CHECK (quantity > 0),
    unit text NOT NULL CHECK (unit IN ('G', 'ML', 'EACH')),
    PRIMARY KEY (recipe_id, ingredient_id)
);
CREATE INDEX recipe_ingredient_reverse_idx ON recipe_ingredient (ingredient_id, recipe_id);
