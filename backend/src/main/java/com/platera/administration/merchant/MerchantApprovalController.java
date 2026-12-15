package com.platera.administration.merchant;

import com.platera.administration.account.MerchantApproval;
import com.platera.administration.auth.AuthenticatedUser;
import com.platera.administration.merchant.MerchantApprovalDtos.ApprovalChange;
import com.platera.administration.merchant.MerchantApprovalDtos.Decision;
import com.platera.administration.merchant.MerchantApprovalDtos.MerchantPage;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import java.util.UUID;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** {@code listMerchants} and {@code decideMerchantApproval}. Admin-only through {@code /api/v1/admin/**}. */
@RestController
@RequestMapping("/api/v1/admin/merchants")
public class MerchantApprovalController {
    private final MerchantApprovalService approvals;

    public MerchantApprovalController(MerchantApprovalService approvals) {
        this.approvals = approvals;
    }

    @GetMapping
    MerchantPage list(
            @RequestParam(defaultValue = "PENDING") MerchantApproval approval,
            @RequestParam(defaultValue = "0") @Min(0) int page,
            @RequestParam(defaultValue = "20") @Min(1) @Max(100) int size) {
        return approvals.list(approval, page, size);
    }

    @PatchMapping("/{userId}/approval")
    Decision decide(
            @PathVariable UUID userId,
            @Valid @RequestBody ApprovalChange change,
            @AuthenticationPrincipal AuthenticatedUser admin) {
        return approvals.decide(userId, change, admin);
    }
}
