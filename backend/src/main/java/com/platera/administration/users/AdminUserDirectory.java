package com.platera.administration.users;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.platera.administration.account.AccountStatus;
import com.platera.administration.account.MerchantApproval;
import com.platera.administration.account.Role;
import com.platera.administration.web.ProblemException;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Read-only account directory for administrators. Rows never carry password hashes or tokens; {@code hasPassword}
 * only says whether the account can sign in with a password.
 */
@Service
public class AdminUserDirectory {
    /** One account in the directory; {@code merchantApproval} only for merchants. */
    @JsonInclude(JsonInclude.Include.NON_NULL)
    public record UserSummary(UUID id, String email, Role role, AccountStatus status, MerchantApproval merchantApproval,
                              Instant createdAt) {}

    /** Directory entry plus the last merchant decision, when there is one. */
    @JsonInclude(JsonInclude.Include.NON_NULL)
    public record UserDetail(UUID id, String email, Role role, AccountStatus status, MerchantApproval merchantApproval,
                             Instant createdAt, boolean hasPassword, String merchantDecisionReason,
                             Instant merchantDecidedAt) {}

    public record UserPage(List<UserSummary> items, int page, int size, long total) {}

    static final int MAX_QUERY_LENGTH = 254;

    private static final String COLUMNS = """
            SELECT id, email, role, status, merchant_approval, created_at, password_hash IS NOT NULL AS has_password,
                   merchant_decision_reason, merchant_decided_at
            FROM app_user
            """;

    private final JdbcClient jdbc;

    public AdminUserDirectory(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    /**
     * Newest accounts first. {@code query} matches part of the email, case-insensitively; every filter is optional.
     */
    @Transactional(readOnly = true)
    public UserPage list(Role role, AccountStatus status, String query, int page, int size) {
        var conditions = new ArrayList<String>();
        var params = new java.util.HashMap<String, Object>();
        if (role != null) {
            conditions.add("role = :role");
            params.put("role", role.name());
        }
        if (status != null) {
            conditions.add("status = :status");
            params.put("status", status.name());
        }
        var search = query == null ? "" : query.strip().toLowerCase(Locale.ROOT);
        if (search.length() > MAX_QUERY_LENGTH || search.indexOf('\0') >= 0) {
            throw new ProblemException(HttpStatus.BAD_REQUEST, "VALIDATION_FAILED", "One or more parameters are invalid.");
        }
        if (!search.isEmpty()) {
            conditions.add("email LIKE :pattern ESCAPE '\\'");
            params.put("pattern", "%" + escapeLike(search) + "%");
        }
        var where = conditions.isEmpty() ? "" : " WHERE " + String.join(" AND ", conditions);

        var items = jdbc.sql(COLUMNS + where + " ORDER BY created_at DESC, id LIMIT :size OFFSET :offset")
                .params(params)
                .param("size", size)
                .param("offset", (long) page * size)
                .query(AdminUserDirectory::summary)
                .list();
        long total = jdbc.sql("SELECT count(*) FROM app_user" + where).params(params).query(Long.class).single();
        return new UserPage(items, page, size, total);
    }

    @Transactional(readOnly = true)
    public UserDetail detail(UUID userId) {
        return jdbc.sql(COLUMNS + " WHERE id = :id")
                .param("id", userId)
                .query(AdminUserDirectory::detail)
                .optional()
                .orElseThrow(() -> new ProblemException(HttpStatus.NOT_FOUND, "USER_NOT_FOUND", "No such account."));
    }

    static String escapeLike(String text) {
        return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_");
    }

    private static UserSummary summary(ResultSet row, int index) throws SQLException {
        var role = Role.valueOf(row.getString("role"));
        return new UserSummary(row.getObject("id", UUID.class), row.getString("email"), role,
                AccountStatus.valueOf(row.getString("status")), approval(role, row.getString("merchant_approval")),
                row.getObject("created_at", OffsetDateTime.class).toInstant());
    }

    private static UserDetail detail(ResultSet row, int index) throws SQLException {
        var summary = summary(row, index);
        var decidedAt = row.getObject("merchant_decided_at", OffsetDateTime.class);
        return new UserDetail(summary.id(), summary.email(), summary.role(), summary.status(),
                summary.merchantApproval(), summary.createdAt(), row.getBoolean("has_password"),
                row.getString("merchant_decision_reason"), decidedAt == null ? null : decidedAt.toInstant());
    }

    /** Same rule as {@code UserAccount#getMerchantApproval}: only merchants have one, and NULL reads as PENDING. */
    private static MerchantApproval approval(Role role, String stored) {
        if (role != Role.MERCHANT) {
            return null;
        }
        return stored == null ? MerchantApproval.PENDING : MerchantApproval.valueOf(stored);
    }
}
