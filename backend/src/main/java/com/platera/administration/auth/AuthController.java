package com.platera.administration.auth;

import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

/** {@code registerCustomer}, {@code login} and {@code getProfile} from the business contract. */
@RestController
public class AuthController {
    private final AuthService auth;

    public AuthController(AuthService auth) {
        this.auth = auth;
    }

    @PostMapping("/api/v1/auth/register")
    ResponseEntity<AuthDtos.Profile> register(@Valid @RequestBody AuthDtos.Credentials credentials) {
        var account = auth.registerCustomer(credentials.email(), credentials.password());
        return ResponseEntity.status(HttpStatus.CREATED).body(AuthDtos.Profile.of(account));
    }

    @PostMapping("/api/v1/auth/login")
    AuthDtos.Session login(@Valid @RequestBody AuthDtos.Credentials credentials) {
        return auth.signIn(credentials.email(), credentials.password());
    }

    @GetMapping("/api/v1/users/me")
    AuthDtos.Profile profile(@AuthenticationPrincipal AuthenticatedUser user) {
        return auth.profile(user);
    }
}
