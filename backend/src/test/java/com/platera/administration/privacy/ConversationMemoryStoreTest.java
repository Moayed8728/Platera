package com.platera.administration.privacy;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.assertj.core.api.Assertions.catchThrowable;
import static org.mockito.Mockito.when;

import com.platera.administration.PostgresIntegrationTest;
import com.platera.cognitive.ConversationStorage;
import com.platera.cognitive.ConversationStorage.Confirmation;
import com.platera.cognitive.ConversationStorage.Facts;
import com.platera.cognitive.ConversationStorage.Loaded;
import com.platera.cognitive.ConversationStorage.Proposal;
import com.platera.cognitive.ConversationStorage.Restriction;
import com.platera.cognitive.ConversationStorage.Turn;
import com.platera.cognitive.ConversationStorage.View;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.Executors;
import org.assertj.core.api.ThrowableAssert.ThrowingCallable;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

/** The storage rules of the conversation privacy contract, against PostgreSQL and a test clock. */
class ConversationMemoryStoreTest extends PostgresIntegrationTest {
    private static final UUID BROCCOLI = UUID.fromString("30000000-0000-4000-8000-000000000002");
    private static final Set<Restriction> ALL = Set.of(Restriction.values());
    private static final Set<Restriction> ALLERGY = Set.of(Restriction.ALLERGY);

    @Autowired
    ConversationStorage store;
    @Autowired
    ConversationRetention retention;
    @MockitoBean
    Clock clock;

    private Instant now = Instant.now().truncatedTo(ChronoUnit.SECONDS);
    private UUID owner;
    private UUID stranger;

    @BeforeEach
    void twoCustomersWithMemoryOn() {
        when(clock.instant()).thenAnswer(call -> now);
        owner = customer();
        stranger = customer();
        store.choose(owner, 0, true);
        store.choose(stranger, 0, true);
    }

    // Owner and consent

    @Test
    void aStrangerCanNeitherUseNorDetectAConversation() {
        var turn = create(owner, budget("20.00"));
        var id = turn.conversation().id();
        var loaded = new Loaded(turn.conversation(), 1);
        var confirmation = confirmation(turn);

        for (var target : List.of(id, UUID.randomUUID())) {
            refused("CONVERSATION_NOT_FOUND", () -> store.read(stranger, target));
            refused("CONVERSATION_NOT_FOUND", () -> store.beginTurn(stranger, target, 0));
            refused("CONVERSATION_NOT_FOUND", () -> store.saveProposal(stranger, target, loaded, budget("1.00")));
            refused("CONVERSATION_NOT_FOUND", () -> store.confirm(stranger, target, UUID.randomUUID(), confirmation));
            refused("CONVERSATION_NOT_FOUND", () -> store.loadForSearch(stranger, target, 0));
            refused("CONVERSATION_NOT_FOUND", () -> store.checkBeforeAnswer(stranger, target, loaded));
            refused("CONVERSATION_NOT_FOUND", () -> store.delete(stranger, target));
        }
        assertThat(store.list(stranger)).isEmpty();
        assertThat(store.read(owner, id)).isEqualTo(turn.conversation());

        // Somebody else's proposal answers like one that does not exist, and so does one from the other conversation.
        var own = create(stranger, budget("5.00")).conversation();
        refused("PROPOSAL_EXPIRED", () -> store.confirm(stranger, own.id(), UUID.randomUUID(), confirmation));
        var second = create(owner, budget("7.00")).conversation();
        refused("PROPOSAL_EXPIRED", () -> store.confirm(owner, second.id(), UUID.randomUUID(), confirmation));
        assertThat(store.confirm(owner, id, UUID.randomUUID(), confirmation).facts().budget()).isEqualTo("20.00");
    }

    @Test
    void nothingIsStoredWithoutConsent() {
        var other = customer();
        assertThat(store.setting(other)).isEqualTo(new ConversationStorage.Setting(false, 0));
        refused("CONSENT_REQUIRED", () -> store.create(other, UUID.randomUUID(), 0, budget("20.00")));
        // An older version of the choice is not consent for now.
        store.choose(owner, 1, false);
        store.choose(owner, 2, true);
        refused("CONSENT_REQUIRED", () -> store.create(owner, UUID.randomUUID(), 1, budget("20.00")));
        assertThat(rows(other) + rows(owner)).isZero();
        refused("CONVERSATION_MEMORY_VERSION_CHANGED", () -> store.choose(owner, 1, false));
        assertThat(store.choose(owner, 3, true).version()).isEqualTo(3);
    }

