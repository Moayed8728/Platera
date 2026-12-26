package com.platera.administration.access;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.request;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.platera.administration.PostgresIntegrationTest;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.security.oauth2.jose.jws.MacAlgorithm;
import org.springframework.security.oauth2.jwt.JwsHeader;
import org.springframework.security.oauth2.jwt.JwtClaimsSet;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtEncoderParameters;
import org.yaml.snakeyaml.Yaml;

/**
 * Compares the running security rules with the {@code x-required-role} of every operation in docs/contracts, so an
 * operation added to a contract is checked without editing this test. Operations without a provider are included.
 */
class ContractAccessIntegrationTest extends PostgresIntegrationTest {
    private static final Path CONTRACTS = Path.of("../docs/contracts");
    private static final Set<String> METHODS = Set.of("get", "post", "put", "patch", "delete");
    private static final Set<String> COGNITIVE = Set.of("recommend", "listSubstitutions",
            "submitOwnRecommendationFeedback", "recognizeIngredient", "confirmRecognizedIngredient", "listOwnPantry",
            "addConfirmedPantryEntry", "correctOwnPantryEntry", "removeOwnPantryEntry", "confirmOwnPantryConsumption",
            "issueOwnMealPlanSnapshot", "createMealPlanDraft", "getOwnMealPlan", "deleteOwnMealPlan",
            "revalidateOwnMealPlan", "proposeMealPlanRepair", "proposeMealPlanAlternatives", "confirmOwnMealPlanDraft",
            "getOwnCognitivePreferences", "setOwnAdaptationConsent", "resetOwnLearnedPreferences");

    @Autowired
    JwtEncoder encoder;

    record Operation(String id, HttpMethod method, String path, String role) {}

    @Test
    void everyOperationRefusesSignedOutCallersAndOtherRoles() throws Exception {
        var tokens = Map.of(
                "customer", signInToken("customer@example.invalid", DEMO_PASSWORD),
                "approved merchant", signInToken("merchant@example.invalid", DEMO_PASSWORD),
                "pending merchant", signInToken("pending.merchant@example.invalid", DEMO_PASSWORD),
                "admin", signInToken("admin@example.invalid", DEMO_PASSWORD));
        var wrong = new ArrayList<String>();
        for (var operation : operations()) {
            if (operation.role().equals("guest")) {
                continue;
            }
            expect(401, call(operation, null), operation, "signed out", wrong);
            expect(401, call(operation, "not.a.token"), operation, "invalid token", wrong);
            for (var caller : tokens.entrySet()) {
                if (!operation.role().equals("signed") && !operation.role().equals(caller.getKey())) {
                    expect(403, call(operation, caller.getValue()), operation, caller.getKey(), wrong);
                }
            }
        }
        assertThat(wrong).isEmpty();
    }

    /** Public operations are open without an account, also before their provider exists, and only as declared. */
    @Test
    void publicOperationsNeedNoAccount() throws Exception {
        var open = operations().stream().filter(operation -> operation.role().equals("guest")).toList();
        assertThat(open).extracting(Operation::id).contains("getRecipe", "getAvailability", "listStores", "login");
        for (var operation : open) {
            assertThat(call(operation, null)).as(operation.toString()).isNotIn(401, 403);
            var undeclared = new Operation(operation.id(), HttpMethod.DELETE, operation.path(), "none");
            assertThat(call(undeclared, null)).as(undeclared.toString()).isEqualTo(401);
        }
    }

    @Test
    void customersPassTheRoleRuleOfEveryCognitiveOperation() throws Exception {
        var customer = newCustomer("access.customer@example.invalid");
        var cognitive = cognitiveOperations();
        assertThat(cognitive).extracting(Operation::id).containsAll(COGNITIVE);
        for (var operation : cognitive) {
            // Without a provider this is 404. With one it is whatever the provider answers to an empty request.
            assertThat(call(operation, customer)).as(operation.toString()).isNotIn(401, 403);
        }
    }

    @Test
    void expiredRevokedAndDisabledSessionsReachNoCognitiveOperation() throws Exception {
        var expired = expiredToken(accountId("customer@example.invalid"));

        var revoked = newCustomer("access.revoked@example.invalid");
        mvc.perform(post("/api/v1/users/me/password").header("Authorization", bearer(revoked))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"currentPassword\":\"" + PASSWORD + "\",\"newPassword\":\"another long secret\"}"))
                .andExpect(status().isNoContent());

