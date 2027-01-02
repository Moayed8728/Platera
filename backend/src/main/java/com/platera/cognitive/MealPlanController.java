package com.platera.cognitive;

import com.platera.administration.auth.AuthenticatedUser;
import com.platera.marketplace.domain.BasketReceiver;
import jakarta.servlet.http.HttpServletRequest;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;
import java.util.stream.Collectors;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import com.fasterxml.jackson.annotation.JsonInclude;

@RestController
class MealPlanController {
    private static final String PLANS = "/api/v1/meal-plans";
    private static final String NOTICE_VERSION = "allergy-storage-v1";
    private static final String NOTICE = "Your declared allergy and dietary codes are saved with the plan for up to 30 days. You can delete the plan earlier.";
    private static final String RULE = "planning-java-v1";
    private final MealPlanStore store;
    private final MealPlanFacts facts;
    private final MealPlanWorkflow workflow;
    private final RecommendationQuotes quotes;
    private final RequestLimits limits;
    private final Clock clock;

    MealPlanController(MealPlanStore store, MealPlanFacts facts, MealPlanWorkflow workflow, RecommendationQuotes quotes,
                       RequestLimits limits, Clock clock) {
        this.store = store;
        this.facts = facts;
        this.workflow = workflow;
        this.quotes = quotes;
        this.limits = limits;
        this.clock = clock;
    }

    @PostMapping("/api/v1/meal-plan-snapshots")
    ResponseEntity<Issued> issue(@AuthenticationPrincipal AuthenticatedUser actor) {
        var owner = CognitiveRequest.customer(actor);
        limits.require(owner, RequestLimits.Kind.PLAN_SNAPSHOT);
        var snapshot = store.issueSnapshot(owner);
        return ResponseEntity.status(HttpStatus.CREATED).cacheControl(CacheControl.noStore())
                .body(new Issued(snapshot.id(), snapshot.expiry(), NOTICE_VERSION, NOTICE));
    }

    @GetMapping(PLANS)
    ResponseEntity<List<Result>> list(@AuthenticationPrincipal AuthenticatedUser actor,
                                      @RequestParam(defaultValue = "0") int page, @RequestParam(defaultValue = "20") int size) {
        return ok(store.list(CognitiveRequest.customer(actor), page, size).stream().map(MealPlanController::current).toList());
    }

    @GetMapping(PLANS + "/{id}")
    ResponseEntity<Result> get(@AuthenticationPrincipal AuthenticatedUser actor, @PathVariable UUID id) {
        return ok(current(store.get(CognitiveRequest.customer(actor), id)));
    }

    @DeleteMapping(PLANS + "/{id}")
    ResponseEntity<Void> delete(@AuthenticationPrincipal AuthenticatedUser actor, @PathVariable UUID id,
                                @RequestParam int expectedVersion) {
        store.delete(CognitiveRequest.customer(actor), id, CognitiveRequest.version(expectedVersion, 0));
        return ResponseEntity.noContent().build();
    }

    @PostMapping(path = PLANS, consumes = "application/json")
    ResponseEntity<Result> create(@AuthenticationPrincipal AuthenticatedUser actor, HttpServletRequest request) {
        var owner = CognitiveRequest.customer(actor);
        var input = CognitiveRequest.body(request, NewPlan.class);
        var snapshot = store.snapshot(owner, input.snapshotId());
        if (!NOTICE_VERSION.equals(input.acceptedStorageNoticeVersion()) || input.days() == null || input.days() < 2
                || input.days() > 3 || input.pantry() == null || input.pantry().size() > 100) throw CognitiveRequest.invalid();
        var restrictions = new MealPlanStore.Restrictions(unique(input.allergies()), unique(input.dietaryRestrictions()));
        if (!(restrictions.allergies().isEmpty() ? "USER_STATED_NONE" : "REPORTED").equals(input.allergyStatement())) {
            throw CognitiveRequest.invalid();
        }
        var ids = new HashSet<UUID>();
        for (var item : input.pantry()) {
            if (item == null || item.entryId() == null || !ids.add(item.entryId())) throw CognitiveRequest.invalid();
            CognitiveRequest.version(item.version(), 0);
        }
        limits.require(owner, RequestLimits.Kind.PLANNING);
        var now = clock.instant();
        var first = now.plus(Duration.ofHours(6)).truncatedTo(ChronoUnit.SECONDS);
        var captured = facts.capture(owner, now, first, ids);
        if (input.pantry().stream().anyMatch(item -> captured.lots().stream().noneMatch(
                entry -> entry.id().equals(item.entryId()) && entry.version() == item.version()))) {
            throw new MealPlanStore.Rejected("STALE_SNAPSHOT");
        }
        var spec = new MealPlanWorkflow.Spec(input.days(), first, servings(input.servings()), money(input.budget()), restrictions);
        var proposal = workflow.propose(snapshot.id(), snapshot.expiry(), MealPlanWorkflow.Operation.PLAN, captured, spec, null, null);
        if (proposal.draft() == null) return ok(failed(snapshot.id(), null, proposal, proposal.problems()));
        var saved = store.create(owner, proposal.draft());
        return ok(new Result(snapshot.id(), "DRAFT", identity(saved), List.of(draft(saved.selected())),
                List.of(), null, null, null, null));
    }

