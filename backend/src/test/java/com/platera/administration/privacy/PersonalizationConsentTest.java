package com.platera.administration.privacy;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatIllegalArgumentException;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.platera.administration.privacy.PersonalizationConsent.Reason;
import com.platera.administration.privacy.PersonalizationConsent.Refused;
import org.junit.jupiter.api.Test;

class PersonalizationConsentTest {
    private final PersonalizationConsent never = PersonalizationConsent.notGiven();
    private final PersonalizationConsent optedIn = never.choose(0, true);
    private final PersonalizationConsent learned = optedIn.learned(1);

    @Test
    void startsOffNeutralAndRefusesFeedback() {
        assertThat(never).isEqualTo(new PersonalizationConsent(false, 0, false));
        assertThat(never.mayPersonalize()).isFalse();
        refused(never::requireLearningAllowed, Reason.CONSENT_REQUIRED);
        refused(() -> never.learned(0), Reason.CONSENT_REQUIRED);
    }

    @Test
    void optingInAllowsLearningButStartsCold() {
        optedIn.requireLearningAllowed();
        assertThat(optedIn.mayPersonalize()).isFalse();
        assertThat(learned.mayPersonalize()).isTrue();
        assertThat(learned.erasesLearningOf(optedIn)).isFalse();
    }

    @Test
    void optingOutErasesAndOptingInAgainDoesNotBringItBack() {
        var out = learned.choose(1, false);
        assertThat(out).isEqualTo(new PersonalizationConsent(false, 2, false));
        assertThat(out.erasesLearningOf(learned)).isTrue();
        refused(out::requireLearningAllowed, Reason.CONSENT_REQUIRED);
        assertThat(out.choose(2, true).mayPersonalize()).isFalse();
    }

    @Test
    void resetErasesButKeepsTheChoice() {
        var reset = learned.reset(1);
        assertThat(reset).isEqualTo(new PersonalizationConsent(true, 2, false));
        assertThat(reset.erasesLearningOf(learned)).isTrue();
        assertThat(never.reset(0).enabled()).isFalse();
    }

    @Test
    void learningThatStartedBeforeAResetOrOptOutIsDiscarded() {
        refused(() -> learned.reset(1).learned(1), Reason.VERSION_CHANGED);
        refused(() -> learned.choose(1, false).choose(2, true).learned(1), Reason.VERSION_CHANGED);
    }

    @Test
    void staleScreensCannotChangeTheChoiceAndRepeatsChangeNothing() {
        refused(() -> learned.choose(0, false), Reason.VERSION_CHANGED);
        refused(() -> learned.reset(0), Reason.VERSION_CHANGED);
        assertThat(learned.choose(1, true)).isSameAs(learned);
    }

    @Test
    void learnedStateWithoutConsentCannotExist() {
        assertThatIllegalArgumentException().isThrownBy(() -> new PersonalizationConsent(false, 3, true));
        assertThatIllegalArgumentException().isThrownBy(() -> new PersonalizationConsent(true, -1, false));
    }

    private static void refused(org.assertj.core.api.ThrowableAssert.ThrowingCallable action, Reason reason) {
        assertThatThrownBy(action).isInstanceOfSatisfying(Refused.class,
                refusal -> assertThat(refusal.reason()).isEqualTo(reason));
    }
}