    @Test
    void turningMemoryOffWhilePythonWorksLeavesNothing() {
        var id = create(owner, budget("20.00")).conversation().id();
        var other = create(stranger, budget("20.00")).conversation();
        var reading = store.beginTurn(owner, id, 0);

        store.choose(owner, 1, false);
        refused("CONSENT_REQUIRED", () -> store.saveProposal(owner, id, reading, budget("30.00")));
        refused("CONSENT_REQUIRED", () -> store.checkBeforeAnswer(owner, id, reading));
        store.choose(owner, 2, true);
        refused("CONSENT_REQUIRED", () -> store.saveProposal(owner, id, reading, budget("30.00")));
        refused("CONVERSATION_NOT_FOUND", () -> store.read(owner, id));

        assertThat(rows(owner)).isZero();
        assertThat(store.read(stranger, other.id())).isEqualTo(other);
    }

    // Restrictions

    @Test
    void anAllergyStaysOpenUntilItIsAnswered() {
        var id = confirmed(budget("20.00")).id();
        assertThat(store.loadForSearch(owner, id, 1).conversation().openRestrictions()).isEmpty();

        // "Allergic to kiwi" has no code, so only the question can be kept.
        var asked = say(id, unclear(ALLERGY, "allergies.UNKNOWN"));
        assertThat(asked.outcome()).isEqualTo("NEEDS_CLARIFICATION");
        assertThat(asked.conversation().openRestrictions()).isEqualTo(ALLERGY);
        searchClosed(id);

        // Another message, and even confirming it, does not answer the question.
        var budget = say(id, budget("30.00"));
        var view = store.confirm(owner, id, UUID.randomUUID(), confirmation(budget));
        assertThat(view.facts().budget()).isEqualTo("30.00");
        assertThat(view.openRestrictions()).isEqualTo(ALLERGY);
        searchClosed(id);

        var milk = say(id, allergies(view.facts(), "milk"));
        searchClosed(id);
        view = store.confirm(owner, id, UUID.randomUUID(), confirmation(milk));
        assertThat(view.facts().allergies()).containsExactly("milk");
        assertThat(view.openRestrictions()).isEmpty();
        assertThat(store.loadForSearch(owner, id, view.revision()).conversation()).isEqualTo(view);
    }

    @Test
    void anExpiredOrReplacedAllergyProposalStillBlocksTheSearch() {
        var id = confirmed(budget("20.00")).id();
        var milk = say(id, allergies(Facts.empty(), "milk"));
        now = now.plus(Duration.ofMinutes(10));
        refused("PROPOSAL_EXPIRED", () -> store.confirm(owner, id, UUID.randomUUID(), confirmation(milk)));
        searchClosed(id);
        say(id, budget("30.00"));
        searchClosed(id);
    }

    @Test
    void aMessageThatWasNotReadOrNotUnderstoodBlocksTheSearch() {
        var id = confirmed(budget("20.00")).id();
        // Python fails: beginTurn is never followed by an answer.
        store.beginTurn(owner, id, 1);
        assertThat(store.read(owner, id).openRestrictions()).isEqualTo(ALL);
        searchClosed(id);
        // The app never got an answer, so it sends the message again with the revision it knows.
        var again = store.beginTurn(owner, id, 1);
        store.saveProposal(owner, id, again, unclear(Set.of(), "text.UNKNOWN"));
        searchClosed(id);
        // A message that is understood replaces it.
        var turn = say(id, budget("30.00"));
        assertThat(turn.conversation().openRestrictions()).isEmpty();
        // An unclear number hides no restriction.
        say(id, unclear(Set.of(), "budget.CONFLICT"));
        assertThat(store.loadForSearch(owner, id, store.read(owner, id).revision())).isNotNull();
    }

    @Test
    void droppingAnOpenRestrictionNeedsAYesAndKeepsConfirmedOnes() {
        var id = confirmed(allergies(Facts.empty(), "milk")).id();
        say(id, unclear(ALLERGY, "allergies.UNKNOWN"));
        int revision = store.read(owner, id).revision();

        refused("RESTRICTION_OPEN", () -> store.confirm(owner, id, UUID.randomUUID(),
                new Confirmation(null, revision, false, true)));
        var view = store.confirm(owner, id, UUID.randomUUID(), new Confirmation(null, revision, true, true));
        assertThat(view.openRestrictions()).isEmpty();
        assertThat(view.facts().allergies()).containsExactly("milk");
        // Nothing is open any more, so there is nothing to give up.
        refused("CONVERSATION_CHANGED", () -> store.confirm(owner, id, UUID.randomUUID(),
                new Confirmation(null, view.revision(), true, true)));
    }

