package com.platera.cognitive;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.platera.administration.PostgresIntegrationTest;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.transaction.annotation.Transactional;

@Transactional
class PantryStorePostgresTest extends PostgresIntegrationTest {
    private static final UUID CUSTOMER = UUID.fromString("10000000-0000-4000-8000-000000000101");
    private static final UUID OTHER = UUID.fromString("10000000-0000-4000-8000-000000000103");
    private static final UUID BROCCOLI = UUID.fromString("30000000-0000-4000-8000-000000000002");
    private static final PantryStore.Input INPUT = new PantryStore.Input(BROCCOLI, "300.00", PantryStore.Unit.G, null, true);
    @Autowired PantryStore pantry;
    @Autowired CognitiveRetention retention;

    @Test
    void inactivePantryRemovalHonorsTheNinetyDayNoticeAndDeletesPrivateCopies() {
        var expired = pantry.create(CUSTOMER, pantry.issueCreateCapability(CUSTOMER), UUID.randomUUID(), INPUT);
        var current = pantry.create(CUSTOMER, pantry.issueCreateCapability(CUSTOMER), UUID.randomUUID(), INPUT);
        pantry.consume(CUSTOMER, expired, UUID.randomUUID(), 1, "10", true);
        jdbc.update("UPDATE pantry_entry SET last_confirmed_at = now() - interval '91 days' WHERE id = ?", expired);
        retention.expireRecords();
        assertThat(jdbc.queryForObject("SELECT count(*) FROM pantry_entry WHERE id = ?", Integer.class, expired)).isZero();
        assertThat(jdbc.queryForObject("SELECT count(*) FROM pantry_create_capability WHERE id = ?", Integer.class, expired)).isZero();
        assertThat(jdbc.queryForObject("SELECT count(*) FROM pantry_consumption_receipt WHERE entry_id = ?", Integer.class, expired)).isZero();
        assertThat(pantry.get(CUSTOMER, current).quantity()).isEqualByComparingTo("300");
    }

    @Test
    void retentionRemovesExpiredReplayRecordsAndPreservesTheOwnedLot() {
        var id = pantry.create(CUSTOMER, pantry.issueCreateCapability(CUSTOMER), UUID.randomUUID(), INPUT);
        pantry.consume(CUSTOMER, id, UUID.randomUUID(), 1, "10", true);
        jdbc.update("UPDATE pantry_create_capability SET expires_at = now() - interval '1 hour' WHERE id = ?", id);
        jdbc.update("UPDATE pantry_consumption_receipt SET expires_at = now() - interval '1 hour' WHERE entry_id = ?", id);

        retention.expireRecords();

        assertThat(jdbc.queryForObject("SELECT count(*) FROM pantry_create_capability WHERE id = ?", Integer.class, id)).isZero();
        assertThat(jdbc.queryForObject("SELECT count(*) FROM pantry_consumption_receipt WHERE entry_id = ?", Integer.class, id)).isZero();
        assertThat(pantry.get(CUSTOMER, id).quantity()).isEqualByComparingTo("290");
    }

    @Test
    void createReplayOwnershipCorrectionAndDelete() {
        var capability = pantry.issueCreateCapability(CUSTOMER);
        var key = UUID.randomUUID();
        var id = pantry.create(CUSTOMER, capability, key, INPUT);
        assertThat(pantry.create(CUSTOMER, capability, key, INPUT)).isEqualTo(id);
        assertThat(pantry.list(CUSTOMER, 0, 5)).hasSize(1);
        assertThat(pantry.planningSources(CUSTOMER, Instant.now())).isEmpty();
        assertThat(pantry.list(OTHER, 0, 5)).isEmpty();
        assertThatThrownBy(() -> pantry.get(OTHER, id)).hasMessage("PANTRY_ENTRY_NOT_FOUND");
        assertThatThrownBy(() -> pantry.create(OTHER, capability, key, INPUT)).hasMessage("PANTRY_CAPABILITY_NOT_FOUND");
        var expiry = Instant.parse("2030-01-01T00:00:00Z");
        var corrected = pantry.correct(CUSTOMER, id, 1,
                new PantryStore.Input(BROCCOLI, "200.0", PantryStore.Unit.G, expiry, true));
        assertThat(corrected.expiry()).isEqualTo(expiry);
        assertThat(corrected.version()).isEqualTo(2);
        assertThat(pantry.planningSources(CUSTOMER, Instant.now())).extracting(PantryStore.Entry::id).containsExactly(id);
        assertThatThrownBy(() -> pantry.delete(CUSTOMER, id, 1)).hasMessage("PANTRY_VERSION_CHANGED");
        pantry.delete(CUSTOMER, id, 2);
        assertThat(pantry.list(CUSTOMER, 0, 5)).isEmpty();
    }

    @Test
    void consumptionRetriesReturnOriginalReceiptAndNeverOverdraw() {
        var id = pantry.create(CUSTOMER, pantry.issueCreateCapability(CUSTOMER), UUID.randomUUID(), INPUT);
        var key = UUID.randomUUID();
        var receipt = pantry.consume(CUSTOMER, id, key, 1, "150.0", true);
        assertThat(receipt.remaining()).isEqualByComparingTo("150");
        assertThat(pantry.consume(CUSTOMER, id, key, 1, "150.00", true)).isEqualTo(receipt);
        assertThatThrownBy(() -> pantry.consume(CUSTOMER, id, key, 1, "100", true)).hasMessage("IDEMPOTENCY_CONFLICT");
        assertThatThrownBy(() -> pantry.consume(CUSTOMER, id, UUID.randomUUID(), 2, "150.001", true))
                .hasMessage("PANTRY_INSUFFICIENT_QUANTITY");
        assertThat(pantry.consume(CUSTOMER, id, UUID.randomUUID(), 2, "150", true).remaining()).isZero();
        assertThat(pantry.list(CUSTOMER, 0, 5)).isEmpty();
    }
}
