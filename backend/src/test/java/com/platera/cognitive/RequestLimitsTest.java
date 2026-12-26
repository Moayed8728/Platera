package com.platera.cognitive;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import com.platera.cognitive.RequestLimits.Kind;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class RequestLimitsTest {
    private final Clock clock = mock(Clock.class);
    private final Instant now = Instant.parse("2027-01-10T00:00:00Z");
    private final RequestLimits limits = new RequestLimits(clock);

    @Test
    void eachCustomerHasTheirOwnMinuteForEachKindOfWork() {
        when(clock.instant()).thenReturn(now);
        var owner = UUID.randomUUID();
        use(owner, RequestLimits.PER_MINUTE);
        assertThat(limits.allow(owner, Kind.RECOMMENDATION)).isFalse();
        assertThatThrownBy(() -> limits.require(owner, Kind.RECOMMENDATION)).hasMessage("REQUEST_RATE_LIMIT");
        assertThat(limits.allow(owner, Kind.PLANNING)).isTrue();
        assertThat(limits.allow(UUID.randomUUID(), Kind.RECOMMENDATION)).isTrue();
        when(clock.instant()).thenReturn(now.plusSeconds(60));
        assertThat(limits.allow(owner, Kind.RECOMMENDATION)).isTrue();
    }

    @Test
    void aFullTableRefusesNobodyNewAndDoesNotResetACustomerAtTheirLimit() {
        when(clock.instant()).thenReturn(now);
        var heavy = UUID.randomUUID();
        use(heavy, RequestLimits.PER_MINUTE);
        for (int account = 0; account < RequestLimits.MAX_WINDOWS + 500; account++) {
            assertThat(limits.allow(UUID.randomUUID(), Kind.RECOMMENDATION)).isTrue();
        }
        assertThat(limits.allow(heavy, Kind.RECOMMENDATION)).isFalse();
    }

    @Test
    void totalWorkPerMinuteStaysBounded() {
        when(clock.instant()).thenReturn(now);
        for (int request = 0; request < RequestLimits.MAX_TOTAL_PER_MINUTE; request++) {
            assertThat(limits.allow(new UUID(0, request % RequestLimits.MAX_WINDOWS), Kind.PLANNING)).isTrue();
        }
        assertThat(limits.allow(UUID.randomUUID(), Kind.PLANNING)).isFalse();
        when(clock.instant()).thenReturn(now.plusSeconds(60));
        assertThat(limits.allow(UUID.randomUUID(), Kind.PLANNING)).isTrue();
    }

    private void use(UUID owner, int times) {
        for (int index = 0; index < times; index++) assertThat(limits.allow(owner, Kind.RECOMMENDATION)).isTrue();
    }
}
