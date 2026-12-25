package com.platera.administration.merchant;

import com.platera.administration.account.MerchantApproval;
import com.platera.administration.account.UserAccount;
import com.platera.administration.account.UserAccountRepository;
import com.platera.administration.audit.AuditLog;
import com.platera.administration.audit.AuditLog.Action;
import com.platera.administration.audit.AuditLog.SubjectType;
import com.platera.administration.auth.AuthenticatedUser;
import com.platera.administration.merchant.MerchantApprovalDtos.ApprovalChange;
import com.platera.administration.merchant.MerchantApprovalDtos.Decision;
import com.platera.administration.merchant.MerchantApprovalDtos.MerchantPage;
import com.platera.administration.merchant.MerchantApprovalDtos.Outcome;
import com.platera.administration.merchant.MerchantApprovalDtos.MerchantSummary;
import com.platera.administration.web.ProblemException;
import java.time.Clock;
import java.util.List;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.core.TypedPropertyPath;
import org.springframework.data.domain.Sort;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Administrator review of merchant applications. Callers are already verified as ADMIN by the security chain. */
@Service
public class MerchantApprovalService {
    private static final Sort OLDEST_FIRST = Sort.by(
            TypedPropertyPath.path(UserAccount::getCreatedAt), TypedPropertyPath.path(UserAccount::getId));

    private final UserAccountRepository accounts;
    private final AuditLog audit;
    private final Clock clock;

    @Autowired
    public MerchantApprovalService(UserAccountRepository accounts, AuditLog audit) {
        this(accounts, audit, Clock.systemUTC());
    }

    MerchantApprovalService(UserAccountRepository accounts, AuditLog audit, Clock clock) {
        this.accounts = accounts;
        this.audit = audit;
        this.clock = clock;
    }

    @Transactional(readOnly = true)
    public MerchantPage list(MerchantApproval approval, int page, int size) {
        var request = PageRequest.of(page, size, OLDEST_FIRST);
        if (request.getOffset() > Integer.MAX_VALUE) {
            // JPA cannot skip this many rows; answer an empty page like the other administrator lists.
            var total = accounts.findMerchants(approval, PageRequest.of(0, 1, OLDEST_FIRST)).getTotalElements();
            return new MerchantPage(List.of(), page, size, total);
        }
        var result = accounts.findMerchants(approval, request);
        return new MerchantPage(
                result.map(MerchantSummary::of).getContent(), page, size, result.getTotalElements());
    }

    @Transactional
    public Decision decide(UUID merchantId, ApprovalChange change, AuthenticatedUser admin) {
        var merchant = accounts.findByIdForUpdate(merchantId)
                .filter(account -> account.getMerchantApproval() != null)
                .orElseThrow(() -> new ProblemException(
                        HttpStatus.NOT_FOUND, "MERCHANT_NOT_FOUND", "No merchant application has this id."));
        if (merchant.getMerchantApproval() != MerchantApproval.PENDING) {
            throw new ProblemException(HttpStatus.CONFLICT, "ALREADY_DECIDED",
                    "This merchant application has already been decided.");
        }
        var now = clock.instant();
        merchant.decideMerchantApproval(change.status().toApproval(), change.reason(), admin.id(), now);
        audit.record(admin.id(),
                change.status() == Outcome.APPROVED ? Action.MERCHANT_APPROVED : Action.MERCHANT_REJECTED,
                SubjectType.MERCHANT, merchant.getId(), change.reason(), now);
        return new Decision(merchant.getId(), now, change.status().name());
    }
}
