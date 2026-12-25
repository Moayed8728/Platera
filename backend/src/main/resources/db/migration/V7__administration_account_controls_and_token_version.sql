-- ADM-003: audited account enable/disable and immediate rejection of older access tokens.

-- Every access token carries the version it was issued with. A password change or a disable increments it, so all
-- earlier tokens stop working at once and are not revived when the account is enabled again.
ALTER TABLE app_user
    ADD COLUMN token_version bigint NOT NULL DEFAULT 0 CHECK (token_version >= 0);

-- Account decisions join the append-only log. Existing rows and the append-only trigger are unchanged.
ALTER TABLE admin_audit_event
    DROP CONSTRAINT admin_audit_event_action_check,
    DROP CONSTRAINT admin_audit_event_subject_type_check,
    DROP CONSTRAINT admin_audit_event_check,
    ADD CONSTRAINT admin_audit_event_action_matches_subject CHECK (
        (subject_type = 'MERCHANT' AND action IN ('MERCHANT_APPROVED', 'MERCHANT_REJECTED'))
        OR (subject_type = 'LISTING' AND action IN ('LISTING_HIDDEN', 'LISTING_SHOWN'))
        OR (subject_type = 'ACCOUNT' AND action IN ('ACCOUNT_DISABLED', 'ACCOUNT_ENABLED')));
