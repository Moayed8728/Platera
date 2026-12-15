package com.platera.administration.report;

import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Minimal administrator reporting: counts only, no personal data. Order figures arrive with the order module
 * (MKT-002/INT-001) through {@code /api/v1/admin/statistics}.
 */
@Service
public class AdminOverviewService {
    public record Overview(long customers, long merchantsApproved, long merchantsPending, long merchantsRejected,
                           long admins, long disabledAccounts, long listingsVisible, long listingsHidden) {}

    private final JdbcClient jdbc;

    public AdminOverviewService(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(readOnly = true)
    public Overview overview() {
        return jdbc.sql("""
                SELECT
                    (SELECT count(*) FROM app_user WHERE role = 'CUSTOMER') AS customers,
                    (SELECT count(*) FROM app_user WHERE role = 'MERCHANT' AND merchant_approval = 'APPROVED')
                        AS merchants_approved,
                    (SELECT count(*) FROM app_user WHERE role = 'MERCHANT'
                        AND (merchant_approval = 'PENDING' OR merchant_approval IS NULL)) AS merchants_pending,
                    (SELECT count(*) FROM app_user WHERE role = 'MERCHANT' AND merchant_approval = 'REJECTED')
                        AS merchants_rejected,
                    (SELECT count(*) FROM app_user WHERE role = 'ADMIN') AS admins,
                    (SELECT count(*) FROM app_user WHERE status = 'DISABLED') AS disabled_accounts,
                    (SELECT count(*) FROM listing WHERE moderation_status = 'VISIBLE') AS listings_visible,
                    (SELECT count(*) FROM listing WHERE moderation_status = 'HIDDEN') AS listings_hidden
                """)
                .query((row, index) -> new Overview(row.getLong("customers"), row.getLong("merchants_approved"),
                        row.getLong("merchants_pending"), row.getLong("merchants_rejected"), row.getLong("admins"),
                        row.getLong("disabled_accounts"), row.getLong("listings_visible"),
                        row.getLong("listings_hidden")))
                .single();
    }
}