    @PostMapping(path = {PLANS + "/{id}/revalidate", PLANS + "/{id}/repair"}, consumes = "application/json")
    ResponseEntity<Result> repair(@AuthenticationPrincipal AuthenticatedUser actor, @PathVariable UUID id,
                                  HttpServletRequest request) {
        var reference = CognitiveRequest.body(request, Reference.class);
        return ok(reconsider(CognitiveRequest.customer(actor), id, reference, null, null));
    }

    @PostMapping(path = PLANS + "/{id}/alternatives", consumes = "application/json")
    ResponseEntity<Result> alternatives(@AuthenticationPrincipal AuthenticatedUser actor, @PathVariable UUID id,
                                        HttpServletRequest request) {
        var input = CognitiveRequest.body(request, Alternative.class);
        var change = input.change();
        if (change == null) throw CognitiveRequest.invalid();
        var values = java.util.stream.Stream.of(change.budget(), change.servings(), change.includePantry(), change.recipe(),
                change.substitution());
        if (values.filter(Objects::nonNull).count() != 1) throw CognitiveRequest.invalid();
        var option = new MealPlanWorkflow.Change(change.budget() == null ? null : MealPlanWorkflow.cents(money(change.budget())),
                change.servings() == null ? null : servings(change.servings()), change.includePantry(), change.recipe(), null);
        return ok(reconsider(CognitiveRequest.customer(actor), id, new Reference(input.expectedVersion(), input.snapshotId()),
                option, change.substitution()));
    }

    @PostMapping(path = PLANS + "/{id}/confirm", consumes = "application/json")
    ResponseEntity<Result> confirm(@AuthenticationPrincipal AuthenticatedUser actor, @PathVariable UUID id,
                                   @RequestHeader("Idempotency-Key") UUID key, HttpServletRequest request) {
        var owner = CognitiveRequest.customer(actor);
        var input = CognitiveRequest.body(request, Confirm.class);
        if (!Boolean.TRUE.equals(input.userConfirmed()) || input.snapshotId() == null || input.draftId() == null) {
            throw CognitiveRequest.invalid();
        }
        int version = CognitiveRequest.version(input.expectedVersion(), 0);
        var saved = store.confirm(owner, id, version, input.draftId(), input.snapshotId(), true, key,
                proposed -> verify(owner, proposed));
        // Replays return the original receipt. A quote is only available for the current version under current facts.
        var latest = store.get(owner, id);
        RecommendationQuotes.View quote = null;
        if (saved.version() == latest.version() && saved.selected().validUntil().isAfter(clock.instant())) {
            var captured = capture(owner, saved.selected(), pantryIds(saved.selected()));
            if (workflow.valid(saved.selected(), captured)) {
                quote = quotes.issuePlan(owner, input.snapshotId(), saved, captured.catalog(), saved.selected().validUntil()).orElse(null);
            }
        }
        return ok(new Result(input.snapshotId(), "CURRENT", identity(saved), List.of(draft(saved.selected())),
                List.of(), null, null, null, quote));
    }

