package com.platera.core.config;

import com.platera.administration.account.Role;
import com.platera.administration.auth.AccountJwtAuthenticationConverter;
import com.platera.administration.auth.AuthenticatedUser;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.access.AccessDeniedHandler;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;
import org.springframework.web.filter.CorsFilter;

/**
 * Stateless bearer-token security. Routes are denied unless listed here; a module opens its routes in this file with
 * the lead's review when it adds endpoints. Java enforces every permission regardless of what the client shows.
 */
@Configuration(proxyBeanMethods = false)
@EnableWebSecurity
public class SecurityConfiguration {
    private static final String HEALTH = "/api/v1/health";
    private static final String READINESS = HEALTH + "/ready";

    /**
     * Customer cognitive operations in docs/contracts that declare {@code x-required-role: customer}. The role rule is
     * in place before the providers: until a controller exists, a customer gets 404 and everyone else is refused.
     */
    private static final String[] CUSTOMER_COGNITIVE = {
            "/api/v1/recommendations/**", "/api/v1/ingredients/*/substitutions", "/api/v1/ingredient-recognitions/**",
            "/api/v1/pantry/**", "/api/v1/meal-plan-snapshots", "/api/v1/meal-plans/**",
            "/api/v1/cognitive-preferences", "/api/v1/conversation-memory", "/api/v1/conversations/**"
    };

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http, AccountJwtAuthenticationConverter accounts)
            throws Exception {
        AuthenticationEntryPoint unauthenticated = (request, response, failure) -> {
            response.setHeader(HttpHeaders.WWW_AUTHENTICATE, "Bearer");
            writeProblem(response, HttpServletResponse.SC_UNAUTHORIZED, "Unauthorized", "UNAUTHENTICATED",
                    "Sign in to continue.");
        };
        AccessDeniedHandler forbidden = (request, response, failure) -> writeProblem(
                response, HttpServletResponse.SC_FORBIDDEN, "Forbidden", "FORBIDDEN",
                "Your account cannot perform this action.");
        return http
                .cors(Customizer.withDefaults())
                .addFilterAfter(new RequestGuard(), CorsFilter.class)
                .csrf(AbstractHttpConfigurer::disable)
                .requestCache(AbstractHttpConfigurer::disable)
                .httpBasic(AbstractHttpConfigurer::disable)
                .formLogin(AbstractHttpConfigurer::disable)
                .sessionManagement(session -> session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .oauth2ResourceServer(resource -> resource
                        .jwt(jwt -> jwt.jwtAuthenticationConverter(accounts))
                        .authenticationEntryPoint(unauthenticated)
                        .accessDeniedHandler(forbidden))
                .exceptionHandling(errors -> errors
                        .authenticationEntryPoint(unauthenticated)
                        .accessDeniedHandler(forbidden))
                .authorizeHttpRequests(routes -> routes
                        .requestMatchers(HttpMethod.GET, HEALTH, READINESS).permitAll()
                        .requestMatchers(HttpMethod.GET, "/api/v1/stores", "/api/v1/stores/*/listings",
                                "/api/v1/stores/*/pickup-slots", "/api/v1/listings", "/api/v1/listings/*").permitAll()
                        // Declared public in docs/contracts; 404 until a provider exists.
                        .requestMatchers(HttpMethod.GET, "/api/v1/listings/*/availability", "/api/v1/recipes/*")
                                .permitAll()
                        .requestMatchers(HttpMethod.POST, "/api/v1/auth/register", "/api/v1/auth/register/merchant",
                                "/api/v1/auth/login").permitAll()
                        .requestMatchers("/error").permitAll()
                        .requestMatchers(HttpMethod.GET, "/api/v1/users/me").authenticated()
                        .requestMatchers(HttpMethod.PATCH, "/api/v1/users/me").authenticated()
                        .requestMatchers(HttpMethod.POST, "/api/v1/users/me/password").authenticated()
                        .requestMatchers("/api/v1/cart", "/api/v1/checkout/**", "/api/v1/orders/**")
                                .hasRole(Role.CUSTOMER.name())
                        .requestMatchers(CUSTOMER_COGNITIVE).hasRole(Role.CUSTOMER.name())
                        .requestMatchers("/api/v1/admin/**").hasRole(Role.ADMIN.name())
                        .requestMatchers("/api/v1/merchant/**")
                                .hasAuthority(AuthenticatedUser.APPROVED_MERCHANT_AUTHORITY)
                        .anyRequest().denyAll())
                .build();
    }

    @Bean
    @Profile("dev")
    UrlBasedCorsConfigurationSource corsConfigurationSource() {
        var configuration = new CorsConfiguration();
        configuration.setAllowedOrigins(List.of("http://localhost:7357", "http://127.0.0.1:7357"));
        configuration.setAllowedMethods(List.of(HttpMethod.GET.name()));

        var source = new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration(HEALTH, configuration);
        source.registerCorsConfiguration(READINESS, configuration);
        var business = new CorsConfiguration(configuration);
        business.setAllowedMethods(List.of("GET", "POST", "PATCH", "OPTIONS"));
        business.setAllowedHeaders(List.of("Authorization", "Content-Type"));
        business.setAllowCredentials(false);
        var cart = new CorsConfiguration(business);
        cart.setAllowedMethods(List.of("GET", "PUT", "OPTIONS"));
        source.registerCorsConfiguration("/api/v1/cart", cart);
        var checkout = new CorsConfiguration(business);
        checkout.setAllowedMethods(List.of("POST", "OPTIONS"));
        source.registerCorsConfiguration("/api/v1/checkout/intents", checkout);
        var checkoutCommit = new CorsConfiguration(checkout);
        checkoutCommit.setAllowedHeaders(List.of("Authorization", "Content-Type", "Idempotency-Key"));
        source.registerCorsConfiguration("/api/v1/checkout", checkoutCommit);
        source.registerCorsConfiguration("/api/v1/orders/*/cancel", checkout);
        var replayable = new CorsConfiguration(business);
        replayable.setAllowedMethods(List.of("GET", "POST", "OPTIONS"));
        replayable.setAllowedHeaders(List.of("Authorization", "Content-Type", "Idempotency-Key"));
        for (var path : List.of("/api/v1/pantry", "/api/v1/pantry/*/consumptions", "/api/v1/meal-plans/*/confirm",
                "/api/v1/recommendations/*/feedback", "/api/v1/conversations", "/api/v1/conversations/*/confirmations")) {
            source.registerCorsConfiguration(path, replayable);
        }
        // The first matching pattern wins, so this POST-only path goes before /api/v1/pantry/*.
        source.registerCorsConfiguration("/api/v1/pantry/create-capabilities", checkout);
        var replaceable = new CorsConfiguration(business);
        replaceable.setAllowedMethods(List.of("PUT", "DELETE", "OPTIONS"));
        source.registerCorsConfiguration("/api/v1/merchant/stores/*/listings/*/storage-evidence", replaceable);
        var erasable = new CorsConfiguration(business);
        erasable.setAllowedMethods(List.of("GET", "PATCH", "DELETE", "OPTIONS"));
        for (var path : List.of("/api/v1/pantry/*", "/api/v1/meal-plans/*", "/api/v1/cognitive-preferences",
                "/api/v1/conversations/*")) {
            source.registerCorsConfiguration(path, erasable);
        }
        source.registerCorsConfiguration("/api/v1/**", business);
        return source;
    }

    static void writeProblem(HttpServletResponse response, int status, String title, String code,
            String detail) throws IOException {
        response.setStatus(status);
        response.setContentType(MediaType.APPLICATION_PROBLEM_JSON_VALUE);
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());
        response.getWriter().write("{\"type\":\"about:blank\",\"title\":\"" + title + "\",\"status\":" + status
                + ",\"detail\":\"" + detail + "\",\"code\":\"" + code + "\"}");
    }
}
