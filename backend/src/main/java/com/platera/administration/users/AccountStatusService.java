package com.platera.administration.users;

import com.fasterxml.jackson.annotation.JsonAnySetter;
import com.platera.administration.account.AccountStatus;
import com.platera.administration.account.Role;
import com.platera.administration.audit.AuditLog;
import com.platera.administration.audit.AuditLog.Action;
import com.platera.administration.audit.AuditLog.SubjectType;
import com.platera.administration.auth.AuthenticatedUser;
import com.platera.administration.users.AdminUserDirectory.UserDetail;
import com.platera.administration.web.ProblemException;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.time.Clock;
import java.util.List;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Administrator enable/disable of accounts. The status, the token version and the audit row change in one transaction.
 * Disabling increments the token version, so tokens issued before it stay invalid even after the account is enabled.
 */
@Service
public class AccountStatusService {
    /** Contract schema AccountStatusChange. Any other field is refused. The reason is kept in the audit log. */
    public record StatusChange(
            @NotNull AccountStatus status,
            @NotBlank @Size(max = 500) @Pattern(regexp = AuditLog.STORABLE_REASON) String reason) {
        public StatusChange {
            reason = reason == null ? null : reason.strip();
        }

        @JsonAnySetter
        void refuseUnknown(String field, Object value) {
            throw new IllegalArgumentException("Unknown field");
        }
    }

    private record LockedAccount(UUID id, Role role, AccountStatus status) {
        boolean isActiveAdmin() {
            return role == Role.ADMIN && status == AccountStatus.ACTIVE;
        }
    }

    private final JdbcClient jdbc;
    private final AuditLog audit;
    private final AdminUserDirectory directory;
    private final Clock clock;

    @Autowired
    public AccountStatusService(JdbcClient jdbc, AuditLog audit, AdminUserDirectory directory) {
        this(jdbc, audit, directory, Clock.systemUTC());
    }

    AccountStatusService(JdbcClient jdbc, AuditLog audit, AdminUserDirectory directory, Clock clock) {
        this.jdbc = jdbc;
        this.audit = audit;
        this.directory = directory;
        this.clock = clock;
    }

    @Transactional
    public UserDetail change(UUID userId, StatusChange change, AuthenticatedUser admin) {
        var locked = lockAdministratorsAnd(userId);
        // Another administrator may have disabled the caller after this request was authenticated.
        if (locked.stream().noneMatch(account -> account.id().equals(admin.id()) && account.isActiveAdmin())) {
            throw new ProblemException(HttpStatus.UNAUTHORIZED, "UNAUTHENTICATED", "Sign in to continue.");
        }
        var target = locked.stream()
                .filter(account -> account.id().equals(userId))
                .findFirst()
                .orElseThrow(() -> new ProblemException(HttpStatus.NOT_FOUND, "USER_NOT_FOUND", "No such account."));
        if (target.id().equals(admin.id())) {
            throw new ProblemException(HttpStatus.CONFLICT, "SELF_CHANGE", "You cannot change your own account status.");
        }
        if (target.status() == change.status()) {
            throw new ProblemException(HttpStatus.CONFLICT, "STATUS_UNCHANGED",
                    "This account is already " + change.status().name().toLowerCase() + ".");
        }
        var disable = change.status() == AccountStatus.DISABLED;
        // The caller is a different active administrator, so this cannot happen today. It keeps the rule explicit if
        // the checks above ever change.
        if (disable && target.isActiveAdmin() && locked.stream().filter(LockedAccount::isActiveAdmin).count() < 2) {
            throw new ProblemException(HttpStatus.CONFLICT, "LAST_ADMIN", "At least one administrator must stay active.");
        }
        jdbc.sql("UPDATE app_user SET status = :status, token_version = token_version + :revoke WHERE id = :id")
                .param("status", change.status().name())
                .param("revoke", disable ? 1 : 0)
                .param("id", userId)
                .update();
        audit.record(admin.id(), disable ? Action.ACCOUNT_DISABLED : Action.ACCOUNT_ENABLED, SubjectType.ACCOUNT,
                userId, change.reason(), clock.instant());
        return directory.detail(userId);
    }

    /**
     * Locks every administrator as well as the target, always in id order, so status changes run one at a time and two
     * administrators cannot disable each other. {@code NO KEY} still lets other transactions write audit rows that
     * reference these accounts.
     */
    private List<LockedAccount> lockAdministratorsAnd(UUID userId) {
        return jdbc.sql("""
                SELECT id, role, status FROM app_user
                WHERE role = 'ADMIN' OR id = :id
                ORDER BY id
                FOR NO KEY UPDATE
                """)
                .param("id", userId)
                .query((row, index) -> new LockedAccount(row.getObject("id", UUID.class),
                        Role.valueOf(row.getString("role")), AccountStatus.valueOf(row.getString("status"))))
                .list();
    }
}
