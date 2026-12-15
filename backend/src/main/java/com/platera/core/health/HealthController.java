package com.platera.core.health;

import java.sql.SQLException;
import javax.sql.DataSource;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/health")
public class HealthController {
    private final DataSource database;
    private final CognitiveHealthClient cognitive;

    public HealthController(DataSource database, CognitiveHealthClient cognitive) {
        this.database = database;
        this.cognitive = cognitive;
    }

    @GetMapping
    public Health live() {
        return new Health("up");
    }

    @GetMapping("/ready")
    public ResponseEntity<Health> ready() {
        if (databaseReady() && cognitive.ready()) {
            return ResponseEntity.ok(new Health("up"));
        }
        return ResponseEntity.status(503).body(new Health("down"));
    }

    private boolean databaseReady() {
        try (var connection = database.getConnection()) {
            return connection.isValid(2);
        } catch (SQLException failure) {
            return false;
        }
    }

    public record Health(String status) {}
}
