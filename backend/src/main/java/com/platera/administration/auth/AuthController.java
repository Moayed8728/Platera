package com.platera.administration.auth;

import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/** {@code registerCustomer}, {@code registerMerchant}, {@code login} and the caller's own profile. */
@RestController
@RequestMapping("/api/v1")
public class AuthController {
    private final AuthService auth;

    public AuthController(AuthService auth) {
        this.auth = auth;
    }

    @PostMapping("/auth/register")
    ResponseEntity<AuthDtos.Profile> register(@Valid @RequestBody AuthDtos.Credentials credentials) {
        var account = auth.registerCustomer(credentials.email(), credentials.password());
        return ResponseEntity.status(HttpStatus.CREATED).body(AuthDtos.Profile.of(account));
    }

    @PostMapping("/auth/register/merchant")
    ResponseEntity<AuthDtos.Profile> registerMerchant(@Valid @RequestBody AuthDtos.Credentials credentials) {
        var account = auth.registerMerchant(credentials.email(), credentials.password());
        return ResponseEntity.status(HttpStatus.CREATED).body(AuthDtos.Profile.of(account));
    }

    @PostMapping("/auth/login")
    AuthDtos.Session login(@Valid @RequestBody AuthDtos.Credentials credentials) {
        return auth.signIn(credentials.email(), credentials.password());
    }

    @GetMapping("/users/me")
    AuthDtos.Profile profile(@AuthenticationPrincipal AuthenticatedUser user) {
        return auth.profile(user);
    }

    @PatchMapping("/users/me")
    AuthDtos.Profile updateProfile(
            @AuthenticationPrincipal AuthenticatedUser user, @RequestBody AuthDtos.ProfileChange change) {
        return auth.updateProfile(user, change);
    }

    @PostMapping("/users/me/password")
    ResponseEntity<Void> changePassword(
            @AuthenticationPrincipal AuthenticatedUser user, @Valid @RequestBody AuthDtos.PasswordChange change) {
        auth.changePassword(user, change.currentPassword(), change.newPassword());
        return ResponseEntity.noContent().build();
    }
}
