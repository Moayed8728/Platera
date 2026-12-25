package com.platera.administration.users;

import com.platera.administration.account.AccountStatus;
import com.platera.administration.account.Role;
import com.platera.administration.auth.AuthenticatedUser;
import com.platera.administration.users.AccountStatusService.StatusChange;
import com.platera.administration.users.AdminUserDirectory.UserDetail;
import com.platera.administration.users.AdminUserDirectory.UserPage;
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

/** Account directory and audited enable/disable. Admin-only through {@code /api/v1/admin/**}. */
@RestController
@RequestMapping("/api/v1/admin/users")
public class AdminUserController {
    private final AdminUserDirectory directory;
    private final AccountStatusService statuses;

    public AdminUserController(AdminUserDirectory directory, AccountStatusService statuses) {
        this.directory = directory;
        this.statuses = statuses;
    }

    @GetMapping
    UserPage list(
            @RequestParam(required = false) Role role,
            @RequestParam(required = false) AccountStatus status,
            @RequestParam(name = "q", required = false) String query,
            @RequestParam(defaultValue = "0") @Min(0) int page,
            @RequestParam(defaultValue = "20") @Min(1) @Max(100) int size) {
        return directory.list(role, status, query, page, size);
    }

    @GetMapping("/{userId}")
    UserDetail detail(@PathVariable UUID userId) {
        return directory.detail(userId);
    }

    @PatchMapping("/{userId}/status")
    UserDetail changeStatus(
            @PathVariable UUID userId,
            @Valid @RequestBody StatusChange change,
            @AuthenticationPrincipal AuthenticatedUser admin) {
        return statuses.change(userId, change, admin);
    }
}