    @Test
    void removingARestrictionIsRefusedWithoutTheExtraYes() {
        var start = confirmed(allergies(Facts.empty(), "milk", "eggs"));
        var id = start.id();
        // Python calls the change harmless. Java sees that "eggs" disappears.
        var fewer = say(id, allergies(Facts.empty(), "milk"));
        assertThat(fewer.proposal().changes()).singleElement()
                .satisfies(change -> assertThat(change.relaxesRestriction()).isTrue());
        var yes = confirmation(fewer);
        refused("RESTRICTION_OPEN", () -> store.confirm(owner, id, UUID.randomUUID(),
                new Confirmation(yes.proposalId(), yes.expectedRevision(), false, null)));
        assertThat(store.read(owner, id).facts()).isEqualTo(start.facts());
        assertThat(store.confirm(owner, id, UUID.randomUUID(), new Confirmation(yes.proposalId(), yes.expectedRevision(),
                true, null)).facts().allergies()).containsExactly("milk");
    }

    @Test
    void noAllergiesAfterAnUnsettledAllergyNeedsTheExtraYes() {
        var id = confirmed(budget("20.00")).id();
        say(id, unclear(ALLERGY, "allergies.UNKNOWN"));
        var none = say(id, new Proposal("PROPOSED", new Facts("20.00", null, null, null, Set.of(), Set.of(), Set.of(),
                Set.of(), "USER_STATED_NONE", Set.of()), List.of(), ALLERGY, List.of()));
        refused("RESTRICTION_OPEN", () -> store.confirm(owner, id, UUID.randomUUID(), confirmation(none)));
        assertThat(store.confirm(owner, id, UUID.randomUUID(), new Confirmation(none.proposal().id(),
                none.conversation().revision(), true, null)).openRestrictions()).isEmpty();
    }

    @Test
    void restrictionsNeverMoveToAnotherConversation() {
        var first = confirmed(allergies(Facts.empty(), "peanuts"));
        var second = create(owner, budget("20.00")).conversation();
        assertThat(second.facts()).isEqualTo(Facts.empty());
        assertThat(second.openRestrictions()).isEmpty();
        assertThat(store.read(owner, first.id()).facts().allergies()).containsExactly("peanuts");
    }

    // Messages that overlap

    @Test
    void aLateAnswerIsRefusedButItsAllergyStillCounts() {
        var id = confirmed(budget("20.00")).id();
        var slow = store.beginTurn(owner, id, 1);
        var fast = store.beginTurn(owner, id, 1);
        var saved = store.saveProposal(owner, id, fast, budget("30.00"));
        assertThat(saved.conversation().openRestrictions()).isEmpty();

        refused("CONVERSATION_CHANGED", () -> store.saveProposal(owner, id, slow, allergies(Facts.empty(), "milk")));

        var view = store.read(owner, id);
        assertThat(view.openRestrictions()).isEqualTo(ALLERGY);
        assertThat(view.facts().budget()).isEqualTo("20.00");
        refused("CONVERSATION_CHANGED", () -> store.confirm(owner, id, UUID.randomUUID(), confirmation(saved)));
        searchClosed(id);
    }

    @Test
    void aLateAnswerDoesNotOpenTheSearchForANewerMessage() {
        var id = confirmed(budget("20.00")).id();
        var slow = store.beginTurn(owner, id, 1);
        var newer = store.beginTurn(owner, id, 1);
        refused("CONVERSATION_CHANGED", () -> store.saveProposal(owner, id, slow, budget("30.00")));
        assertThat(store.read(owner, id).openRestrictions()).isEqualTo(ALL);
        assertThat(store.saveProposal(owner, id, newer, budget("40.00")).outcome()).isEqualTo("PROPOSED");
    }

    @Test
    void aConfirmationMakesOlderFactsAndSearchesStale() {
        var turn = create(owner, budget("20.00"));
        var id = turn.conversation().id();
        store.confirm(owner, id, UUID.randomUUID(), confirmation(turn));
        refused("CONVERSATION_CHANGED", () -> store.beginTurn(owner, id, 0));
        refused("CONVERSATION_CHANGED", () -> store.beginTurn(owner, id, 2));
        refused("CONVERSATION_CHANGED", () -> store.loadForSearch(owner, id, 0));

        var search = store.loadForSearch(owner, id, 1);
        store.checkBeforeAnswer(owner, id, search);
        say(id, unclear(ALLERGY, "allergies.UNKNOWN"));
        refused("CONVERSATION_CHANGED", () -> store.checkBeforeAnswer(owner, id, search));
    }