    private Result reconsider(UUID owner, UUID id, Reference reference, MealPlanWorkflow.Change option, Swap swap) {
        limits.require(owner, RequestLimits.Kind.PLANNING);
        var change = option;
        int version = CognitiveRequest.version(reference.expectedVersion(), 0);
        var saved = store.get(owner, id);
        if (version != saved.version()) throw new MealPlanStore.Rejected("PLAN_VERSION_CHANGED");
        var snapshot = store.snapshot(owner, reference.snapshotId());
        var old = saved.selected();
        if (old.firstMealAt() == null || old.firstMealAt().isBefore(clock.instant())) {
            return new Result(snapshot.id(), "NEEDS_CLARIFICATION", identity(saved), List.of(), List.of("EXPIRY"),
                    null, null, null, null);
        }
        var desiredPantry = change == null || change.includePantry() == null ? pantryIds(old)
                : change.includePantry() ? null : Set.<UUID>of();
        var priorPurchases = change == null && swap == null && old.basket() != null
                ? old.basket().items().stream().map(MealPlanStore.Purchase::listingId).collect(Collectors.toSet())
                : Set.<UUID>of();
        var captured = facts.capture(owner, clock.instant(), old.firstMealAt(), swap == null ? desiredPantry : null,
                priorPurchases);
        if (swap != null) {
            if (!Boolean.TRUE.equals(swap.confirmed()) || swap.recipeId() == null || swap.ingredientId() == null
                    || swap.replacementId() == null || swap.condition() == null) throw CognitiveRequest.invalid();
            // The condition must be the one the customer was shown, so a rule that changed since is refused.
            var consent = MealPlanWorkflow.consent(captured.catalog(), swap.recipeId(), swap.ingredientId(),
                    swap.replacementId(), swap.condition())
                    .orElseThrow(() -> new MealPlanStore.Rejected("SUBSTITUTION_CHANGED"));
            change = new MealPlanWorkflow.Change(null, null, null, null, consent);
            // Pantry food already in the plan stays available, and so does the replacement if the customer has it.
            captured = captured.withLots(lot -> desiredPantry.contains(lot.id())
                    || lot.ingredient().equals(consent.replacementId()));
        }
        if (change != null && change.recipe() != null) {
            var recipe = change.recipe();
            if (recipe.day() == null || recipe.day() < 1 || recipe.day() > old.meals().size() || recipe.recipeId() == null
                    || captured.catalog().recipes().stream().noneMatch(row -> row.id().equals(recipe.recipeId()))) {
                throw CognitiveRequest.invalid();
            }
        }
        if (change == null && workflow.valid(old, captured)) {
            // Refresh the draft capability if its earlier checkout/confirmation window has elapsed.
            var refreshed = new MealPlanStore.Draft(null, snapshot.id(), snapshot.expiry(), old.budget(),
                    old.servings(), old.restrictions(), old.meals(), old.allocations(), old.firstMealAt(), old.basket(),
                    old.consents());
            var proposal = store.propose(owner, id, version, refreshed);
            return new Result(snapshot.id(), "CURRENT", identity(saved), List.of(draft(proposal)), List.of(), null, null, null, null);
        }
        var spec = new MealPlanWorkflow.Spec(old.meals().size(), old.firstMealAt(), old.servings(), old.budget(), old.restrictions());
        var operation = change == null ? MealPlanWorkflow.Operation.REPAIR : MealPlanWorkflow.Operation.ALTERNATIVES;
        var proposed = workflow.propose(snapshot.id(), snapshot.expiry(), operation, captured, spec, old, change);
        var problems = repairProblems(proposed.problems(), captured.unavailablePurchaseReasons());
        if (proposed.draft() == null) return failed(snapshot.id(), saved, proposed, problems);
        var stored = store.propose(owner, id, version, proposed.draft());
        var catalog = captured.catalog();
        var withdrawn = old.consents().stream().anyMatch(consent -> !MealPlanWorkflow.current(consent, catalog));
        var reasons = change != null ? List.of("PREFERENCE_CHANGED")
                : withdrawn ? List.of("UNVERIFIED_FACT") : reasons(problems, "UNVERIFIED_FACT");
        var evidence = reasons.stream().map(reason -> new Evidence(RULE, reason, old.id())).toList();
        return new Result(snapshot.id(), "CHANGED", identity(saved), List.of(draft(stored)), reasons, old.id(), evidence,
                new BeforeAfter(draft(old), draft(stored)), null);
    }

    private boolean verify(UUID owner, MealPlanStore.Draft draft) {
        return draft.firstMealAt() != null && draft.firstMealAt().isAfter(clock.instant())
                && workflow.valid(draft, capture(owner, draft, pantryIds(draft)));
    }

