package com.platera.cognitive;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.platera.administration.PostgresIntegrationTest;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.jdbc.Sql;
import org.springframework.transaction.annotation.Transactional;

@Transactional
@Sql("/preference-storage-fixture.sql")
class PreferenceStorePostgresTest extends PostgresIntegrationTest {
    private static final UUID CUSTOMER = UUID.fromString("10000000-0000-4000-8000-000000000101");
    private static final UUID OTHER = UUID.fromString("10000000-0000-4000-8000-000000000103");
    private static final UUID BROCCOLI = UUID.fromString("30000000-0000-4000-8000-000000000002");
    @Autowired PreferenceStore preferences;

    @Test
    void consentReplayIsolationAndReset() {
        var feedback = new PreferenceStore.Feedback(UUID.randomUUID(), UUID.randomUUID(), 0,
                PreferenceStore.Kind.ACCEPT, null);
        assertThat(preferences.get(CUSTOMER).weights()).isEmpty();
        assertThatThrownBy(() -> preferences.record(CUSTOMER, feedback, 0, 0, Map.of(BROCCOLI, 1)))
                .hasMessage("CONSENT_REQUIRED");
        assertThat(preferences.choose(CUSTOMER, 0, true).consent().version()).isEqualTo(1);
        var learned = preferences.record(CUSTOMER, feedback, 1, 0, Map.of(BROCCOLI, 1));
        assertThat(learned.weights()).containsEntry(BROCCOLI, 1);
        assertThat(preferences.record(CUSTOMER, feedback, 1, 0, Map.of(BROCCOLI, 2))).isEqualTo(learned);
        assertThat(preferences.get(OTHER).weights()).isEmpty();
        assertThat(preferences.reset(CUSTOMER, 1).weights()).isEmpty();
        assertThat(countEvents()).isZero();
        assertThatThrownBy(() -> preferences.record(CUSTOMER, feedback, 1, 0, Map.of(BROCCOLI, 1)))
                .hasMessage("PREFERENCES_VERSION_CHANGED");
        assertThat(preferences.choose(CUSTOMER, 2, false).consent().mayPersonalize()).isFalse();
    }

    private Integer countEvents() {
        return jdbc.queryForObject("SELECT count(*) FROM feedback_event WHERE owner_id = ?", Integer.class, CUSTOMER);
    }
}