    // Time

    @Test
    void aConversationEndsAfterThirtyMinutesAndReadingDoesNotHelp() {
        var view = confirmed(budget("20.00"));
        assertThat(view.expiresAt()).isEqualTo(now.plus(Duration.ofMinutes(30)));
        now = now.plus(Duration.ofMinutes(29));
        assertThat(store.read(owner, view.id())).isEqualTo(view);
        assertThat(store.list(owner)).containsExactly(view);
        now = now.plus(Duration.ofMinutes(1));
        ended(view.id());
        // Another conversation is not affected by the clean-up.
        var alive = create(stranger, budget("20.00")).conversation();
        retention.deleteExpired();
        assertThat(rows(owner)).isZero();
        assertThat(store.read(stranger, alive.id())).isEqualTo(alive);
    }

    @Test
    void useNeverExtendsAConversationBeyondTwoHours() {
        var start = now;
        var id = confirmed(budget("20.00")).id();
        for (int i = 0; i < 5; i++) {
            now = now.plus(Duration.ofMinutes(20));
            store.loadForSearch(owner, id, 1);
        }
        now = start.plus(Duration.ofMinutes(119));
        var turn = say(id, budget("30.00"));
        assertThat(turn.conversation().expiresAt()).isEqualTo(start.plus(Duration.ofHours(2)));
        assertThat(turn.proposal().expiresAt()).isEqualTo(start.plus(Duration.ofHours(2)));
        now = start.plus(Duration.ofHours(2));
        ended(id);
    }

    @Test
    void theCleanUpRemovesExpiredProposalsAndKeysAndNothingElse() {
        var key = UUID.randomUUID();
        var turn = store.create(owner, key, 1, budget("20.00"));
        var id = turn.conversation().id();
        now = now.plus(Duration.ofMinutes(10));
        retention.deleteExpired();
        assertThat(count("conversation_proposal WHERE conversation_id", id)).isZero();
        assertThat(store.read(owner, id)).isEqualTo(turn.conversation());
        assertThat(count("conversation_used_key WHERE owner_id", owner)).isOne();
        now = now.plus(Duration.ofMinutes(110));
        retention.deleteExpired();
        assertThat(count("conversation_used_key WHERE owner_id", owner)).isZero();
        assertThat(store.setting(owner).enabled()).isTrue();
    }

    // Three at most, and retries

    @Test
    void aFourthConversationIsRefusedAndNothingIsDeleted() {
        var kept = List.of(create(owner, budget("1.00")), create(owner, budget("2.00")), create(owner, budget("3.00")));
        var key = UUID.randomUUID();
        refused("CONVERSATION_LIMIT", () -> store.create(owner, key, 1, budget("4.00")));
        assertThat(store.list(owner)).hasSize(3);
        create(stranger, budget("4.00"));

        // Nothing was created, so after making room the same key counts as new.
        store.delete(owner, kept.get(1).conversation().id());
        assertThat(store.create(owner, key, 1, budget("4.00")).conversation().revision()).isZero();
        // Expired ones make room by themselves.
        now = now.plus(Duration.ofMinutes(30));
        create(owner, budget("5.00"));
        assertThat(store.list(owner)).hasSize(1);
    }

    @Test
    void fourCreatesAtOnceLeaveThree() throws Exception {
        var results = together(List.of(() -> create(owner, budget("1.00")), () -> create(owner, budget("2.00")),
                () -> create(owner, budget("3.00")), () -> create(owner, budget("4.00"))));
        assertThat(results).filteredOn(Turn.class::isInstance).hasSize(3);
        assertThat(results).filteredOn(Throwable.class::isInstance).singleElement()
                .satisfies(problem -> assertThat((Throwable) problem).hasMessage("CONVERSATION_LIMIT"));
        assertThat(store.list(owner)).hasSize(3);
    }

    @Test
    void theSameCreateTwiceAtOnceMakesOne() throws Exception {
        var key = UUID.randomUUID();
        Callable<Object> create = () -> store.create(owner, key, 1, budget("1.00"));
        var results = together(List.of(create, create));
        assertThat(results).allMatch(Turn.class::isInstance);
        assertThat(results.get(0)).isEqualTo(results.get(1));
        assertThat(store.list(owner)).hasSize(1);
    }

