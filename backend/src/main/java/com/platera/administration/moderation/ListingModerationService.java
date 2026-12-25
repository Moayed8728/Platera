package com.platera.administration.moderation;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.platera.administration.audit.AuditLog;
import com.platera.administration.audit.AuditLog.Action;
import com.platera.administration.audit.AuditLog.SubjectType;
import com.platera.administration.auth.AuthenticatedUser;
import com.platera.administration.web.ProblemException;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Clock;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Administrator moderation of listings. Merchant data (store, product, price, stock) is read here but owned by the
 * Merchant module; administration writes only {@code listing.moderation_status} and the audit log. The catalog shows a
 * listing only while it is {@code VISIBLE} here and active in Merchant.
 */
@Service
public class ListingModerationService {
    public enum Moderation { VISIBLE, HIDDEN }

    /** Contract schema ModerationChange. The reason is kept in the audit log. */
    public record ModerationChange(
            @NotNull Moderation status,
            @NotBlank @Size(max = 500) @Pattern(regexp = AuditLog.STORABLE_REASON) String reason) {
        public ModerationChange {
            reason = reason == null ? null : reason.strip();
        }
    }

    /** Contract schema Decision. */
    public record Decision(UUID subjectId, Instant updatedAt, String status) {}

    @JsonInclude(JsonInclude.Include.NON_NULL)
    public record ListingSummary(UUID id, String productName, UUID storeId, String storeName, String merchantEmail,
                                 String discountedPrice, Instant expiresAt, boolean merchantActive,
                                 Moderation moderation) {}

    public record ListingPage(List<ListingSummary> items, int page, int size, long total) {}

    private static final String LISTINGS = """
            SELECT l.id, p.name AS product_name, s.id AS store_id, s.name AS store_name, owner.email AS merchant_email,
                   l.discounted_price, l.expires_at, l.active, l.moderation_status
            FROM listing l
            JOIN store s ON s.id = l.store_id
            JOIN product p ON p.id = l.product_id
            JOIN app_user owner ON owner.id = s.merchant_id
            """;

    private final JdbcClient jdbc;
    private final AuditLog audit;
    private final Clock clock;

    @Autowired
    public ListingModerationService(JdbcClient jdbc, AuditLog audit) {
        this(jdbc, audit, Clock.systemUTC());
    }

    ListingModerationService(JdbcClient jdbc, AuditLog audit, Clock clock) {
        this.jdbc = jdbc;
        this.audit = audit;
        this.clock = clock;
    }

    /** Listings in the given moderation state, or all when {@code moderation} is null; soonest expiry first. */
    @Transactional(readOnly = true)
    public ListingPage list(Moderation moderation, int page, int size) {
        String filter = moderation == null ? "" : " WHERE l.moderation_status = :moderation";
        var query = jdbc.sql(LISTINGS + filter + " ORDER BY l.expires_at, l.id LIMIT :size OFFSET :offset")
                .param("size", size)
                .param("offset", (long) page * size);
        var count = jdbc.sql("SELECT count(*) FROM listing l" + filter);
        if (moderation != null) {
            query = query.param("moderation", moderation.name());
            count = count.param("moderation", moderation.name());
        }
        return new ListingPage(query.query(ListingModerationService::map).list(), page, size,
                count.query(Long.class).single());
    }

    @Transactional
    public Decision moderate(UUID listingId, ModerationChange change, AuthenticatedUser admin) {
        var current = jdbc.sql("SELECT moderation_status FROM listing WHERE id = :id FOR UPDATE")
                .param("id", listingId)
                .query(String.class)
                .optional()
                .map(Moderation::valueOf)
                .orElseThrow(() -> new ProblemException(
                        HttpStatus.NOT_FOUND, "LISTING_NOT_FOUND", "No listing has this id."));
        if (current == change.status()) {
            throw new ProblemException(HttpStatus.CONFLICT, "MODERATION_UNCHANGED",
                    "This listing is already " + current.name().toLowerCase() + ".");
        }
        jdbc.sql("UPDATE listing SET moderation_status = :status WHERE id = :id")
                .param("status", change.status().name())
                .param("id", listingId)
                .update();
        var now = clock.instant();
        audit.record(admin.id(), change.status() == Moderation.HIDDEN ? Action.LISTING_HIDDEN : Action.LISTING_SHOWN,
                SubjectType.LISTING, listingId, change.reason(), now);
        return new Decision(listingId, now, change.status().name());
    }

    private static ListingSummary map(ResultSet row, int index) throws SQLException {
        return new ListingSummary(row.getObject("id", UUID.class), row.getString("product_name"),
                row.getObject("store_id", UUID.class), row.getString("store_name"), row.getString("merchant_email"),
                money(row.getBigDecimal("discounted_price")),
                row.getObject("expires_at", OffsetDateTime.class).toInstant(),
                row.getBoolean("active"), Moderation.valueOf(row.getString("moderation_status")));
    }

    /** Contract Money: a decimal string with two places, such as {@code "13.50"}. */
    private static String money(BigDecimal amount) {
        return amount.setScale(2, RoundingMode.UNNECESSARY).toPlainString();
    }
}
