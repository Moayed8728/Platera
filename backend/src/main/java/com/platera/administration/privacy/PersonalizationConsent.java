package com.platera.administration.privacy;

/**
 * One customer's consent to learn from recommendation feedback, as in {@code /api/v1/cognitive-preferences}
 * (CORE-005 D22 and D23). Consent starts off, and using the assistant never turns it on.
 *
 * <p>These are the rules only; nothing is stored here. The provider keeps one row for each customer. In one
 * transaction it locks that row, applies a method below and, when {@link #erasesLearningOf} is true, deletes the
 * customer's learned state and retained feedback events.
 *
 * @param version increases with every opt-in, opt-out and reset; work started under an older version is discarded
 * @param hasLearnedState whether learned preferences exist; always false without consent
 */
public record PersonalizationConsent(boolean enabled, int version, boolean hasLearnedState) {
    public PersonalizationConsent {
        if (version < 0 || hasLearnedState && !enabled) {
            throw new IllegalArgumentException("Learned state needs consent, and versions start at zero");
        }
    }

    /** A customer who was never asked. */
    public static PersonalizationConsent notGiven() {
        return new PersonalizationConsent(false, 0, false);
    }

    /** Opting in starts without learned state; opting out erases it. Repeating the current choice changes nothing. */
    public PersonalizationConsent choose(int expectedVersion, boolean consent) {
        requireCurrent(expectedVersion);
        return consent == enabled ? this : new PersonalizationConsent(consent, Math.addExact(version, 1), false);
    }

    /** Erases what was learned and keeps the choice. */
    public PersonalizationConsent reset(int expectedVersion) {
        requireCurrent(expectedVersion);
        return new PersonalizationConsent(enabled, Math.addExact(version, 1), false);
    }

    /** Call before storing a feedback event. Without consent the event must not be stored at all. */
    public void requireLearningAllowed() {
        if (!enabled) {
            throw new Refused(Reason.CONSENT_REQUIRED);
        }
    }

    /** Records a learning result. {@code startedAt} is the version read when that work began. */
    public PersonalizationConsent learned(int startedAt) {
        requireLearningAllowed();
        requireCurrent(startedAt);
        return new PersonalizationConsent(true, version, true);
    }

    /** False means neutral ranking: the same result as for a customer who never gave feedback. */
    public boolean mayPersonalize() {
        return enabled && hasLearnedState;
    }

    /** True when moving from {@code before} to this state requires deleting learned state and feedback events. */
    public boolean erasesLearningOf(PersonalizationConsent before) {
        return version != before.version;
    }

    private void requireCurrent(int expectedVersion) {
        if (expectedVersion != version) {
            throw new Refused(Reason.VERSION_CHANGED);
        }
    }

    /** Both are answered with 409. */
    public enum Reason { CONSENT_REQUIRED, VERSION_CHANGED }

    public static final class Refused extends RuntimeException {
        private final Reason reason;

        private Refused(Reason reason) {
            super(reason.name(), null, false, false);
            this.reason = reason;
        }

        public Reason reason() {
            return reason;
        }
    }
}
