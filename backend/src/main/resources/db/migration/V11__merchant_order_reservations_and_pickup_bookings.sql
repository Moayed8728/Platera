-- MER-002: Merchant reservation records for Marketplace orders (V10) and stock history.
-- Allocated to Garrah after Qaid's V10 in the CORE-005 migration ledger. Additive only.

-- One stock reservation per order and listing. RESERVED holds packages in inventory.reserved; RELEASED returned
-- them on cancellation; COLLECTED consumed them from on_hand. A settled row never changes again.
CREATE TABLE stock_reservation (
    order_id uuid NOT NULL REFERENCES marketplace_order(id),
    listing_id uuid NOT NULL REFERENCES listing(id),
    packages integer NOT NULL CHECK (packages > 0),
    status text NOT NULL CHECK (status IN ('RESERVED', 'RELEASED', 'COLLECTED')),
    reserved_at timestamptz NOT NULL,
    settled_at timestamptz,
    PRIMARY KEY (order_id, listing_id),
    CHECK ((status = 'RESERVED') = (settled_at IS NULL))
);
CREATE INDEX stock_reservation_listing_idx ON stock_reservation (listing_id, status);

-- One pickup booking per order. BOOKED and COLLECTED count in pickup_slot.reserved (collection keeps the slot's
-- cumulative booking); RELEASED gave the place back on cancellation.
CREATE TABLE pickup_booking (
    order_id uuid PRIMARY KEY REFERENCES marketplace_order(id),
    pickup_slot_id uuid NOT NULL REFERENCES pickup_slot(id),
    status text NOT NULL CHECK (status IN ('BOOKED', 'RELEASED', 'COLLECTED')),
    booked_at timestamptz NOT NULL,
    settled_at timestamptz,
    CHECK ((status = 'BOOKED') = (settled_at IS NULL))
);
CREATE INDEX pickup_booking_slot_idx ON pickup_booking (pickup_slot_id, status);

-- Append-only history of merchant stock counts: initial stock at listing creation and later recounts.
-- Order movements are recorded in stock_reservation.
CREATE TABLE inventory_adjustment (
    id uuid PRIMARY KEY,
    listing_id uuid NOT NULL REFERENCES listing(id),
    actor_id uuid NOT NULL REFERENCES app_user(id),
    kind text NOT NULL CHECK (kind IN ('INITIAL', 'RECOUNT')),
    previous_on_hand integer CHECK (previous_on_hand >= 0),
    on_hand integer NOT NULL CHECK (on_hand >= 0),
    reserved integer NOT NULL CHECK (reserved >= 0 AND reserved <= on_hand),
    occurred_at timestamptz NOT NULL,
    CHECK ((kind = 'INITIAL') = (previous_on_hand IS NULL))
);
CREATE INDEX inventory_adjustment_listing_idx ON inventory_adjustment (listing_id, occurred_at DESC, id);
