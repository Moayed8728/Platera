package com.platera.cognitive;

import com.platera.administration.account.Role;
import com.platera.administration.auth.AuthenticatedUser;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class RecognitionGateController {
    // Merely binding a body would read the upload while recognition is withheld.
    @PostMapping(path = "/api/v1/ingredient-recognitions", consumes = {MediaType.IMAGE_JPEG_VALUE, MediaType.IMAGE_PNG_VALUE})
    public ResponseEntity<ProblemDetail> recognition(@AuthenticationPrincipal AuthenticatedUser user) {
        boolean customer = user != null && user.hasRole(Role.CUSTOMER);
        var status = customer ? HttpStatus.SERVICE_UNAVAILABLE : HttpStatus.FORBIDDEN;
        var problem = ProblemDetail.forStatusAndDetail(status,
                customer ? "Enter the ingredient manually." : "A customer account is required.");
        problem.setProperty("code", customer ? "RECOGNITION_UNAVAILABLE" : "FORBIDDEN");
        return ResponseEntity.status(status).contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .cacheControl(CacheControl.noStore()).body(problem);
    }
}
