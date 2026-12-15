package com.platera.core.health;

import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.platera.core.config.SecurityConfiguration;
import java.sql.Connection;
import javax.sql.DataSource;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(HealthController.class)
@Import(SecurityConfiguration.class)
class HealthControllerTest {
    @Autowired
    MockMvc mvc;

    @MockitoBean
    DataSource database;

    @MockitoBean
    CognitiveHealthClient cognitive;

    @BeforeEach
    void configureDatabase() throws Exception {
        var connection = org.mockito.Mockito.mock(Connection.class);
        when(database.getConnection()).thenReturn(connection);
        when(connection.isValid(2)).thenReturn(true);
    }

    @Test
    void healthIsAccessibleWithoutAuthentication() throws Exception {
        mvc.perform(get("/api/v1/health"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.status").value("up"));
    }

    @Test
    void readinessPassesWhenDependenciesRespond() throws Exception {
        when(cognitive.ready()).thenReturn(true);
        mvc.perform(get("/api/v1/health/ready"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.status").value("up"));
    }

    @Test
    void readinessFailsWhenCognitiveServiceIsUnavailable() throws Exception {
        mvc.perform(get("/api/v1/health/ready"))
                .andExpect(status().isServiceUnavailable()).andExpect(jsonPath("$.status").value("down"));
    }

    @Test
    void readinessFailsWhenDatabaseIsUnavailable() throws Exception {
        when(database.getConnection()).thenThrow(new java.sql.SQLException());
        when(cognitive.ready()).thenReturn(true);
        mvc.perform(get("/api/v1/health/ready"))
                .andExpect(status().isServiceUnavailable()).andExpect(jsonPath("$.status").value("down"));
    }

    @Test
    void businessRoutesAreClosedDuringFoundation() throws Exception {
        mvc.perform(get("/api/v1/users/me")).andExpect(status().isUnauthorized());
    }

    @Test
    void frontendOriginIsNotEnabledByDefault() throws Exception {
        mvc.perform(get("/api/v1/health").header("Origin", "http://localhost:7357"))
                .andExpect(header().doesNotExist("Access-Control-Allow-Origin"));
    }
}
