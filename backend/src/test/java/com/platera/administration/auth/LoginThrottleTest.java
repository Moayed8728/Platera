package com.platera.administration.auth;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.platera.administration.auth.LoginThrottle.LoginThrottledException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.stream.IntStream;
import org.junit.jupiter.api.Test;

class LoginThrottleTest {
    private final MutableClock clock = new MutableClock(Instant.parse("2026-12-21T08:00:00Z"));
    private final LoginThrottleProperties settings =
            new LoginThrottleProperties(3, Duration.ofMinutes(15), Duration.ofMinutes(10), 4);
    private final LoginThrottle throttle = new LoginThrottle(settings, clock);

    @Test
    void locksAfterTheLimitAndReportsRetryAfter() {
        attempt("a", 3);

        assertThatThrownBy(() -> throttle.begin("a"))
                .isInstanceOfSatisfying(LoginThrottledException.class, locked -> {
                    assertThat(locked.code()).isEqualTo("TOO_MANY_ATTEMPTS");
                    assertThat(locked.retryAfterSeconds()).isEqualTo(600);
                });
        attempt("b", 1);
    }

    @Test
    void attemptsThatArriveTogetherCannotPassTheLimit() throws Exception {
        var start = new CountDownLatch(1);
        try (var callers = Executors.newFixedThreadPool(32)) {
            var allowed = IntStream.range(0, 32).mapToObj(caller -> callers.submit(() -> {
                start.await();
                try {
                    throttle.begin("a");
                    return 1;
                } catch (LoginThrottledException refused) {
                    return 0;
                }
            })).toList();
            start.countDown();
            int total = 0;
            for (var answer : allowed) total += answer.get();
            assertThat(total).isEqualTo(3);
        }
    }

    @Test
    void lockoutExpires() {
        attempt("a", 3);
        clock.advance(Duration.ofMinutes(10).minusSeconds(1));
        assertLocked("a");
        clock.advance(Duration.ofSeconds(1));
        attempt("a", 3);
        assertLocked("a");
    }

    @Test
    void attemptsOutsideTheWindowStartAgain() {
        attempt("a", 2);
        clock.advance(Duration.ofMinutes(15));
        attempt("a", 3);
    }

    @Test
    void successClearsTheCountAndAnUncheckedAttemptIsTakenBack() {
        attempt("a", 2);
        throttle.recordSuccess("a");
        attempt("a", 3);
        throttle.release("a");
        attempt("a", 1);
        assertLocked("a");
        throttle.release("unknown");

        attempt("b", 1);
        throttle.release("b");
        attempt("b", 3);
    }

    @Test
    void memoryIsBoundedAndExpiredEntriesAreReclaimed() {
        for (int i = 0; i < 10; i++) attempt("key-" + i, 1);
        assertThat(throttle.trackedKeys()).isEqualTo(4);

        clock.advance(Duration.ofMinutes(15));
        attempt("late", 1);
        assertThat(throttle.trackedKeys()).isEqualTo(1);
    }

    @Test
    void fillingTheTableNeitherFreesALockedKeyNorSwitchesTheLimitOff() {
        attempt("victim", 3);
        for (int i = 0; i < 10; i++) attempt("flood-" + i, 1);
        assertLocked("victim");
        attempt("new target", 3);
        assertLocked("new target");
    }

    @Test
    void whenEveryKeyIsLockedNewKeysAreNotTracked() {
        for (int i = 0; i < 4; i++) attempt("locked-" + i, 3);
        attempt("other", 5);
        for (int i = 0; i < 4; i++) assertLocked("locked-" + i);
    }

    private void attempt(String key, int times) {
        for (int i = 0; i < times; i++) throttle.begin(key);
    }

    private void assertLocked(String key) {
        assertThatThrownBy(() -> throttle.begin(key)).isInstanceOf(LoginThrottledException.class);
    }

    @Test
    void invalidSettingsAreRejected() {
        assertThatThrownBy(() -> new LoginThrottleProperties(0, Duration.ofMinutes(1), Duration.ofMinutes(1), 1))
                .isInstanceOf(IllegalStateException.class);
        assertThatThrownBy(() -> new LoginThrottleProperties(1, Duration.ZERO, Duration.ofMinutes(1), 1))
                .isInstanceOf(IllegalStateException.class);
        assertThatThrownBy(() -> new LoginThrottleProperties(1, Duration.ofMinutes(1), null, 1))
                .isInstanceOf(IllegalStateException.class);
    }

    private static final class MutableClock extends Clock {
        private Instant now;

        MutableClock(Instant now) {
            this.now = now;
        }

        void advance(Duration by) {
            now = now.plus(by);
        }

        @Override
        public ZoneId getZone() {
            return ZoneOffset.UTC;
        }

        @Override
        public Clock withZone(ZoneId zone) {
            return this;
        }

        @Override
        public Instant instant() {
            return now;
        }
    }
}
