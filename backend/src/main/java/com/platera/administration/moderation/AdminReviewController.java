package com.platera.administration.moderation;

import com.platera.administration.audit.AuditLog;
import com.platera.administration.audit.AuditLog.EventPage;
import com.platera.administration.auth.AuthenticatedUser;
import com.platera.administration.moderation.ListingModerationService.Decision;
import com.platera.administration.moderation.ListingModerationService.ListingPage;
import com.platera.administration.moderation.ListingModerationService.Moderation;
import com.platera.administration.moderation.ListingModerationService.ModerationChange;
import com.platera.administration.report.AdminOverviewService;
import com.platera.administration.report.AdminOverviewService.Overview;
import com.platera.administration.report.AdminStatisticsService;
import com.platera.administration.report.AdminStatisticsService.Statistics;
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

/** Listing moderation, the audit log, the overview and order counts. Admin-only through {@code /api/v1/admin/**}. */
@RestController
@RequestMapping("/api/v1/admin")
public class AdminReviewController {
    private final ListingModerationService moderation;
    private final AuditLog audit;
    private final AdminOverviewService overview;
    private final AdminStatisticsService statistics;

    public AdminReviewController(ListingModerationService moderation, AuditLog audit, AdminOverviewService overview,
            AdminStatisticsService statistics) {
        this.moderation = moderation;
        this.audit = audit;
        this.overview = overview;
        this.statistics = statistics;
    }

    @GetMapping("/listings")
    ListingPage listings(
            @RequestParam(required = false) Moderation moderation,
            @RequestParam(defaultValue = "0") @Min(0) int page,
            @RequestParam(defaultValue = "20") @Min(1) @Max(100) int size) {
        return this.moderation.list(moderation, page, size);
    }

    @PatchMapping("/listings/{listingId}/moderation")
    Decision moderate(
            @PathVariable UUID listingId,
            @Valid @RequestBody ModerationChange change,
            @AuthenticationPrincipal AuthenticatedUser admin) {
        return moderation.moderate(listingId, change, admin);
    }

    @GetMapping("/audit")
    EventPage audit(
            @RequestParam(defaultValue = "0") @Min(0) int page,
            @RequestParam(defaultValue = "20") @Min(1) @Max(100) int size) {
        return audit.recent(page, size);
    }

    @GetMapping("/overview")
    Overview overview() {
        return overview.overview();
    }

    @GetMapping("/statistics")
    Statistics statistics() {
        return statistics.statistics();
    }
}
