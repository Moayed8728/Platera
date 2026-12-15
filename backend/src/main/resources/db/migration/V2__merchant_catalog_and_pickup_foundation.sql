ALTER TABLE store
    ADD COLUMN active boolean NOT NULL DEFAULT true,
    ADD COLUMN description text CHECK (length(btrim(description)) BETWEEN 1 AND 500),
    ADD COLUMN pickup_instructions text CHECK (length(btrim(pickup_instructions)) BETWEEN 1 AND 500);

ALTER TABLE product
    ADD COLUMN active boolean NOT NULL DEFAULT true,
    ADD COLUMN description text CHECK (length(btrim(description)) BETWEEN 1 AND 500),
    ADD COLUMN category text CHECK (length(btrim(category)) BETWEEN 1 AND 80);

CREATE TABLE pickup_slot (
    id uuid PRIMARY KEY,
    store_id uuid NOT NULL REFERENCES store(id),
    starts_at timestamptz NOT NULL,
    ends_at timestamptz NOT NULL CHECK (ends_at > starts_at),
    capacity integer NOT NULL CHECK (capacity > 0),
    reserved integer NOT NULL DEFAULT 0 CHECK (reserved BETWEEN 0 AND capacity),
    UNIQUE (store_id, starts_at, ends_at)
);
CREATE INDEX pickup_slot_store_start_idx ON pickup_slot (store_id, starts_at, id);