        var disabled = newCustomer("access.disabled@example.invalid");
        mvc.perform(patch("/api/v1/admin/users/" + accountId("access.disabled@example.invalid") + "/status")
                        .header("Authorization", bearer(signInToken("admin@example.invalid", DEMO_PASSWORD)))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"status\":\"DISABLED\",\"reason\":\"Synthetic access test\"}"))
                .andExpect(status().isOk());

        var wrong = new ArrayList<String>();
        for (var operation : cognitiveOperations()) {
            expect(401, call(operation, expired), operation, "expired", wrong);
            expect(401, call(operation, revoked), operation, "revoked", wrong);
            expect(401, call(operation, disabled), operation, "disabled", wrong);
        }
        assertThat(wrong).isEmpty();
    }

    /** The private service must never be reachable through Java's public address, whoever asks. */
    @Test
    void privateServicePathsAreNotPublic() throws Exception {
        var admin = signInToken("admin@example.invalid", DEMO_PASSWORD);
        int checked = 0;
        for (var operation : operations("/internal/")) {
            assertThat(call(operation, null)).as(operation.toString()).isEqualTo(401);
            assertThat(call(operation, admin)).as(operation.toString()).isEqualTo(403);
            checked++;
        }
        assertThat(checked).isGreaterThanOrEqualTo(4);
    }

    /** A caller is identified by the session only. A field naming an account would invite trusting it. */
    @Test
    void noCustomerRequestCanNameAnAccount() throws IOException {
        var names = new TreeSet<String>();
        for (var file : contractFiles()) {
            forEachOperation(file, (path, method, definition) -> {
                if (path.startsWith("/api/v1/") && "customer".equals(role(definition))) {
                    propertyNames(file, definition.get("requestBody"), names, new TreeSet<>());
                    propertyNames(file, definition.get("parameters"), names, new TreeSet<>());
                }
            });
        }
        assertThat(names).contains("text", "expectedVersion", "allergies", "quantity")
                .noneMatch(name -> name.toLowerCase(Locale.ROOT).matches(".*(customer|user(?!confirmed)|owner|account|email|role).*"));
    }

    @Test
    void localBrowserMayUseOnlyTheDeclaredDeleteAndReplayRequests() throws Exception {
        var id = UUID.randomUUID();
        for (var path : List.of("/api/v1/pantry/" + id, "/api/v1/meal-plans/" + id, "/api/v1/cognitive-preferences")) {
            assertThat(preflight(path, "DELETE", "authorization")).as(path).isEqualTo(200);
        }
        for (var path : List.of("/api/v1/pantry", "/api/v1/pantry/" + id + "/consumptions",
                "/api/v1/meal-plans/" + id + "/confirm", "/api/v1/recommendations/" + id + "/feedback")) {
            assertThat(preflight(path, "POST", "authorization,content-type,idempotency-key")).as(path).isEqualTo(200);
        }
        assertThat(preflight("/api/v1/pantry/create-capabilities", "POST", "authorization,content-type")).isEqualTo(200);
        assertThat(preflight("/api/v1/pantry/create-capabilities", "DELETE", "authorization")).isEqualTo(403);
        assertThat(preflight("/api/v1/pantry/" + id, "POST", "authorization,content-type")).isEqualTo(403);
        var storage = "/api/v1/merchant/stores/" + id + "/listings/" + id + "/storage-evidence";
        assertThat(preflight(storage, "PUT", "authorization,content-type")).isEqualTo(200);
        assertThat(preflight(storage, "DELETE", "authorization")).isEqualTo(200);
        assertThat(preflight("/api/v1/merchant/stores/" + id, "DELETE", "authorization")).isEqualTo(403);
        assertThat(preflight("/api/v1/recommendations", "POST", "authorization,content-type")).isEqualTo(200);
        assertThat(preflight("/api/v1/ingredient-recognitions", "POST", "authorization,content-type")).isEqualTo(200);
        assertThat(preflight("/api/v1/orders/" + id, "DELETE", "authorization")).isEqualTo(403);
        assertThat(preflight("/api/v1/recommendations", "POST", "idempotency-key")).isEqualTo(403);
        assertThat(preflight("/api/v1/cognitive-preferences", "PATCH", "x-user-id")).isEqualTo(403);
    }

    private int preflight(String path, String method, String headers) throws Exception {
        return mvc.perform(options(path).header("Origin", "http://localhost:7357")
                .header("Access-Control-Request-Method", method)
                .header("Access-Control-Request-Headers", headers)).andReturn().getResponse().getStatus();
    }

    private int call(Operation operation, String token) throws Exception {
        var request = request(operation.method(), operation.path());
        if (token != null) {
            request.header("Authorization", bearer(token));
        }
        return mvc.perform(request).andReturn().getResponse().getStatus();
    }

    private static void expect(int status, int actual, Operation operation, String caller, List<String> wrong) {
        if (actual != status) {
            wrong.add("%s %s as %s: %d instead of %d".formatted(operation.method(), operation.path(), caller, actual,
                    status));
        }
    }

    private String newCustomer(String email) throws Exception {
        register(email, PASSWORD).andExpect(status().isCreated());
        return signInToken(email, PASSWORD);
    }

    private UUID accountId(String email) {
        return jdbc.queryForObject("SELECT id FROM app_user WHERE email = ?", UUID.class, email);
    }

    private String expiredToken(UUID account) {
        var issued = Instant.now().minusSeconds(3600);
        long version = jdbc.queryForObject("SELECT token_version FROM app_user WHERE id = ?", Long.class, account);
        var claims = JwtClaimsSet.builder().issuer("platera-api").audience(List.of("platera-mobile"))
                .subject(account.toString()).claim("token_version", version).issuedAt(issued)
                .expiresAt(issued.plusSeconds(900)).build();
        return encoder.encode(JwtEncoderParameters.from(JwsHeader.with(MacAlgorithm.HS256).build(), claims))
                .getTokenValue();
    }

    private static List<Operation> cognitiveOperations() throws IOException {
        return operations().stream().filter(operation -> operation.role().equals("customer"))
                .filter(operation -> !operation.path().matches("/api/v1/(cart|checkout|orders)(/.*)?")).toList();
    }

    private static List<Operation> operations() throws IOException {
        return operations("/api/v1/");
    }

    private static List<Operation> operations(String prefix) throws IOException {
        var found = new ArrayList<Operation>();
        for (var file : contractFiles()) {
            forEachOperation(file, (path, method, definition) -> {
                if (path.startsWith(prefix) && !path.startsWith("/api/v1/health")) {
                    var id = (String) definition.get("operationId");
                    if (prefix.startsWith("/api/")) {
                        assertThat(role(definition)).as("x-required-role of " + id)
                                .isIn("guest", "signed", "customer", "approved merchant", "admin");
                    }
                    found.add(new Operation(id, HttpMethod.valueOf(method.toUpperCase(Locale.ROOT)),
                            path.replaceAll("\\{[^}]+}", UUID.randomUUID().toString()), role(definition)));
                }
            });
        }
        return found;
    }

    private static List<Path> contractFiles() throws IOException {
        try (var files = Files.list(CONTRACTS)) {
            return files.filter(file -> file.getFileName().toString().endsWith(".openapi.yaml")).sorted().toList();
        }
    }

    private interface OperationVisitor {
        void visit(String path, String method, Map<String, Object> definition) throws IOException;
    }

    private static void forEachOperation(Path file, OperationVisitor visitor) throws IOException {
        for (var path : map(load(file).get("paths")).entrySet()) {
            for (var method : map(path.getValue()).entrySet()) {
                if (METHODS.contains(method.getKey())) {
                    visitor.visit(path.getKey(), method.getKey(), map(method.getValue()));
                }
            }
        }
    }

    /** An empty security list is OpenAPI's way of saying that no sign-in is needed. */
    private static String role(Map<String, Object> definition) {
        if (definition.get("x-required-role") == null && List.of().equals(definition.get("security"))) {
            return "guest";
        }
        return String.valueOf(definition.get("x-required-role")).toLowerCase(Locale.ROOT);
    }

    /** Collects property and parameter names, following references into other contract files. */
    private static void propertyNames(Path file, Object node, Set<String> names, Set<String> visited)
            throws IOException {
        if (node instanceof List<?> list) {
            for (var item : list) {
                propertyNames(file, item, names, visited);
            }
        } else if (node instanceof Map<?, ?>) {
            var object = map(node);
            if (object.get("$ref") instanceof String reference) {
                var target = reference.split("#", 2);
                var source = target[0].isEmpty() ? file : CONTRACTS.resolve(target[0]).normalize();
                if (visited.add(source + "#" + target[1])) {
                    Object resolved = load(source);
                    for (var part : target[1].substring(1).split("/")) {
                        resolved = map(resolved).get(part.replace("~1", "/").replace("~0", "~"));
                    }
                    propertyNames(source, resolved, names, visited);
                }
                return;
            }
            if (object.get("in") != null && object.get("name") instanceof String parameter) {
                names.add(parameter);
            }
            if (object.get("properties") instanceof Map<?, ?> properties) {
                names.addAll(map(properties).keySet());
            }
            for (var child : object.values()) {
                propertyNames(file, child, names, visited);
            }
        }
    }

    private static Map<String, Object> load(Path file) throws IOException {
        return map(new Yaml().load(Files.readString(file)));
    }

    @SuppressWarnings("unchecked")
    private static Map<String, Object> map(Object value) {
        assertThat(value).isInstanceOf(Map.class);
        return (Map<String, Object>) value;
    }
}