    private MealPlanFacts.Facts capture(UUID owner, MealPlanStore.Draft draft, Set<UUID> lots) {
        return facts.capture(owner, clock.instant(), draft.firstMealAt(), lots);
    }

    private static Set<UUID> pantryIds(MealPlanStore.Draft draft) {
        return draft.allocations().stream().filter(use -> use.kind() == MealPlanStore.Source.PANTRY)
                .map(MealPlanStore.Allocation::sourceId).collect(Collectors.toSet());
    }

    private static Result failed(UUID snapshot, MealPlanStore.SavedPlan plan, MealPlanWorkflow.Proposal proposal,
                                 List<String> problems) {
        boolean impossible = proposal.outcome() == MealPlanWorkflow.Outcome.INFEASIBLE;
        return new Result(snapshot, impossible ? "INFEASIBLE" : "NEEDS_CLARIFICATION", plan == null ? null : identity(plan),
                List.of(), reasons(problems, "NO_VALIDATED_SCHEDULE"), null, null, null, null,
                proposal.minimumFeasibleCents() == null ? null : BigDecimal.valueOf(proposal.minimumFeasibleCents(), 2).toPlainString());
    }

    static List<String> repairProblems(List<String> problems, List<String> unavailablePurchases) {
        if (unavailablePurchases.isEmpty() || !problems.contains("OFFER_UNAVAILABLE")) return problems;
        boolean onlyConfirmedStock = unavailablePurchases.equals(List.of("OFFER_OR_STOCK_CHANGED"));
        var explained = new ArrayList<String>();
        for (var problem : problems) {
            if (problem.equals("OFFER_UNAVAILABLE")) {
                explained.addAll(unavailablePurchases);
            } else if (!(onlyConfirmedStock && problem.equals("INGREDIENT_UNAVAILABLE"))) {
                // Keep other evidence, including missing safety facts and incomplete search.
                explained.add(problem);
            }
        }
        return explained;
    }

    static List<String> reasons(List<String> problems, String defaultReason) {
        var reasons = problems.stream()
                .filter(problem -> !problem.equals("NO_SCHEDULE_WITHIN_VALIDATED_STOCK_AND_BUDGET"))
                .map(problem -> switch (problem) {
            case "OFFER_OR_STOCK_CHANGED", "PANTRY_ALLOCATION_CHANGED" -> "STOCK";
            case "PRICE_CHANGED", "BUDGET_EXCEEDED" -> "BUDGET";
            case "EXPIRY_OR_STORAGE_CHANGED" -> "EXPIRY";
            case "INSUFFICIENT_STOCK" -> "STOCK";
            case "INGREDIENT_UNAVAILABLE", "ALLERGEN_UNVERIFIED", "DIET_UNVERIFIED", "STORAGE_UNVERIFIED",
                    "ALLERGY_RESTRICTION", "DIET_INCOMPATIBLE", "SUBSTITUTION_UNSUPPORTED", "SEARCH_LIMIT",
                    "NO_VALIDATED_SCHEDULE" -> problem;
            case "INGREDIENT_EXCLUDED", "REQUIRED_INGREDIENT_ABSENT", "PREPARATION_LIMIT" -> "INPUT_REQUIRED";
            case "AUTHORITATIVE_EVIDENCE_REQUIRED", "HORIZON_SOURCE_EVIDENCE_REQUIRED",
                    "OFFER_UNAVAILABLE", "SOURCE_OR_CONSTRAINT_CHANGED" -> "UNVERIFIED_FACT";
            default -> defaultReason;
        }).distinct().toList();
        return reasons.isEmpty() ? List.of(defaultReason) : reasons;
    }

    private static DraftView draft(MealPlanStore.Draft draft) {
        var entries = draft.meals().stream().map(meal -> new Day(meal.day(), meal.recipeId(), allocations(draft, meal.day()))).toList();
        var basket = draft.basket();
        return new DraftView(draft.id(), draft.budget().toPlainString(), draft.servings(),
                basket == null ? null : new Basket(basket.storeId(), basket.total().toPlainString(),
                        basket.items().stream().map(row -> new BasketReceiver.Selection(row.listingId(), row.packages())).toList()),
                entries, allocations(draft, 0), draft.consents().stream().map(row -> new Swapped(row.recipeId(),
                        row.ingredientId(), row.replacementId(), row.condition())).toList());
    }

