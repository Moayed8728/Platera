package com.platera.administration.merchant;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.platera.administration.account.MerchantApproval;
import com.platera.administration.account.UserAccount;
import com.platera.administration.audit.AuditLog;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.time.Instant;
import java.util.List;
import java.util.UUID;

/** Bodies for the administrator merchant-approval endpoints (ApprovalChange, Decision, MerchantPage). */
public final class MerchantApprovalDtos {
    private MerchantApprovalDtos() {}

    public enum Outcome {
        APPROVED,
        REJECTED;

        MerchantApproval toApproval() {
            return MerchantApproval.valueOf(name());
        }
    }

    /** Contract schema ApprovalChange. The reason is shown to the merchant and kept for audit. */
    public record ApprovalChange(
            @NotNull Outcome status,
            @NotBlank @Size(max = 500) @Pattern(regexp = AuditLog.STORABLE_REASON) String reason) {
        public ApprovalChange {
            reason = reason == null ? null : reason.strip();
        }
    }

    /** Contract schema Decision. */
    public record Decision(UUID subjectId, Instant updatedAt, String status) {}

    @JsonInclude(JsonInclude.Include.NON_NULL)
    public record MerchantSummary(
            UUID id, String email, MerchantApproval approval, Instant registeredAt, String decisionReason,
            Instant decidedAt) {
        static MerchantSummary of(UserAccount account) {
            return new MerchantSummary(account.getId(), account.getEmail(), account.getMerchantApproval(),
                    account.getCreatedAt(), account.getMerchantDecisionReason(), account.getMerchantDecidedAt());
        }
    }

    public record MerchantPage(List<MerchantSummary> items, int page, int size, long total) {}
}
