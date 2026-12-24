CREATE TABLE marketplace_cart (
    id uuid PRIMARY KEY,
    customer_id uuid NOT NULL UNIQUE REFERENCES app_user(id),
    store_id uuid REFERENCES store(id),
    revision uuid NOT NULL UNIQUE,
    created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE marketplace_cart_line (
    cart_id uuid NOT NULL REFERENCES marketplace_cart(id) ON DELETE CASCADE,
    listing_id uuid NOT NULL REFERENCES listing(id),
    packages integer NOT NULL CHECK (packages BETWEEN 1 AND 2147483647),
    product_id uuid NOT NULL,
    ingredient_id uuid,
    product_name text NOT NULL CHECK (length(btrim(product_name)) BETWEEN 1 AND 160),
    package_quantity numeric(12,3) NOT NULL CHECK (package_quantity > 0),
    package_unit text NOT NULL CHECK (package_unit IN ('G', 'ML', 'EACH')),
    original_price numeric(12,2) NOT NULL CHECK (original_price > 0),
    unit_price numeric(12,2) NOT NULL CHECK (unit_price > 0 AND unit_price <= original_price),
    PRIMARY KEY (cart_id, listing_id),
    CHECK (package_unit <> 'EACH' OR package_quantity = trunc(package_quantity))
);
CREATE INDEX marketplace_cart_line_listing_idx ON marketplace_cart_line (listing_id, cart_id);

CREATE TABLE checkout_intent (
    id uuid PRIMARY KEY,
    cart_id uuid NOT NULL REFERENCES marketplace_cart(id),
    customer_id uuid NOT NULL REFERENCES app_user(id),
    cart_revision uuid NOT NULL,
    store_id uuid NOT NULL REFERENCES store(id),
    total numeric(12,2) NOT NULL CHECK (total > 0),
    created_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL CHECK (expires_at > created_at),
    UNIQUE (id, customer_id)
);
CREATE INDEX checkout_intent_customer_created_idx ON checkout_intent (customer_id, created_at DESC, id);

CREATE TABLE checkout_intent_line (
    intent_id uuid NOT NULL REFERENCES checkout_intent(id) ON DELETE CASCADE,
    listing_id uuid NOT NULL,
    product_id uuid NOT NULL,
    ingredient_id uuid,
    product_name text NOT NULL CHECK (length(btrim(product_name)) BETWEEN 1 AND 160),
    package_quantity numeric(12,3) NOT NULL CHECK (package_quantity > 0),
    package_unit text NOT NULL CHECK (package_unit IN ('G', 'ML', 'EACH')),
    packages integer NOT NULL CHECK (packages BETWEEN 1 AND 2147483647),
    original_price numeric(12,2) NOT NULL CHECK (original_price > 0),
    unit_price numeric(12,2) NOT NULL CHECK (unit_price > 0 AND unit_price <= original_price),
    PRIMARY KEY (intent_id, listing_id),
    CHECK (package_unit <> 'EACH' OR package_quantity = trunc(package_quantity))
);

CREATE TABLE marketplace_order (
    id uuid PRIMARY KEY,
    customer_id uuid NOT NULL REFERENCES app_user(id),
    store_id uuid NOT NULL REFERENCES store(id),
    pickup_slot_id uuid NOT NULL REFERENCES pickup_slot(id),
    checkout_intent_id uuid NOT NULL UNIQUE REFERENCES checkout_intent(id),
    status text NOT NULL CHECK (status IN ('PLACED', 'READY_FOR_PICKUP', 'COLLECTED', 'CANCELLED')),
    total numeric(12,2) NOT NULL CHECK (total > 0),
    created_at timestamptz NOT NULL
);
CREATE INDEX marketplace_order_customer_created_idx ON marketplace_order (customer_id, created_at DESC, id);
CREATE INDEX marketplace_order_store_created_idx ON marketplace_order (store_id, created_at DESC, id);

CREATE TABLE marketplace_order_line (
    order_id uuid NOT NULL REFERENCES marketplace_order(id) ON DELETE CASCADE,
    listing_id uuid NOT NULL,
    product_id uuid NOT NULL,
    ingredient_id uuid,
    product_name text NOT NULL CHECK (length(btrim(product_name)) BETWEEN 1 AND 160),
    package_quantity numeric(12,3) NOT NULL CHECK (package_quantity > 0),
    package_unit text NOT NULL CHECK (package_unit IN ('G', 'ML', 'EACH')),
    packages integer NOT NULL CHECK (packages BETWEEN 1 AND 2147483647),
    original_price numeric(12,2) NOT NULL CHECK (original_price > 0),
    unit_price numeric(12,2) NOT NULL CHECK (unit_price > 0 AND unit_price <= original_price),
    PRIMARY KEY (order_id, listing_id),
    CHECK (package_unit <> 'EACH' OR package_quantity = trunc(package_quantity))
);

CREATE TABLE checkout_receipt (
    customer_id uuid NOT NULL REFERENCES app_user(id),
    operation text NOT NULL CHECK (operation = 'CHECKOUT'),
    idempotency_key uuid NOT NULL,
    request_fingerprint text NOT NULL CHECK (length(request_fingerprint) = 64),
    order_id uuid NOT NULL UNIQUE REFERENCES marketplace_order(id),
    created_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL CHECK (expires_at > created_at),
    PRIMARY KEY (customer_id, operation, idempotency_key)
);
CREATE INDEX checkout_receipt_expiry_idx ON checkout_receipt (expires_at);
