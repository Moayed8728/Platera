package com.platera.administration;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.zonky.test.db.postgres.embedded.EmbeddedPostgres;
import java.util.UUID;
import javax.sql.DataSource;
import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.Test;
import org.springframework.dao.DataAccessException;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;

/** Upgrades a populated database one Administration migration at a time. Fresh installs are covered elsewhere. */
class AdministrationMigrationTest {
    @Test
    void accountControlsKeepExistingAuditEvidence() throws Exception {
        try (var server = EmbeddedPostgres.builder().start()) {
            var database = server.getPostgresDatabase();
            migrate(database, "6");
            var jdbc = new JdbcTemplate(database);
            var admin = UUID.randomUUID();
            jdbc.update("INSERT INTO app_user (id, email, role) VALUES (?, 'old.admin@example.invalid', 'ADMIN')", admin);
            audit(jdbc, admin, "MERCHANT_APPROVED", "MERCHANT");
            audit(jdbc, admin, "LISTING_HIDDEN", "LISTING");

            assertThat(migrate(database, "7")).isEqualTo(1);
            assertThat(migrate(database, "7")).isZero();

            assertThat(jdbc.queryForObject("SELECT token_version FROM app_user WHERE id = ?", Long.class, admin))
                    .isZero();
            assertThat(jdbc.queryForObject("SELECT count(*) FROM admin_audit_event", Long.class)).isEqualTo(2);
            audit(jdbc, admin, "MERCHANT_REJECTED", "MERCHANT");
            audit(jdbc, admin, "LISTING_SHOWN", "LISTING");
            audit(jdbc, admin, "ACCOUNT_DISABLED", "ACCOUNT");
            audit(jdbc, admin, "ACCOUNT_ENABLED", "ACCOUNT");
            for (var wrong : new String[][] {{"ACCOUNT_DISABLED", "MERCHANT"}, {"LISTING_HIDDEN", "ACCOUNT"},
                    {"MERCHANT_APPROVED", "LISTING"}, {"ACCOUNT_DELETED", "ACCOUNT"}, {"ACCOUNT_DISABLED", "STORE"}}) {
                assertThatThrownBy(() -> audit(jdbc, admin, wrong[0], wrong[1]))
                        .isInstanceOf(DataIntegrityViolationException.class);
            }
            assertThatThrownBy(() -> jdbc.update("UPDATE app_user SET token_version = -1"))
                    .isInstanceOf(DataIntegrityViolationException.class);
            assertThatThrownBy(() -> jdbc.update("UPDATE admin_audit_event SET reason = 'edited'"))
                    .isInstanceOf(DataAccessException.class).hasMessageContaining("append-only");
            assertThatThrownBy(() -> jdbc.update("DELETE FROM admin_audit_event"))
                    .isInstanceOf(DataAccessException.class).hasMessageContaining("append-only");
        }
    }

    @Test
    void displayNameStartsEmptyAndRefusesBlankOrLongValues() throws Exception {
        try (var server = EmbeddedPostgres.builder().start()) {
            var database = server.getPostgresDatabase();
            migrate(database, "7");
            var jdbc = new JdbcTemplate(database);
            jdbc.update("INSERT INTO app_user (id, email, role) VALUES (?, 'old.user@example.invalid', 'CUSTOMER')",
                    UUID.randomUUID());

            assertThat(migrate(database, "8")).isEqualTo(1);

            assertThat(jdbc.queryForObject("SELECT display_name FROM app_user", String.class)).isNull();
            assertThat(jdbc.update("UPDATE app_user SET display_name = ?", "x".repeat(80))).isEqualTo(1);
            for (var wrong : new String[] {"", "  ", "x".repeat(81)}) {
                assertThatThrownBy(() -> jdbc.update("UPDATE app_user SET display_name = ?", wrong))
                        .isInstanceOf(DataIntegrityViolationException.class);
            }
        }
    }

    /** Nobody is switched on by the upgrade, and saved Personalization consent does not count as this consent. */
    @Test
    void conversationMemoryStartsOffForExistingCustomers() throws Exception {
        try (var server = EmbeddedPostgres.builder().start()) {
            var database = server.getPostgresDatabase();
            migrate(database, "15");
            var jdbc = new JdbcTemplate(database);
            var customer = UUID.randomUUID();
            jdbc.update("INSERT INTO app_user (id, email, role) VALUES (?, 'old.customer@example.invalid', 'CUSTOMER')",
                    customer);
            jdbc.update("INSERT INTO adaptation_consent (owner_id, enabled, version) VALUES (?, true, 1)", customer);

            assertThat(migrate(database, "16")).isEqualTo(1);
            assertThat(migrate(database, "16")).isZero();

            assertThat(jdbc.queryForObject("SELECT count(*) FROM conversation_memory_setting", Integer.class)).isZero();
            assertThat(jdbc.queryForObject("SELECT enabled FROM adaptation_consent", Boolean.class)).isTrue();
            // Without a setting there is no owner to attach a conversation to.
            assertThatThrownBy(() -> jdbc.update("""
                    INSERT INTO conversation (id, owner_id, place, consent_version, created_at, expires_at)
                    VALUES (?, ?, 1, 1, now(), now() + interval '30 minutes')
                    """, UUID.randomUUID(), customer)).isInstanceOf(DataIntegrityViolationException.class);
        }
    }

    private static int migrate(DataSource database, String version) {
        return Flyway.configure().dataSource(database).locations("classpath:db/migration").target(version).load()
                .migrate().migrationsExecuted;
    }

    private static void audit(JdbcTemplate jdbc, UUID actor, String action, String subjectType) {
        jdbc.update("INSERT INTO admin_audit_event (id, actor_id, action, subject_type, subject_id, reason, occurred_at) "
                + "VALUES (?, ?, ?, ?, ?, 'Synthetic decision', now())", UUID.randomUUID(), actor, action, subjectType,
                UUID.randomUUID());
    }
}
