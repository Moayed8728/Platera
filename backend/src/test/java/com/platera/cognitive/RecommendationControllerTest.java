package com.platera.cognitive;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.platera.administration.account.Role;
import com.platera.administration.auth.AuthenticatedUser;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.core.MethodParameter;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.bind.support.WebDataBinderFactory;
import org.springframework.web.context.request.NativeWebRequest;
import org.springframework.web.method.support.HandlerMethodArgumentResolver;
import org.springframework.web.method.support.ModelAndViewContainer;

class RecommendationControllerTest {
    private final PublicRecommendations service = mock(PublicRecommendations.class);
    private final AuthenticatedUser user = new AuthenticatedUser(UUID.randomUUID(), Role.CUSTOMER, false);
    private final MockMvc mvc = MockMvcBuilders
            .standaloneSetup(new RecommendationController(service, mock(RecommendationQuotes.class),
                    new RequestLimits(java.time.Clock.systemUTC()),
                    mock(PantryStore.class), mock(PreferenceStore.class), java.time.Clock.systemUTC()))
            .setCustomArgumentResolvers(new HandlerMethodArgumentResolver() {
                @Override
                public boolean supportsParameter(MethodParameter parameter) {
                    return parameter.getParameterType() == AuthenticatedUser.class;
                }

                @Override
                public Object resolveArgument(MethodParameter parameter, ModelAndViewContainer model,
                                              NativeWebRequest request, WebDataBinderFactory factory) {
                    return user;
                }
            }).build();

    @ParameterizedTest
    @ValueSource(strings = {"{", "{}", "{\"text\":42}", "{\"text\":\"RM20 for two\",\"contractVersion\":3}",
            "{\"text\":\"RM20 for two\",\"contractVersion\":null}", "{\"text\":\"RM20 for two\",\"accountId\":\"x\"}",
            "{\"text\":\"a\",\"text\":\"b\"}", "{\"text\":\"RM20 for two\"} {}",
            "{\"text\":\"RM20 for two\",\"contractVersion\":2,\"confirmedInputs\":{\"pantry\":{}}}"})
    void rejectsInvalidBodyBeforeCallingProvider(String body) throws Exception {
        assertInvalid(body);
    }

    private void assertInvalid(String body) throws Exception {
        mvc.perform(post("/api/v1/recommendations").contentType(MediaType.APPLICATION_JSON).content(body))
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.code").value("VALIDATION_FAILED"));
        verifyNoInteractions(service);
    }

    @Test
    void capsBodySizeEvenWhenJsonIsOtherwiseValid() throws Exception {
        assertInvalid(" ".repeat(8192) + "{\"text\":\"RM20 for two\"}");
    }

    @ParameterizedTest
    @ValueSource(strings = {"SERVICE_UNAVAILABLE", "SNAPSHOT_UNAVAILABLE", "INVALID_RESPONSE", "SNAPSHOT_REJECTED"})
    void translatesProviderFailureToSafeUnavailableProblem(String failure) throws Exception {
        when(service.recommend("RM20 for two", false)).thenThrow(new RecommendationClient.Failure(failure));
        mvc.perform(post("/api/v1/recommendations").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"text\":\"RM20 for two\"}"))
                .andExpect(status().isServiceUnavailable()).andExpect(header().string("Cache-Control", "no-store"))
                .andExpect(jsonPath("$.code").value("COGNITIVE_UNAVAILABLE"));
    }
}
