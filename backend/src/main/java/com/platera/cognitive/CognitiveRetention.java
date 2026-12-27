package com.platera.cognitive;

import java.time.Clock;
import java.time.Duration;
import java.time.ZoneOffset;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

@Configuration(proxyBeanMethods = false)
@EnableScheduling
class CognitiveScheduling {}

@Component
class CognitiveRetention {
    private final JdbcClient jdbc;
    private final Clock clock;

    CognitiveRetention(JdbcClient jdbc, Clock clock) {
        this.jdbc = jdbc;
        this.clock = clock;
    }

    @Scheduled(cron = "0 17 * * * *", zone = "UTC")
    @Transactional
    public void expireRecords() {
        var now = clock.instant().atOffset(ZoneOffset.UTC);
        jdbc.sql("DELETE FROM pantry_create_capability WHERE expires_at <= ?").param(now).update();
        jdbc.sql("DELETE FROM pantry_consumption_receipt WHERE expires_at <= ?").param(now).update();
        var pantryCutoff = clock.instant().minus(Duration.ofDays(90)).atOffset(ZoneOffset.UTC);
        jdbc.sql("""
                DELETE FROM pantry_create_capability c USING pantry_entry p
                WHERE c.id = p.id AND c.owner_id = p.owner_id AND p.last_confirmed_at <= ?
                """).param(pantryCutoff).update();
        jdbc.sql("DELETE FROM pantry_entry WHERE last_confirmed_at <= ?").param(pantryCutoff).update();
        jdbc.sql("DELETE FROM meal_plan_snapshot WHERE expires_at <= ?").param(now).update();
        jdbc.sql("DELETE FROM meal_plan_confirmation WHERE expires_at <= ?").param(now).update();
        jdbc.sql("DELETE FROM meal_plan WHERE expires_at <= ?").param(now).update();
        jdbc.sql("""
                DELETE FROM meal_plan_draft d USING meal_plan m
                WHERE m.id = d.plan_id AND m.selected_draft_id <> d.id AND d.valid_until <= ?
                  AND NOT EXISTS (SELECT 1 FROM meal_plan_confirmation c
                    WHERE c.plan_id = d.plan_id AND c.draft_id = d.id)
                """).param(now).update();
        jdbc.sql("DELETE FROM feedback_event WHERE expires_at <= ?").param(now).update();
        jdbc.sql("DELETE FROM cognitive_listing_storage_evidence WHERE valid_until <= ?").param(now).update();
    }
}
