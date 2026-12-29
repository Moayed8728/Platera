package com.platera.cognitive;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import com.platera.administration.account.Role;
import com.platera.administration.auth.AuthenticatedUser;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Instant;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.mock.web.MockHttpServletRequest;

class ConversationControllerTest {
    final ConversationStorage store = mock(ConversationStorage.class);
    final ConversationPolicyClient policy = mock(ConversationPolicyClient.class);
    final AuthenticatedUser owner = new AuthenticatedUser(UUID.randomUUID(), Role.CUSTOMER, false);
    final UUID id = UUID.randomUUID();

    @SuppressWarnings("unchecked")
    ConversationController controller() {
        var provider = mock(ObjectProvider.class);
        when(provider.getIfAvailable()).thenReturn(store);
        return new ConversationController(provider, policy, new RequestLimits(Clock.systemUTC()));
    }
    MockHttpServletRequest body(String json) {
        var request = new MockHttpServletRequest();
        request.setContent(json.getBytes(StandardCharsets.UTF_8));
        return request;
    }
    @Test void invalidTextDoesNotStartATurn() {
        for (var text : List.of(" ", "x".repeat(501))) {
            assertThrows(CognitiveRequest.Problem.class, () -> controller().turn(owner, id,
                    body("{\"text\":\"" + text + "\",\"expectedRevision\":2}")));
        }
        verifyNoInteractions(store, policy);
    }
    @Test void failedPythonKeepsStorageGateAndNeverSaves() {
        var before = new ConversationStorage.Loaded(new ConversationStorage.View(id, 2,
                Instant.now().plusSeconds(60), ConversationStorage.Facts.empty(), Set.of()), 1);
        when(store.beginTurn(owner.id(), id, 2)).thenReturn(before);
        when(policy.propose(any(), any())).thenThrow(new RecommendationClient.Failure("SERVICE_UNAVAILABLE"));
        assertThrows(RecommendationClient.Failure.class, () -> controller().turn(owner, id,
                body("{\"text\":\"allergic to kiwi\",\"expectedRevision\":2}")));
        verify(store).beginTurn(owner.id(), id, 2);
        verify(store, never()).saveProposal(any(), any(), any(), any());
    }
    @Test void responseUsesPostPythonVersionCheckInStorage() {
        var before = new ConversationStorage.Loaded(new ConversationStorage.View(id, 2,
                Instant.now().plusSeconds(60), ConversationStorage.Facts.empty(), Set.of()), 1);
        var proposal = new ConversationStorage.Proposal("NEEDS_CLARIFICATION", before.conversation().facts(),
                List.of(), Set.of(ConversationStorage.Restriction.ALLERGY), List.of("allergies.UNKNOWN"));
        when(store.beginTurn(owner.id(), id, 2)).thenReturn(before);
        when(policy.propose(any(), any())).thenReturn(proposal);
        when(store.saveProposal(owner.id(), id, before, proposal))
                .thenThrow(new CognitiveRequest.Problem(org.springframework.http.HttpStatus.CONFLICT, "CONVERSATION_CHANGED"));
        var error = assertThrows(CognitiveRequest.Problem.class, () -> controller().turn(owner, id,
                body("{\"text\":\"allergic to kiwi\",\"expectedRevision\":2}")));
        assertEquals("CONVERSATION_CHANGED", error.getMessage());
    }
    @Test void nonCustomersNeverReachStorage() {
        var admin = new AuthenticatedUser(UUID.randomUUID(), Role.ADMIN, false);
        assertThrows(CognitiveRequest.Problem.class, () -> controller().delete(admin, id));
        verifyNoInteractions(store);
    }
    @Test void dropRestrictionNeedsSeparateSafetyConfirmation() {
        assertThrows(CognitiveRequest.Problem.class, () -> controller().confirm(owner, id, UUID.randomUUID(),
                body("{\"expectedRevision\":2,\"dropOpenRestriction\":true,\"acceptSafetyChange\":false}")));
        verifyNoInteractions(store);
    }
    @Test void createReplaySkipsPythonAndRetainsOriginalIdentity() {
        var key = UUID.randomUUID();
        var replay = new ConversationStorage.Turn("UNCHANGED", null, null, List.of());
        when(store.replayCreate(owner.id(), key)).thenReturn(replay);
        assertSame(replay, controller().create(owner, key,
                body("{\"text\":\"RM20\",\"consentVersion\":1}")).getBody());
        verifyNoInteractions(policy);
    }
}
