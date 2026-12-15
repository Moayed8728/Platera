package com.platera.core.health;

import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.platera.core.config.WebSecurityTestConfiguration;
import java.sql.SQLException;
import javax.sql.DataSource;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(HealthController.class)
@WebSecurityTestConfiguration
@ActiveProfiles("dev")
class DevelopmentCorsTest {
    private static final String CHROME_ORIGIN = "http://localhost:7357";

    @Autowired
    MockMvc mvc;

    @MockitoBean
    DataSource database;

    @MockitoBean
    CognitiveHealthClient cognitive;

    @Test
    void localChromeCanReadReadinessEvenWhenADependencyIsDown() throws Exception {
        when(database.getConnection()).thenThrow(new SQLException());
        mvc.perform(get("/api/v1/health/ready").header("Origin", CHROME_ORIGIN))
                .andExpect(status().isServiceUnavailable())
                .andExpect(header().string("Access-Control-Allow-Origin", CHROME_ORIGIN));
    }

    @Test
    void rejectsOtherBrowserOrigins() throws Exception {
        mvc.perform(get("/api/v1/health").header("Origin", "http://localhost:9999"))
                .andExpect(status().isForbidden())
                .andExpect(header().doesNotExist("Access-Control-Allow-Origin"));
    }

    @Test
    void localBrowserCanPreflightButStillNeedsAuthentication() throws Exception {
        mvc.perform(options("/api/v1/users/me")
                        .header("Origin", CHROME_ORIGIN)
                        .header("Access-Control-Request-Method", "GET"))
                .andExpect(header().string("Access-Control-Allow-Origin", CHROME_ORIGIN));
        mvc.perform(get("/api/v1/users/me").header("Origin", CHROME_ORIGIN))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void permitsExplicitLocalLoginPreflightAndRejectsUntrustedOriginsAndHeaders() throws Exception {
        mvc.perform(options("/api/v1/auth/login")
                        .header("Origin", CHROME_ORIGIN)
                        .header("Access-Control-Request-Method", "POST")
                        .header("Access-Control-Request-Headers", "content-type"))
                .andExpect(status().isOk())
                .andExpect(header().string("Access-Control-Allow-Origin", CHROME_ORIGIN))
                .andExpect(header().doesNotExist("Access-Control-Allow-Credentials"));
        mvc.perform(options("/api/v1/auth/login")
                        .header("Origin", "https://untrusted.invalid")
                        .header("Access-Control-Request-Method", "POST"))
                .andExpect(status().isForbidden());
        mvc.perform(options("/api/v1/auth/login")
                        .header("Origin", CHROME_ORIGIN)
                        .header("Access-Control-Request-Method", "POST")
                        .header("Access-Control-Request-Headers", "x-untrusted"))
                .andExpect(status().isForbidden());
    }
}
