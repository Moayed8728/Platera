-- Merchant onboarding: self-registered merchants start PENDING until an administrator decides.
-- Only merchant accounts carry an approval state. Existing merchants (synthetic seed data) are approved.
ALTER TABLE app_user
    ADD COLUMN merchant_approval text CHECK (merchant_approval IN ('PENDING', 'APPROVED', 'REJECTED')),
    ADD COLUMN merchant_decision_reason text CHECK (length(btrim(merchant_decision_reason)) BETWEEN 1 AND 500),
    ADD COLUMN merchant_decided_at timestamptz,
    ADD COLUMN merchant_decided_by uuid REFERENCES app_user(id),
    ADD CONSTRAINT app_user_merchant_approval_role CHECK (merchant_approval IS NULL OR role = 'MERCHANT'),
    ADD CONSTRAINT app_user_merchant_decision_complete CHECK (
        (merchant_decided_at IS NULL) = (merchant_decided_by IS NULL)
        AND (merchant_decided_at IS NULL) = (merchant_decision_reason IS NULL));

UPDATE app_user SET merchant_approval = 'APPROVED' WHERE role = 'MERCHANT';

CREATE INDEX app_user_pending_merchant_idx ON app_user (created_at, id) WHERE merchant_approval = 'PENDING';
