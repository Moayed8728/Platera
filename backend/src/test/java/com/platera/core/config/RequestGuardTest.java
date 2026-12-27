package com.platera.core.config;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import jakarta.servlet.FilterChain;
import java.io.IOException;
import org.junit.jupiter.api.Test;
import org.springframework.dao.DataAccessResourceFailureException;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.transaction.CannotCreateTransactionException;

class RequestGuardTest {
    private static final String LOGIN = "/api/v1/auth/login";
    private static final String PHOTOS = "/api/v1/ingredient-recognitions";
    private final RequestGuard guard = new RequestGuard();

    @Test
    void aBodyOverTheLimitIsRefusedBeforeAnythingReadsIt() throws Exception {
        FilterChain unreachable = (request, response) -> { throw new AssertionError("must not be reached"); };
        var answer = send(LOGIN, RequestGuard.MAX_BODY_BYTES + 1, false, unreachable);
        assertThat(answer.getStatus()).isEqualTo(413);
        assertThat(answer.getContentAsString()).contains("\"code\":\"REQUEST_TOO_LARGE\"");
        assertThat(send(PHOTOS, RequestGuard.MAX_PHOTO_BYTES + 1, false, unreachable).getStatus()).isEqualTo(413);
    }

    @Test
    void bodiesUpToTheLimitArriveWhole() throws Exception {
        for (var chunked : new boolean[] {false, true}) {
            assertThat(send(LOGIN, RequestGuard.MAX_BODY_BYTES, chunked, reading(RequestGuard.MAX_BODY_BYTES)).getStatus())
                    .isEqualTo(200);
        }
        int photo = RequestGuard.MAX_BODY_BYTES + 1;
        assertThat(send(PHOTOS, photo, false, reading(photo)).getStatus()).isEqualTo(200);
    }

    @Test
    void aBodyWithoutADeclaredLengthIsCutOffWhileItIsRead() {
        assertThatThrownBy(() -> send(LOGIN, RequestGuard.MAX_BODY_BYTES + 1, true, reading(-1)))
                .isInstanceOf(IOException.class).hasMessage("Request body too large");
    }

    @Test
    void anUnavailableDatabaseIsNotReportedAsAFaultInTheRequest() throws Exception {
        for (var failure : new RuntimeException[] {new DataAccessResourceFailureException("private detail"),
                new CannotCreateTransactionException("private detail")}) {
            var answer = send(LOGIN, 10, false, (request, response) -> { throw failure; });
            assertThat(answer.getStatus()).isEqualTo(503);
            assertThat(answer.getContentAsString()).contains("SERVICE_UNAVAILABLE").doesNotContain("private detail");
        }
    }

    @Test
    void aBrokenConstraintStaysVisibleAsADefect() {
        assertThatThrownBy(() -> send(LOGIN, 10, false, (request, response) -> {
            throw new DataIntegrityViolationException("constraint");
        })).isInstanceOf(DataIntegrityViolationException.class);
    }

    private static FilterChain reading(int expected) {
        return (request, response) -> assertThat(request.getInputStream().readAllBytes()).hasSize(expected);
    }

    private MockHttpServletResponse send(String path, int bytes, boolean chunked, FilterChain chain) throws Exception {
        var request = new MockHttpServletRequest("POST", path) {
            @Override
            public long getContentLengthLong() { return chunked ? -1 : super.getContentLengthLong(); }
        };
        request.setContent(new byte[bytes]);
        var response = new MockHttpServletResponse();
        guard.doFilter(request, response, chain);
        return response;
    }
}