    @Test
    void aLateCreateNeverBringsADeletedConversationBack() {
        var key = UUID.randomUUID();
        assertThat(store.replayCreate(owner, key)).isNull();
        var turn = store.create(owner, key, 1, budget("20.00"));
        assertThat(store.replayCreate(owner, key)).isEqualTo(turn);
        assertThat(store.replayCreate(stranger, key)).isNull();

        store.delete(owner, turn.conversation().id());
        refused("CONVERSATION_NOT_FOUND", () -> store.replayCreate(owner, key));
        refused("CONVERSATION_NOT_FOUND", () -> store.create(owner, key, 1, budget("20.00")));
        refused("CONVERSATION_NOT_FOUND", () -> store.delete(owner, turn.conversation().id()));
        assertThat(store.list(owner)).isEmpty();
    }

    @Test
    void confirmingTwiceCountsOnce() {
        var createKey = UUID.randomUUID();
        var turn = store.create(owner, createKey, 1, budget("20.00"));
        var id = turn.conversation().id();
        var key = UUID.randomUUID();
        var view = store.confirm(owner, id, key, confirmation(turn));
        assertThat(view.revision()).isOne();
        assertThat(store.confirm(owner, id, key, confirmation(turn))).isEqualTo(view);

        refused("CONVERSATION_CHANGED", () -> store.confirm(owner, id, UUID.randomUUID(), confirmation(turn)));
        refused("IDEMPOTENCY_CONFLICT", () -> store.confirm(owner, id, createKey, confirmation(turn)));
        refused("IDEMPOTENCY_CONFLICT", () -> store.confirm(owner, id, key,
                new Confirmation(UUID.randomUUID(), 0, false, null)));
        refused("IDEMPOTENCY_CONFLICT", () -> store.confirm(owner, id, key, new Confirmation(null, 0, true, true)));
        refused("IDEMPOTENCY_CONFLICT", () -> store.create(owner, key, 1, budget("20.00")));
        say(id, budget("30.00"));
        refused("CONVERSATION_CHANGED", () -> store.confirm(owner, id, key, confirmation(turn)));
    }

    @Test
    void twoConfirmationsOrADeleteAtOnceApplyOnlyOneAfterTheOther() throws Exception {
        var turn = create(owner, budget("20.00"));
        var id = turn.conversation().id();
        Callable<Object> confirm = () -> store.confirm(owner, id, UUID.randomUUID(), confirmation(turn));
        var results = together(List.of(confirm, confirm));
        assertThat(results).filteredOn(View.class::isInstance).hasSize(1);
        assertThat(store.read(owner, id).revision()).isOne();

        var next = say(id, budget("30.00"));
        together(List.of(() -> store.confirm(owner, id, UUID.randomUUID(), confirmation(next)), () -> {
            store.delete(owner, id);
            return "deleted";
        }));
        ended(id);
        assertThat(rows(owner)).isZero();
    }

    // What the database accepts

    @Test
    void theDatabaseItselfRefusesFreeTextAndAFourthPlace() {
        var id = create(owner, budget("20.00")).conversation().id();
        for (var wrong : List.of("allergies = '{kiwi}', allergy_statement = 'REPORTED'", "allergies = '{milk}'",
                "allergies = ARRAY[NULL]::text[], allergy_statement = 'REPORTED'", "diets = '{my religion}'",
                "allergy_statement = 'my son is allergic'", "open_restrictions = '{note}'", "place = 4", "days = 4",
                "required_ingredient_ids = ARRAY[NULL]::uuid[]", "expires_at = created_at + interval '121 minutes'")) {
            assertThatThrownBy(() -> jdbc.update("UPDATE conversation SET " + wrong + " WHERE id = ?", id))
                    .as(wrong).isInstanceOf(DataIntegrityViolationException.class);
        }
        // Text columns are limited to fixed words, and none is open JSON.
        assertThat(jdbc.queryForList("""
                SELECT table_name || '.' || column_name FROM information_schema.columns
                WHERE table_name LIKE 'conversation%' AND domain_name IS NULL
                  AND data_type IN ('text', 'character varying', 'json', 'jsonb', 'bytea', 'ARRAY')
                """, String.class)).containsExactlyInAnyOrder("conversation.allergy_statement",
                "conversation_proposal.allergy_statement", "conversation_used_key.operation");
        assertThat(jdbc.queryForList("""
                SELECT column_name FROM information_schema.columns WHERE table_name = 'conversation_used_key'
                """, String.class)).containsExactlyInAnyOrder("owner_id", "idempotency_key", "operation",
                "conversation_id", "proposal_id", "result_revision", "expires_at");
    }

