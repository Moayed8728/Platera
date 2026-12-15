-- ADM-001: credentials and account status for app_user.
-- Accounts without a password hash (for example synthetic seed users) cannot sign in.
ALTER TABLE app_user
    ADD COLUMN password_hash text CHECK (password_hash IS NULL OR length(password_hash) BETWEEN 20 AND 255),
    ADD COLUMN status text NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'DISABLED'));
