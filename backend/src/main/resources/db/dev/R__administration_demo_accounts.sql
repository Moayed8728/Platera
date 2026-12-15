-- Development-only demo accounts for every role (loaded with the dev profile only, never in production).
-- Shared password for all of them: platera-demo-2026  (synthetic, documented in docs/modules/administration.md).
-- The two approved merchants own the synthetic stores from R__synthetic_johor_bahru_catalog.sql and
-- R__zz_merchant_catalog_fixtures.sql (same ids and emails; this script runs first, so their inserts are skipped).
-- The other demo accounts use ids 10000000-...-0101 and up so they never collide with catalog fixtures.
-- Existing passwords are kept, so a developer who changed one locally does not lose it on the next run.
INSERT INTO app_user (id, email, role, password_hash, merchant_approval, created_at) VALUES
    ('10000000-0000-4000-8000-000000000001', 'merchant@example.invalid', 'MERCHANT',
     '{bcrypt}$2a$10$DQt5Wz4TtQUCosKOI47fFOW1CuLjfRZyjKHSNK6VcFCJlYO/c73W2', 'APPROVED', '2026-12-01T00:00:00Z'),
    ('10000000-0000-4000-8000-000000000002', 'market@example.invalid', 'MERCHANT',
     '{bcrypt}$2a$10$DQt5Wz4TtQUCosKOI47fFOW1CuLjfRZyjKHSNK6VcFCJlYO/c73W2', 'APPROVED', '2026-12-01T00:00:00Z'),
    ('10000000-0000-4000-8000-000000000101', 'customer@example.invalid', 'CUSTOMER',
     '{bcrypt}$2a$10$DQt5Wz4TtQUCosKOI47fFOW1CuLjfRZyjKHSNK6VcFCJlYO/c73W2', NULL, '2026-12-01T00:00:00Z'),
    ('10000000-0000-4000-8000-000000000102', 'pending.merchant@example.invalid', 'MERCHANT',
     '{bcrypt}$2a$10$DQt5Wz4TtQUCosKOI47fFOW1CuLjfRZyjKHSNK6VcFCJlYO/c73W2', 'PENDING', '2026-12-02T00:00:00Z'),
    ('10000000-0000-4000-8000-000000000103', 'admin@example.invalid', 'ADMIN',
     '{bcrypt}$2a$10$DQt5Wz4TtQUCosKOI47fFOW1CuLjfRZyjKHSNK6VcFCJlYO/c73W2', NULL, '2026-12-01T00:00:00Z')
ON CONFLICT (id) DO UPDATE SET password_hash = EXCLUDED.password_hash WHERE app_user.password_hash IS NULL;