    private static List<Allocation> allocations(MealPlanStore.Draft draft, int day) {
        return draft.allocations().stream().filter(row -> row.day() == day).map(row -> new Allocation(row.kind(),
                row.sourceId(), row.ingredientId(), row.quantity().stripTrailingZeros().toPlainString(), row.unit())).toList();
    }

    private static Identity identity(MealPlanStore.SavedPlan plan) { return new Identity(plan.id(), plan.version()); }

    private static Result current(MealPlanStore.SavedPlan plan) {
        return new Result(plan.selected().snapshotId(), "CURRENT", identity(plan), List.of(draft(plan.selected())),
                List.of(), null, null, null, null);
    }

    private static <T> ResponseEntity<T> ok(T body) { return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(body); }

    private static Set<String> unique(List<String> values) {
        if (values == null || values.stream().anyMatch(Objects::isNull) || new HashSet<>(values).size() != values.size()) {
            throw CognitiveRequest.invalid();
        }
        return Set.copyOf(values);
    }

    private static BigDecimal money(String value) {
        if (value == null || !value.matches("(?:0|[1-9][0-9]{0,9})\\.[0-9]{2}")) throw CognitiveRequest.invalid();
        var amount = new BigDecimal(value);
        if (amount.signum() <= 0) throw CognitiveRequest.invalid();
        return amount;
    }

    private static int servings(Integer value) {
        if (value == null || value < 1 || value > 20) throw CognitiveRequest.invalid();
        return value;
    }

    record Issued(UUID snapshotId, Instant expiresAt, String storageNoticeVersion, String storageNotice) {}
    record NewPlan(UUID snapshotId, Integer days, Integer servings, String budget, String allergyStatement,
                   List<String> allergies, List<String> dietaryRestrictions, List<PantryVersion> pantry,
                   String acceptedStorageNoticeVersion) {}
    record PantryVersion(UUID entryId, Integer version) {}
    record Reference(Integer expectedVersion, UUID snapshotId) {}
    record Confirm(Integer expectedVersion, UUID snapshotId, UUID draftId, Boolean userConfirmed) {}
    record Alternative(Integer expectedVersion, UUID snapshotId, Option change) {}
    record Option(String budget, Integer servings, Boolean includePantry, MealPlanWorkflow.RecipeChoice recipe,
                  Swap substitution) {}
    record Swap(UUID recipeId, UUID ingredientId, UUID replacementId, String condition, Boolean confirmed) {}
    record Swapped(UUID recipeId, UUID ingredientId, UUID replacementId, String condition) {}
    record Identity(UUID planId, int version) {}
    record Result(UUID snapshotId, String outcome, Identity plan, List<DraftView> drafts, List<String> reasons,
                  @JsonInclude(JsonInclude.Include.NON_NULL) UUID previousDraftId,
                  @JsonInclude(JsonInclude.Include.NON_NULL) List<Evidence> evidence,
                  @JsonInclude(JsonInclude.Include.NON_NULL) BeforeAfter explanation,
                  @JsonInclude(JsonInclude.Include.NON_NULL) RecommendationQuotes.View cartQuote,
                  @JsonInclude(JsonInclude.Include.NON_NULL) String minimumFeasibleCost) {
        Result(UUID snapshotId, String outcome, Identity plan, List<DraftView> drafts, List<String> reasons,
               UUID previousDraftId, List<Evidence> evidence, BeforeAfter explanation, RecommendationQuotes.View cartQuote) {
            this(snapshotId, outcome, plan, drafts, reasons, previousDraftId, evidence, explanation, cartQuote, null);
        }
    }
    record Evidence(String ruleVersion, String reason, UUID subjectId) {}
    record BeforeAfter(DraftView before, DraftView after) {}
    record DraftView(UUID draftId, String budget, int servings, Basket basket, List<Day> entries, List<Allocation> leftovers,
                     List<Swapped> substitutions) {}
    record Basket(UUID storeId, String total, List<BasketReceiver.Selection> items) {}
    record Day(int day, UUID recipeId, List<Allocation> allocations) {}
    record Allocation(MealPlanStore.Source sourceKind, UUID sourceId, UUID ingredientId, String quantity, PantryStore.Unit unit) {}
}