    @Test
    void anUnknownIngredientIsNotStored() {
        var id = confirmed(budget("20.00")).id();
        var reading = store.beginTurn(owner, id, 1);
        refused("CONVERSATION_UNAVAILABLE", () -> store.saveProposal(owner, id, reading, wanting(UUID.randomUUID())));
        // Not saved, so the message still counts as unread.
        searchClosed(id);
        assertThat(say(id, wanting(BROCCOLI)).proposal().changes()).singleElement()
                .satisfies(change -> assertThat(change.after()).isEqualTo(List.of(BROCCOLI.toString())));
    }

    private UUID customer() {
        var id = UUID.randomUUID();
        jdbc.update("INSERT INTO app_user (id, email, role) VALUES (?, ?, 'CUSTOMER')", id, id + "@example.invalid");
        return id;
    }

    private Turn create(UUID customer, Proposal proposal) {
        return store.create(customer, UUID.randomUUID(), 1, proposal);
    }

    private View confirmed(Proposal proposal) {
        var turn = create(owner, proposal);
        return store.confirm(owner, turn.conversation().id(), UUID.randomUUID(), confirmation(turn));
    }

    private Turn say(UUID id, Proposal answer) {
        return store.saveProposal(owner, id, store.beginTurn(owner, id, store.read(owner, id).revision()), answer);
    }

    private void searchClosed(UUID id) {
        refused("RESTRICTION_OPEN", () -> store.loadForSearch(owner, id, store.read(owner, id).revision()));
    }

    private void ended(UUID id) {
        refused("CONVERSATION_NOT_FOUND", () -> store.read(owner, id));
        refused("CONVERSATION_NOT_FOUND", () -> store.beginTurn(owner, id, 1));
        refused("CONVERSATION_NOT_FOUND", () -> store.loadForSearch(owner, id, 1));
        refused("CONVERSATION_NOT_FOUND", () -> store.delete(owner, id));
        assertThat(store.list(owner)).isEmpty();
    }

    private int rows(UUID customer) {
        return count("conversation WHERE owner_id", customer)
                + count("conversation_proposal p JOIN conversation c ON c.id = p.conversation_id WHERE c.owner_id", customer);
    }

    private int count(String where, UUID value) {
        return jdbc.queryForObject("SELECT count(*) FROM " + where + " = ?", Integer.class, value);
    }

    private static List<Object> together(List<Callable<Object>> calls) throws Exception {
        var start = new CyclicBarrier(calls.size());
        try (var threads = Executors.newFixedThreadPool(calls.size())) {
            var running = new ArrayList<java.util.concurrent.Future<Object>>();
            for (var call : calls) {
                running.add(threads.submit(() -> {
                    start.await();
                    var result = new Object[1];
                    var problem = catchThrowable(() -> result[0] = call.call());
                    return problem == null ? result[0] : problem;
                }));
            }
            var results = new ArrayList<Object>();
            for (var result : running) results.add(result.get());
            return results;
        }
    }

    private static void refused(String code, ThrowingCallable call) {
        assertThatThrownBy(call).isInstanceOf(ConversationStorage.Rejected.class).hasMessage(code);
    }

    private static Confirmation confirmation(Turn turn) {
        return new Confirmation(turn.proposal().id(), turn.conversation().revision(), false, null);
    }

    private static Proposal budget(String amount) {
        return proposed(new Facts(amount, null, null, null, Set.of(), Set.of(), Set.of(), Set.of(), "UNPROVIDED", Set.of()),
                Set.of());
    }

    private static Proposal wanting(UUID ingredient) {
        return proposed(new Facts("20.00", null, null, null, Set.of(), Set.of(), Set.of(ingredient), Set.of(),
                "UNPROVIDED", Set.of()), Set.of());
    }

    private static Proposal allergies(Facts from, String... codes) {
        return proposed(new Facts(from.budget(), null, null, null, Set.of(), Set.of(), Set.of(), Set.of(), "REPORTED",
                Set.of(codes)), ALLERGY);
    }

    private static Proposal proposed(Facts facts, Set<Restriction> open) {
        return new Proposal("PROPOSED", facts, List.of(), open, List.of());
    }

    private static Proposal unclear(Set<Restriction> open, String reason) {
        return new Proposal("NEEDS_CLARIFICATION", Facts.empty(), List.of(), open, List.of(reason));
    }
}
