package com.platera.cognitive;

import com.platera.core.config.CognitiveHttpClient;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;

@Component
public class SnapshotValidationClient {
    private final RestClient client;

    public SnapshotValidationClient(CognitiveHttpClient client) {
        this.client = client.rest();
    }

    public Receipt validate(CognitiveSnapshot snapshot) {
        try {
            var receipt = client.post().uri("/internal/v1/snapshots/validate")
                    .contentType(MediaType.APPLICATION_JSON).body(snapshot)
                    .retrieve().body(Receipt.class);
            if (receipt == null || !receipt.equals(new Receipt("validated", snapshot.recipes().size(),
                    snapshot.listings().size(), snapshot.ingredients().size(), snapshot.substitutions().size()))) {
                throw new SnapshotFailure(Failure.INVALID_RESPONSE);
            }
            return receipt;
        } catch (RestClientResponseException failure) {
            throw new SnapshotFailure(failure.getStatusCode().value() == 422 ? Failure.REJECTED : Failure.UNAVAILABLE);
        } catch (ResourceAccessException failure) {
            throw new SnapshotFailure(Failure.UNAVAILABLE);
        } catch (RestClientException failure) {
            throw new SnapshotFailure(Failure.INVALID_RESPONSE);
        }
    }

    public record Receipt(String status, Integer recipes, Integer listings, Integer ingredients, Integer substitutions) {}

    public enum Failure { REJECTED, INVALID_RESPONSE, UNAVAILABLE }

    public static final class SnapshotFailure extends RuntimeException {
        private final Failure failure;

        public SnapshotFailure(Failure failure) {
            super(failure.name());
            this.failure = failure;
        }

        public Failure failure() {
            return failure;
        }
    }
}
