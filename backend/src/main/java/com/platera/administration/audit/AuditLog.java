package com.platera.administration.audit;

import com.fasterxml.jackson.annotation.JsonInclude;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

/**
 * Append-only record of administrator decisions ({@code admin_audit_event}). Every decision is written in the same
 * transaction as the change it describes, so a change without evidence cannot be committed.
 */
@Repository
public class AuditLog {
    /**
     * Pattern for reasons in request bodies. PostgreSQL cannot store a NUL, and half of a surrogate pair would be kept
     * as "?" in a row that can never be corrected.
     */
    public static final String STORABLE_REASON = "[^\\x00\\p{Cs}]*";

    public enum Action {
        MERCHANT_APPROVED, MERCHANT_REJECTED, LISTING_HIDDEN, LISTING_SHOWN, ACCOUNT_DISABLED, ACCOUNT_ENABLED
    }

    public enum SubjectType { MERCHANT, LISTING, ACCOUNT }

    @JsonInclude(JsonInclude.Include.NON_NULL)
    public record Event(UUID id, UUID actorId, String actorEmail, Action action, SubjectType subjectType,
                        UUID subjectId, String reason, Instant occurredAt) {}

    public record EventPage(List<Event> items, int page, int size, long total) {}

    private final JdbcClient jdbc;

    public AuditLog(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    /** Must run inside the caller's transaction. */
    @Transactional(propagation = Propagation.MANDATORY)
    public void record(UUID actorId, Action action, SubjectType subjectType, UUID subjectId, String reason,
            Instant at) {
        jdbc.sql("""
                INSERT INTO admin_audit_event (id, actor_id, action, subject_type, subject_id, reason, occurred_at)
                VALUES (:id, :actor, :action, :subjectType, :subject, :reason, :at)
                """)
                .param("id", UUID.randomUUID())
                .param("actor", actorId)
                .param("action", action.name())
                .param("subjectType", subjectType.name())
                .param("subject", subjectId)
                .param("reason", reason)
                .param("at", at.atOffset(ZoneOffset.UTC))
                .update();
    }

    /** Newest first. */
    @Transactional(readOnly = true)
    public EventPage recent(int page, int size) {
        var items = jdbc.sql("""
                SELECT e.id, e.actor_id, actor.email AS actor_email, e.action, e.subject_type, e.subject_id,
                       e.reason, e.occurred_at
                FROM admin_audit_event e JOIN app_user actor ON actor.id = e.actor_id
                ORDER BY e.occurred_at DESC, e.id DESC
                LIMIT :size OFFSET :offset
                """)
                .param("size", size)
                .param("offset", (long) page * size)
                .query(AuditLog::map)
                .list();
        long total = jdbc.sql("SELECT count(*) FROM admin_audit_event").query(Long.class).single();
        return new EventPage(items, page, size, total);
    }

    private static Event map(ResultSet row, int index) throws SQLException {
        return new Event(row.getObject("id", UUID.class), row.getObject("actor_id", UUID.class),
                row.getString("actor_email"), Action.valueOf(row.getString("action")),
                SubjectType.valueOf(row.getString("subject_type")), row.getObject("subject_id", UUID.class),
                row.getString("reason"), row.getObject("occurred_at", OffsetDateTime.class).toInstant());
    }
}
