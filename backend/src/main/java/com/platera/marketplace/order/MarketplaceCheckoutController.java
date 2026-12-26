package com.platera.marketplace.order;

import com.platera.administration.account.Role;
import com.platera.administration.auth.AuthenticatedUser;
import com.platera.marketplace.MarketplaceProblem;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import static com.platera.marketplace.order.CheckoutDtos.*;

@RestController
@RequestMapping("/api/v1")
@Validated
public class MarketplaceCheckoutController {
    private final MarketplaceCheckoutService checkout;

    public MarketplaceCheckoutController(MarketplaceCheckoutService checkout) {
        this.checkout = checkout;
    }

    @GetMapping("/cart")
    public CartView cart(@AuthenticationPrincipal AuthenticatedUser user) {
        return checkout.getCart(customer(user));
    }

    @PutMapping("/cart")
    public CartView replaceCart(@AuthenticationPrincipal AuthenticatedUser user, @Valid @RequestBody CartChange change) {
        var customerId = customer(user);
        return change.recommendationQuoteId() == null
                ? checkout.replaceCart(customerId, change.items())
                : checkout.confirmQuote(customerId, change.recommendationQuoteId(), change.expectedCartRevision());
    }

    @PostMapping("/checkout/intents")
    public ResponseEntity<CheckoutIntentView> createIntent(@AuthenticationPrincipal AuthenticatedUser user) {
        return ResponseEntity.status(HttpStatus.CREATED).body(checkout.createIntent(customer(user)));
    }

    @PostMapping("/checkout")
    public ResponseEntity<OrderView> placeOrder(
            @AuthenticationPrincipal AuthenticatedUser user,
            @RequestHeader("Idempotency-Key") UUID idempotencyKey,
            @Valid @RequestBody CheckoutRequest request) {
        var result = checkout.checkout(customer(user), idempotencyKey, request);
        return ResponseEntity.status(result.replay() ? HttpStatus.OK : HttpStatus.CREATED).body(result.order());
    }

    @GetMapping("/orders")
    public OrderPage orders(@AuthenticationPrincipal AuthenticatedUser user,
            @RequestParam(defaultValue = "0") @Min(0) int page,
            @RequestParam(defaultValue = "20") @Min(1) @Max(100) int size) {
        return checkout.listOrders(customer(user), page, size);
    }

    @GetMapping("/orders/{orderId}")
    public OrderView order(@AuthenticationPrincipal AuthenticatedUser user, @PathVariable UUID orderId) {
        return checkout.getOrder(customer(user), orderId);
    }

    @PostMapping("/orders/{orderId}/cancel")
    public OrderView cancel(@AuthenticationPrincipal AuthenticatedUser user, @PathVariable UUID orderId) {
        return checkout.cancelOrder(customer(user), orderId);
    }

    private static UUID customer(AuthenticatedUser user) {
        if (user == null || !user.hasRole(Role.CUSTOMER)) {
            throw new MarketplaceProblem(HttpStatus.FORBIDDEN, "CUSTOMER_REQUIRED", "A customer account is required.");
        }
        return user.id();
    }
}
