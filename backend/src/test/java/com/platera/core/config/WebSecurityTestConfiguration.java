package com.platera.core.config;

import com.platera.administration.account.UserAccountRepository;
import com.platera.administration.auth.AccountJwtAuthenticationConverter;
import com.platera.administration.auth.AuthenticationConfiguration;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

/** Loads the real security filter chain in a {@code @WebMvcTest} slice, with a mocked account repository. */
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@Import({SecurityConfiguration.class, AuthenticationConfiguration.class, AccountJwtAuthenticationConverter.class})
@TestPropertySource(properties = "platera.security.jwt.secret=" + WebSecurityTestConfiguration.TEST_JWT_SECRET)
@MockitoBean(types = UserAccountRepository.class)
public @interface WebSecurityTestConfiguration {
    /** Test-only signing secret. Never use outside tests. */
    String TEST_JWT_SECRET = "test-only-jwt-secret-0123456789abcdef";
}
