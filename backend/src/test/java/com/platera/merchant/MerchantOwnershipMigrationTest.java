package com.platera.merchant;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.zonky.test.db.postgres.embedded.EmbeddedPostgres;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;
import javax.sql.DataSource;
import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.Test;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;

class MerchantOwnershipMigrationTest {
    @Test
    void upgradePreservesSharedProductsAndRestrictsOwnerReferences() throws Exception {
        try (var server = EmbeddedPostgres.builder().start()) {
            var database = server.getPostgresDatabase();
            migrate(database, "8");
            var jdbc = new JdbcTemplate(database);
            UUID shared = UUID.randomUUID();
            UUID owned = UUID.randomUUID();
            UUID merchant = UUID.randomUUID();
            jdbc.update("INSERT INTO product (id, name, package_quantity, package_unit) VALUES (?, 'Shared rice', 500, 'G')", shared);
            jdbc.update("INSERT INTO app_user (id, email, role) VALUES (?, 'ownership@example.invalid', 'MERCHANT')", merchant);

            assertThat(migrate(database, "9")).isEqualTo(1);
            assertThat(jdbc.queryForObject("SELECT merchant_id FROM product WHERE id = ?", UUID.class, shared)).isNull();
            assertThat(jdbc.queryForObject("SELECT name FROM product WHERE id = ?", String.class, shared)).isEqualTo("Shared rice");
            jdbc.update("INSERT INTO product (id, name, package_quantity, package_unit, merchant_id) VALUES (?, 'Owned rice', 1, 'EACH', ?)", owned, merchant);
            assertThat(jdbc.queryForObject("SELECT merchant_id FROM product WHERE id = ?", UUID.class, owned)).isEqualTo(merchant);
            assertThatThrownBy(() -> jdbc.update("UPDATE product SET merchant_id = ? WHERE id = ?", UUID.randomUUID(), shared))
                    .isInstanceOf(DataIntegrityViolationException.class);
            assertThatThrownBy(() -> jdbc.update("DELETE FROM app_user WHERE id = ?", merchant))
                    .isInstanceOf(DataIntegrityViolationException.class);
            assertThat(migrate(database, "9")).isZero();
            assertThat(jdbc.queryForObject("SELECT count(*) FROM product", Integer.class)).isEqualTo(2);
        }
    }

    @Test
    void freshInstallAndDevelopmentFixturesRemainRepeatable() throws Exception {
        try (var server = EmbeddedPostgres.builder().start()) {
            var flyway = Flyway.configure().dataSource(server.getPostgresDatabase())
                    .locations("classpath:db/migration", "classpath:db/dev").load();
            flyway.migrate();
            var jdbc = new JdbcTemplate(server.getPostgresDatabase());
            assertThat(jdbc.queryForObject("SELECT count(*) FROM product", Integer.class)).isPositive();
            assertThat(jdbc.queryForObject("SELECT count(*) FROM product WHERE merchant_id IS NOT NULL", Integer.class)).isZero();
            assertThat(jdbc.queryForObject("SELECT count(*) FROM pg_indexes WHERE tablename = 'product' AND indexname = 'product_merchant_idx'", Integer.class)).isEqualTo(1);
            assertThat(flyway.migrate().migrationsExecuted).isZero();
        }
    }

    @Test
    void versionedMigrationNumbersAreUnique() throws Exception {
        try (var paths = Files.list(Path.of("src/main/resources/db/migration"))) {
            var versions = paths.map(path -> path.getFileName().toString()).filter(name -> name.startsWith("V"))
                    .map(name -> name.substring(1, name.indexOf("__"))).toList();
            assertThat(versions).doesNotHaveDuplicates();
        }
    }

    private static int migrate(DataSource database, String target) {
        return Flyway.configure().dataSource(database).locations("classpath:db/migration").target(target).load()
                .migrate().migrationsExecuted;
    }
}
