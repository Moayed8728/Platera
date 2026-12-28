-- Isolated phase6 development acceptance only. Never apply to a shared/live DB.
-- The built-in Example Pantry has a complete synthetic recipe but no pickup slot.
-- Supply that missing authoritative fact; do not alter allergens, stock or orders.
INSERT INTO pickup_slot(id,store_id,starts_at,ends_at,capacity)
VALUES ('76000000-0000-4000-8000-000000000006',
        '20000000-0000-4000-8000-000000000001',
        now() + interval '1 day', now() + interval '25 hours', 20)
ON CONFLICT (id) DO NOTHING;
