package com.platera.administration.privacy;

import java.time.Clock;
import java.time.ZoneOffset;
import java.util.List;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/**
 * Deletes what has expired, every five minutes. Expired rows are refused at once; this only removes them. It also runs
 * while conversation memory is switched off, so that switching the feature off leaves nothing behind.
 */
@Component
class ConversationRetention {
    private final JdbcClient jdbc;
    private final Clock clock;

    ConversationRetention(JdbcClient jdbc, Clock clock) {
        this.jdbc = jdbc;
        this.clock = clock;
    }

    @Scheduled(cron = "30 */5 * * * *", zone = "UTC")
    @Transactional
    public void deleteExpired() {
        var now = clock.instant().atOffset(ZoneOffset.UTC);
        // A row that a request holds right now is left for the next run instead of waiting for it.
        for (var statement : List.of(
                "DELETE FROM conversation WHERE id IN (SELECT id FROM conversation WHERE expires_at <= ? FOR UPDATE SKIP LOCKED)",
                "DELETE FROM conversation_proposal WHERE id IN (SELECT id FROM conversation_proposal WHERE expires_at <= ? FOR UPDATE SKIP LOCKED)",
                "DELETE FROM conversation_used_key WHERE expires_at <= ?")) {
            jdbc.sql(statement).param(now).update();
        }
    }
}
