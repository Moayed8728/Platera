package com.platera.cognitive;

import java.time.Clock;
import java.time.Instant;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;

/**
 * Fixed one-minute windows per customer and kind of work, kept in the memory of the single Java instance.
 *
 * <p>The table and the total work per minute are bounded. When the table is full, the window with the fewest requests
 * gives way. A customer who made few requests is never refused because of others, and a customer near the limit cannot
 * get a new window by filling the table.
 */
@Component
class RequestLimits {
    static final int PER_MINUTE = 30;
    static final int MAX_WINDOWS = 4096;
    /** What a full table of customers at their limit could already ask for. */
    static final int MAX_TOTAL_PER_MINUTE = MAX_WINDOWS * PER_MINUTE;

    enum Kind { RECOMMENDATION, PLAN_SNAPSHOT, PLANNING, PANTRY_CAPABILITY, FEEDBACK }

    private final Clock clock;
    private final Map<Key, Window> windows = new LinkedHashMap<>();
    private Window total = new Window(Instant.MIN, 0);

    RequestLimits(Clock clock) { this.clock = clock; }

    synchronized boolean allow(UUID owner, Kind kind) {
        var now = clock.instant();
        if (!total.expiresAt().isAfter(now)) total = new Window(now.plusSeconds(60), 0);
        if (total.count() >= MAX_TOTAL_PER_MINUTE) return false;
        var key = new Key(owner, kind);
        var window = windows.get(key);
        if (window == null || !window.expiresAt().isAfter(now)) {
            windows.remove(key);
            if (windows.size() >= MAX_WINDOWS) makeRoom(now);
            window = new Window(now.plusSeconds(60), 0);
        }
        if (window.count() >= PER_MINUTE) return false;
        windows.put(key, new Window(window.expiresAt(), window.count() + 1));
        total = new Window(total.expiresAt(), total.count() + 1);
        return true;
    }

    void require(UUID owner, Kind kind) {
        if (!allow(owner, kind)) {
            throw new CognitiveRequest.Problem(HttpStatus.TOO_MANY_REQUESTS, "REQUEST_RATE_LIMIT");
        }
    }

    private void makeRoom(Instant now) {
        windows.values().removeIf(window -> !window.expiresAt().isAfter(now));
        if (windows.size() < MAX_WINDOWS) return;
        windows.entrySet().stream().min(Comparator.comparingInt(entry -> entry.getValue().count()))
                .map(Map.Entry::getKey).ifPresent(windows::remove);
    }

    private record Key(UUID owner, Kind kind) {}
    private record Window(Instant expiresAt, int count) {}
}
