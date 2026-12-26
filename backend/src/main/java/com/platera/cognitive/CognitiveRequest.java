package com.platera.cognitive;

import com.platera.administration.account.Role;
import com.platera.administration.auth.AuthenticatedUser;
import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.client.ClientHttpResponse;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.DeserializationFeature;
import tools.jackson.databind.MapperFeature;
import tools.jackson.databind.cfg.EnumFeature;
import tools.jackson.databind.json.JsonMapper;

final class CognitiveRequest {
    private static final int LIMIT = 32768;
    private static final int PRIVATE_RESPONSE_LIMIT = 1024 * 1024;
    private static final JsonMapper JSON = JsonMapper.builder()
            .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, DeserializationFeature.FAIL_ON_TRAILING_TOKENS,
                    DeserializationFeature.FAIL_ON_READING_DUP_TREE_KEY)
            .enable(EnumFeature.FAIL_ON_NUMBERS_FOR_ENUMS)
            .disable(DeserializationFeature.ACCEPT_FLOAT_AS_INT)
            .disable(MapperFeature.ALLOW_COERCION_OF_SCALARS)
            .build();

    private CognitiveRequest() {}

    static UUID customer(AuthenticatedUser actor) {
        if (actor == null || !actor.hasRole(Role.CUSTOMER)) throw new Problem(HttpStatus.FORBIDDEN, "FORBIDDEN");
        return actor.id();
    }

    static <T> T body(HttpServletRequest request, Class<T> type) {
        try {
            var bytes = request.getInputStream().readNBytes(LIMIT + 1);
            if (bytes.length > LIMIT) throw invalid();
            var node = JSON.readTree(bytes);
            if (node == null || !node.isObject()) throw invalid();
            return JSON.treeToValue(node, type);
        } catch (IOException | JacksonException failure) {
            throw invalid();
        }
    }

    static int version(Integer version, int minimum) {
        if (version == null || version < minimum) throw invalid();
        return version;
    }

    static <T> T privateReply(ClientHttpResponse response, Class<T> type) throws IOException {
        if (response.getStatusCode().value() != 200) throw new RecommendationClient.Failure("SERVICE_UNAVAILABLE");
        var contentType = response.getHeaders().getContentType();
        if (contentType == null || !MediaType.APPLICATION_JSON.isCompatibleWith(contentType)) {
            throw new RecommendationClient.Failure("INVALID_RESPONSE");
        }
        var bytes = response.getBody().readNBytes(PRIVATE_RESPONSE_LIMIT + 1);
        if (bytes.length > PRIVATE_RESPONSE_LIMIT) throw new RecommendationClient.Failure("INVALID_RESPONSE");
        try {
            var node = JSON.readTree(bytes);
            if (node == null || !node.isObject()) throw new RecommendationClient.Failure("INVALID_RESPONSE");
            return JSON.treeToValue(node, type);
        } catch (JacksonException failure) {
            throw new RecommendationClient.Failure("INVALID_RESPONSE");
        }
    }

    static Problem invalid() {
        return new Problem(HttpStatus.BAD_REQUEST, "VALIDATION_FAILED");
    }

    static final class Problem extends RuntimeException {
        private final HttpStatus status;

        Problem(HttpStatus status, String code) {
            super(code);
            this.status = status;
        }

        HttpStatus status() { return status; }
    }
}
