package com.platera.administration.auth;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatCode;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.platera.administration.auth.LoginThrottle.LoginThrottledException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class LoginThrottleTest {
    private final MutableClock clock = new MutableClock(Instant.parse("2026-12-21T08:00:00Z"));
    private final LoginThrottleProperties settings =
            new LoginThrottleProperties(3, Duration.ofMinutes(15), Duration.ofMinutes(10), 4);
    private final LoginThrottle throttle = new LoginThrottle(settings, clock);

    @Test
    void locksAfterTheLimitAndReportsRetryAfter() {
        throttle.recordFailure("a");
        throttle.recordFailure("a");
        assertThatCode(() -> throttle.check("a")).doesNotThrowAnyException();
        throttle.recordFailure("a");

        assertThatThrownBy(() -> throttle.check("a"))
                .isInstanceOfSatisfying(LoginThrottledException.class, locked -> {
                    assertThat(locked.code()).isEqualTo("TOO_MANY_ATTEMPTS");
                    assertThat(locked.retryAfterSeconds()).isEqualTo(600);
                });
        assertThatCode(() -> throttle.check("b")).doesNotThrowAnyException();
    }

    @Test
    void lockoutExpires() {
        for (int i = 0; i < 3; i++) {
            throttle.recordFailure("a");
        }
        clock.advance(Duration.ofMinutes(10).minusSeconds(1));
        assertThatThrownBy(() -> throttle.check("a")).isInstanceOf(LoginThrottledException.class);
        clock.advance(Duration.ofSeconds(1));
        assertThatCode(() -> throttle.check("a")).doesNotThrowAnyException();

        throttle.recordFailure("a");
        assertThatCode(() -> throttle.check("a")).doesNotThrowAnyException();
    }

    @Test
    void failuresOutsideTheWindowStartAgain() {
        throttle.recordFailure("a");
        throttle.recordFailure("a");
        clock.advance(Duration.ofMinutes(15));
        throttle.recordFailure("a");
        assertThatCode(() -> throttle.check("a")).doesNotThrowAnyException();
    }

    @Test
    void successClearsFailures() {
        throttle.recordFailure("a");
        throttle.recordFailure("a");
        throttle.recordSuccess("a");
        throttle.recordFailure("a");
        throttle.recordFailure("a");
        assertThatCode(() -> throttle.check("a")).doesNotThrowAnyException();
    }

    @Test
    void memoryIsBoundedAndExpiredEntriesAreReclaimed() {
        for (int i = 0; i < 10; i++) {
            throttle.recordFailure("key-" + i);
        }
        assertThat(throttle.trackedKeys()).isEqualTo(4);

        clock.advance(Duration.ofMinutes(15));
        throttle.recordFailure("late");
        assertThat(throttle.trackedKeys()).isEqualTo(1);
    }

    @Test
    void lockedKeysStayLockedWhenTheTableIsFull() {
        for (int i = 0; i < 3; i++) {
            throttle.recordFailure("victim");
        }
        for (int i = 0; i < 10; i++) {
            throttle.recordFailure("flood-" + i);
        }
        assertThatThrownBy(() -> throttle.check("victim")).isInstanceOf(LoginThrottledException.class);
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
