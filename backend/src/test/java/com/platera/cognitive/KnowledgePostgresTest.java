package com.platera.cognitive;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.jdbc.datasource.DriverManagerDataSource;

@EnabledIfEnvironmentVariable(named = "PLATERA_TEST_DB_URL", matches = ".+")
class KnowledgePostgresTest {
    @Test
    void recreatesCuratedKnowledgeAndMapsItIntoASnapshot() {
        var database = new DriverManagerDataSource(System.getenv("PLATERA_TEST_DB_URL"),
                System.getenv("PLATERA_TEST_DB_USER"), System.getenv("PLATERA_TEST_DB_PASSWORD"));
        var flyway = Flyway.configure().dataSource(database)
                .locations("classpath:db/migration", "classpath:db/dev").load();
        flyway.migrate();
        var client = JdbcClient.create(database);
        var knowledge = new KnowledgeRepository(client);
        var recipe = knowledge.recipes().getFirst();
        assertEquals(2, recipe.baseServings());
        assertEquals(25, recipe.preparationMinutes());
        assertEquals(0, new BigDecimal("300").compareTo(recipe.ingredients().getFirst().quantity()));
        assertEquals("G", recipe.ingredients().getFirst().unit());
        assertEquals(List.of("chicken fillet"), knowledge.ingredients().getFirst().aliases());
        assertEquals(1, knowledge.substitutions().size());
        var snapshot = CognitiveSnapshot.fromKnowledge(Instant.parse("2027-01-10T00:00:00Z"),
                "RM20 chicken and broccoli for two", knowledge, List.of());
        assertEquals("300.000", snapshot.recipes().getFirst().ingredients().getFirst().quantity());
        assertEquals("1.0000", snapshot.substitutions().getFirst().ratio());
        assertThrows(DataIntegrityViolationException.class, () -> client.sql(
                "UPDATE ingredient_substitution SET ratio = 0").update());
        assertEquals(0, flyway.migrate().migrationsExecuted);
    }
}
