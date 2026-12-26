package com.platera.cognitive;

import com.platera.administration.auth.AuthenticatedUser;
import jakarta.servlet.http.HttpServletRequest;
import java.time.DateTimeException;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/pantry")
public class PantryController {
    private final PantryStore store;
    private final RequestLimits limits;

    PantryController(PantryStore store, RequestLimits limits) {
        this.store = store;
        this.limits = limits;
    }

    @GetMapping
    ResponseEntity<Page> list(@AuthenticationPrincipal AuthenticatedUser actor, @RequestParam(defaultValue = "0") int page,
              @RequestParam(defaultValue = "20") int size) {
        var result = store.page(CognitiveRequest.customer(actor), page, size);
        return privateResponse(new Page(result.entries().stream().map(PantryController::view).toList(), page, size, result.total()));
    }

    @PostMapping("/create-capabilities")
    ResponseEntity<Capability> capability(@AuthenticationPrincipal AuthenticatedUser actor) {
        var owner = CognitiveRequest.customer(actor);
        limits.require(owner, RequestLimits.Kind.PANTRY_CAPABILITY);
        return ResponseEntity.status(HttpStatus.CREATED).cacheControl(CacheControl.noStore())
                .body(new Capability(store.issueCreateCapability(owner)));
    }

    @PostMapping(consumes = "application/json")
    ResponseEntity<Entry> create(@AuthenticationPrincipal AuthenticatedUser actor,
                                 @RequestHeader("Idempotency-Key") UUID key, HttpServletRequest request) {
        var owner = CognitiveRequest.customer(actor);
        var body = CognitiveRequest.body(request, NewEntry.class);
        if (body.createCapabilityId() == null || (body.recognitionId() != null && "MANUAL".equals(body.source()))) {
            throw CognitiveRequest.invalid();
        }
        return ResponseEntity.status(HttpStatus.CREATED).cacheControl(CacheControl.noStore()).body(view(store.createReceipt(owner, body.createCapabilityId(), key,
                input(body.ingredientId(), body.quantity(), body.unit(), body.expiresAt(), body.storageUntil(), body.source(),
                        body.confirmed()))));
    }

    @GetMapping("/{id}")
    ResponseEntity<Entry> get(@AuthenticationPrincipal AuthenticatedUser actor, @PathVariable UUID id) {
        return privateResponse(view(store.get(CognitiveRequest.customer(actor), id)));
    }

    @PatchMapping(path = "/{id}", consumes = "application/json")
    ResponseEntity<Entry> correct(@AuthenticationPrincipal AuthenticatedUser actor, @PathVariable UUID id, HttpServletRequest request) {
        var owner = CognitiveRequest.customer(actor);
        var body = CognitiveRequest.body(request, Correction.class);
        return privateResponse(view(store.correct(owner, id, CognitiveRequest.version(body.expectedVersion(), 1),
                input(body.ingredientId(), body.quantity(), body.unit(), body.expiresAt(), body.storageUntil(), body.source(),
                        body.confirmed()))));
    }

    @DeleteMapping("/{id}")
    ResponseEntity<Void> delete(@AuthenticationPrincipal AuthenticatedUser actor, @PathVariable UUID id,
                                @RequestParam int expectedVersion) {
        store.delete(CognitiveRequest.customer(actor), id, CognitiveRequest.version(expectedVersion, 1));
        return ResponseEntity.noContent().build();
    }

    @PostMapping(path = "/{id}/consumptions", consumes = "application/json")
    ResponseEntity<Consumption> consume(@AuthenticationPrincipal AuthenticatedUser actor, @PathVariable UUID id,
                        @RequestHeader("Idempotency-Key") UUID key, HttpServletRequest request) {
        var owner = CognitiveRequest.customer(actor);
        var body = CognitiveRequest.body(request, Use.class);
        var result = store.consume(owner, id, key, CognitiveRequest.version(body.expectedVersion(), 1),
                body.quantity(), Boolean.TRUE.equals(body.confirmed()));
        return privateResponse(new Consumption(result.eventId(), result.entryId(), result.version(),
                result.remaining().toPlainString(), result.remaining().signum() == 0));
    }

    private static <T> ResponseEntity<T> privateResponse(T body) {
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(body);
    }

    private static PantryStore.Input input(UUID ingredient, String quantity, PantryStore.Unit unit, String expiry, String storage,
                                           String source, Boolean confirmed) {
        if ("CAMERA_CONFIRMED".equals(source)) {
            throw new CognitiveRequest.Problem(HttpStatus.SERVICE_UNAVAILABLE, "RECOGNITION_UNAVAILABLE");
        }
        if (!"MANUAL".equals(source)) throw CognitiveRequest.invalid();
        try {
            return new PantryStore.Input(ingredient, quantity, unit,
                    expiry == null ? null : OffsetDateTime.parse(expiry).toInstant(), Boolean.TRUE.equals(confirmed),
                    storage == null ? null : OffsetDateTime.parse(storage).toInstant());
        } catch (DateTimeException failure) {
            throw CognitiveRequest.invalid();
        }
    }

    private static Entry view(PantryStore.Entry entry) {
        return new Entry(entry.id(), entry.ingredient(), entry.quantity().toPlainString(), entry.unit(),
                entry.expiry() == null ? null : entry.expiry().toString(), entry.updatedAt().toString(), entry.version(),
                "MANUAL", true, entry.storageUntil() == null ? null : entry.storageUntil().toString());
    }

    record Capability(UUID id) {}
    record Entry(UUID id, UUID ingredientId, String quantity, PantryStore.Unit unit, String expiresAt, String updatedAt,
                 int version, String source, boolean confirmed, String storageUntil) {}
    record Page(List<Entry> items, int page, int size, long total) {}
    record NewEntry(UUID createCapabilityId, UUID ingredientId, String quantity, PantryStore.Unit unit, String expiresAt,
                    String source, Boolean confirmed, String storageUntil, UUID recognitionId) {}
    record Correction(Integer expectedVersion, UUID ingredientId, String quantity, PantryStore.Unit unit, String expiresAt,
                      String source, Boolean confirmed, String storageUntil) {}
    record Use(Integer expectedVersion, String quantity, Boolean confirmed) {}
    record Consumption(UUID eventId, UUID entryId, int version, String remainingQuantity, boolean exhausted) {}
}
