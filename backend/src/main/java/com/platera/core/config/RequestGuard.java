package com.platera.core.config;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ReadListener;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletInputStream;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletRequestWrapper;
import jakarta.servlet.http.HttpServletResponse;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import org.springframework.dao.DataAccessResourceFailureException;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.transaction.CannotCreateTransactionException;
import org.springframework.web.filter.OncePerRequestFilter;

/**
 * Bounds the size of every request body before it is parsed, signed in or not. Without it a caller with no account
 * could make the server hold many megabytes per request. It also answers {@code 503} when the account behind a token
 * cannot be read, so that a database outage is not reported as a fault in the request or as an ended session. Other
 * database errors, such as a broken constraint, are defects and stay visible as such.
 */
final class RequestGuard extends OncePerRequestFilter {
    /** Every JSON body in the contracts fits several times over; the largest, a cart of 100 lines, is about 9 KB. */
    static final int MAX_BODY_BYTES = 64 * 1024;
    /** {@code x-max-request-bytes} in docs/contracts/recognition.openapi.yaml. */
    static final int MAX_PHOTO_BYTES = 5 * 1024 * 1024;
    private static final String PHOTOS = "/api/v1/ingredient-recognitions";

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
            throws ServletException, IOException {
        long limit = PHOTOS.equals(request.getRequestURI()) ? MAX_PHOTO_BYTES : MAX_BODY_BYTES;
        if (request.getContentLengthLong() > limit) {
            SecurityConfiguration.writeProblem(response, HttpServletResponse.SC_REQUEST_ENTITY_TOO_LARGE,
                    "Content Too Large", "REQUEST_TOO_LARGE", "The request is too large.");
            return;
        }
        try {
            // A body sent in chunks has no length to check, so it is cut off while it is read.
            chain.doFilter(request.getContentLengthLong() < 0 ? new Bounded(request, limit) : request, response);
        } catch (DataAccessResourceFailureException | TransientDataAccessException | CannotCreateTransactionException unavailable) {
            if (response.isCommitted()) throw unavailable;
            response.reset();
            SecurityConfiguration.writeProblem(response, HttpServletResponse.SC_SERVICE_UNAVAILABLE,
                    "Service Unavailable", "SERVICE_UNAVAILABLE", "PLATERA is temporarily unavailable. Try again soon.");
        }
    }

    private static final class Bounded extends HttpServletRequestWrapper {
        private final long limit;
        private ServletInputStream stream;

        Bounded(HttpServletRequest request, long limit) {
            super(request);
            this.limit = limit;
        }

        @Override
        public ServletInputStream getInputStream() throws IOException {
            if (stream == null) stream = new BoundedStream(super.getInputStream(), limit);
            return stream;
        }

        @Override
        public BufferedReader getReader() throws IOException {
            return new BufferedReader(new InputStreamReader(getInputStream(), StandardCharsets.UTF_8));
        }
    }

    private static final class BoundedStream extends ServletInputStream {
        private final ServletInputStream source;
        private long remaining;

        BoundedStream(ServletInputStream source, long limit) {
            this.source = source;
            this.remaining = limit;
        }

        @Override
        public int read() throws IOException {
            int value = source.read();
            if (value >= 0) count(1);
            return value;
        }

        @Override
        public int read(byte[] target, int offset, int length) throws IOException {
            int read = source.read(target, offset, length);
            if (read > 0) count(read);
            return read;
        }

        private void count(int read) throws IOException {
            remaining -= read;
            if (remaining < 0) throw new IOException("Request body too large");
        }

        @Override
        public boolean isFinished() { return source.isFinished(); }

        @Override
        public boolean isReady() { return source.isReady(); }

        @Override
        public void setReadListener(ReadListener listener) { source.setReadListener(listener); }
    }
}
