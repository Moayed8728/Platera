-- ADM-002: administrator listing moderation and an append-only audit log of administrator decisions.

-- A listing is shown to customers only while both its merchant (listing.active) and the administrators
-- (moderation_status) allow it. Existing listings stay visible.
ALTER TABLE listing
    ADD COLUMN moderation_status text NOT NULL DEFAULT 'VISIBLE' CHECK (moderation_status IN ('VISIBLE', 'HIDDEN'));

CREATE TABLE admin_audit_event (
    id uuid PRIMARY KEY,
    actor_id uuid NOT NULL REFERENCES app_user(id),
    action text NOT NULL CHECK (action IN ('MERCHANT_APPROVED', 'MERCHANT_REJECTED', 'LISTING_HIDDEN', 'LISTING_SHOWN')),
    subject_type text NOT NULL CHECK (subject_type IN ('MERCHANT', 'LISTING')),
    subject_id uuid NOT NULL,
    reason text NOT NULL CHECK (length(btrim(reason)) BETWEEN 1 AND 500),
    occurred_at timestamptz NOT NULL,
    CHECK ((subject_type = 'MERCHANT') = (action IN ('MERCHANT_APPROVED', 'MERCHANT_REJECTED')))
);
CREATE INDEX admin_audit_event_recent_idx ON admin_audit_event (occurred_at DESC, id DESC);
CREATE INDEX admin_audit_event_subject_idx ON admin_audit_event (subject_type, subject_id);

-- Audit rows are evidence: they can be added but never changed or removed by the application.
CREATE FUNCTION admin_audit_event_is_append_only() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'admin_audit_event is append-only';
END;
$$;
CREATE TRIGGER admin_audit_event_append_only
    BEFORE UPDATE OR DELETE ON admin_audit_event
    FOR EACH ROW EXECUTE FUNCTION admin_audit_event_is_append_only();

-- Decisions made before this migration keep their evidence.
INSERT INTO admin_audit_event (id, actor_id, action, subject_type, subject_id, reason, occurred_at)
SELECT gen_random_uuid(), merchant_decided_by, 'MERCHANT_' || merchant_approval, 'MERCHANT', id,
       merchant_decision_reason, merchant_decided_at
FROM app_user
WHERE merchant_decided_by IS NOT NULL;
