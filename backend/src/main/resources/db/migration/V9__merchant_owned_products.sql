-- Allocated in docs/DATABASE.md; accepted ownership semantics in docs/contracts/COMMERCE.md.
-- Existing shared catalog products remain unowned and read-only to merchant writers.
ALTER TABLE product ADD COLUMN merchant_id uuid REFERENCES app_user(id);

CREATE INDEX product_merchant_idx ON product (merchant_id) WHERE merchant_id IS NOT NULL;
