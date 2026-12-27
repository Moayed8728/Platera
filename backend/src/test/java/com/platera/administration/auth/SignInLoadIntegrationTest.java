package com.platera.administration.auth;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.platera.administration.PostgresIntegrationTest;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;

/** Requests that arrive together: the attempt limit holds, and one account cannot take service away from the others. */
class SignInLoadIntegrationTest extends PostgresIntegrationTest {
    @Test
    void wrongPasswordsSentTogetherAreComparedAtMostFiveTimes() throws Exception {
        register("burst@example.test", PASSWORD);
        var answers = together(40, () -> signIn("burst@example.test", "not the password").andReturn().getResponse().getStatus());
        assertThat(answers).containsOnly(401, 429);
        assertThat(answers.stream().filter(answer -> answer == 401)).hasSize(5);
    }

    @Test
    void passwordChangesOfOneAccountDoNotBlockAnother() throws Exception {
        register("changer@example.test", PASSWORD);
        register("bystander@example.test", PASSWORD);
        var changer = signInToken("changer@example.test", PASSWORD);
        var bystander = signInToken("bystander@example.test", PASSWORD);
        var jobs = new ArrayList<Callable<Integer>>();
        for (int index = 0; index < 40; index++) {
            jobs.add(() -> change(changer, PASSWORD, PASSWORD));
            jobs.add(() -> -mvc.perform(get("/api/v1/users/me").header("Authorization", bearer(bystander)))
                    .andReturn().getResponse().getStatus());
        }
        var answers = together(jobs);
        assertThat(answers.stream().filter(answer -> answer < 0)).hasSize(40).containsOnly(-200);
        assertThat(answers.stream().filter(answer -> answer > 0)).allMatch(answer -> answer == 400 || answer == 429);
    }

    @Test
    void onlyOneOfTwoPasswordChangesWinsAndItEndsEverySession() throws Exception {
        register("twice@example.test", PASSWORD);
        var token = signInToken("twice@example.test", PASSWORD);
        var next = List.of("first new passphrase", "second new passphrase");
        var answers = together(List.of(() -> change(token, PASSWORD, next.get(0)), () -> change(token, PASSWORD, next.get(1))));
        assertThat(answers.stream().filter(answer -> answer == 204)).hasSize(1);
        assertThat(change(token, PASSWORD, "third new passphrase")).isEqualTo(401);
        signIn("twice@example.test", next.get(answers.indexOf(204))).andExpect(status().isOk());
        signIn("twice@example.test", next.get(1 - answers.indexOf(204))).andExpect(status().isUnauthorized());
    }

    @Test
    void anOversizedRequestIsRefusedOnEveryRoute() throws Exception {
        for (var path : List.of("/api/v1/auth/login", "/api/v1/auth/register", "/api/v1/cart", "/api/v1/pantry")) {
            mvc.perform(post(path).contentType(MediaType.APPLICATION_JSON).content(new byte[70_000]))
                    .andExpect(status().is(413)).andExpect(jsonPath("$.code").value("REQUEST_TOO_LARGE"));
        }
    }

    private int change(String token, String current, String replacement) throws Exception {
        return mvc.perform(post("/api/v1/users/me/password").header("Authorization", bearer(token))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"currentPassword\":\"" + current + "\",\"newPassword\":\"" + replacement + "\"}"))
                .andReturn().getResponse().getStatus();
    }

    private static List<Integer> together(int times, Callable<Integer> job) throws Exception {
        return together(java.util.Collections.nCopies(times, job));
    }

    private static List<Integer> together(List<Callable<Integer>> jobs) throws Exception {
        var start = new CountDownLatch(1);
        try (var callers = Executors.newFixedThreadPool(jobs.size())) {
            var running = jobs.stream().map(job -> callers.submit(() -> {
                start.await();
                return job.call();
            })).toList();
            start.countDown();
            var answers = new ArrayList<Integer>();
            for (var answer : running) answers.add(answer.get());
            return answers;
        }
    }
}
