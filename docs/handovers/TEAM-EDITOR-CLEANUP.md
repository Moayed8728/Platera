# Team editor diagnostics and Git attribution

Date: 2026-12-18. Requested by the project owner. Branch: `fix/team-editor-cleanup`, based on shared `origin/main` at `6848e0f`. Scope: the seven editor diagnostics shown by the owner and automatic AI co-author credits. Administration and core ownership remain unchanged; affected-owner review is required for the shared dependency/configuration changes.

## Changes

| Reported diagnostic | Resolution |
|---|---|
| Two deprecated `server.error` settings | Use `spring.web.error.include-message` and `spring.web.error.include-stacktrace`, both `never` |
| Unknown `platera` configuration | Generate configuration metadata from the existing `@ConfigurationProperties` records during compilation |
| Spring Boot patch and minor update notices | Upgrade the parent from 4.1.3 to the published 4.2.1 release; Java remains 21 |
| Common controller mapping prefix | Put `/api/v1` on AuthController; preserve each public endpoint |
| String property references in merchant sorting | Use `TypedPropertyPath` method references for createdAt and id, in the same ascending order |

Keep compiler 3.15.0 and Surefire 3.5.6, the previously executing tool versions. A trial with the new parent defaults (compiler 3.16.0 / Surefire 3.6.1) compiled successfully but produced neither configuration metadata nor test reports. This is not accepted as verification. Explicit processor configuration produces all seven custom property definitions; Surefire now fails when no tests are discovered. The processor is absent from the application runtime archive.

Project settings disable VS Code's AI co-author option and Claude's commit/PR attribution strings. AGENTS.md assigns Git authorship to responsible humans while retaining AI-use disclosure in handovers and assessed materials. Personal editor files and Claude local settings stay ignored. Existing human co-author credits are preserved. These settings control attribution; they do not revoke installed applications or a teammate's tools.

No API payload, public route, database schema or migration changes. README and the stack ADR reflect the new Spring Boot baseline.

## Verification

- `backend/mvnw.cmd -B -ntp clean verify`, using isolated PostgreSQL 17 and live authenticated FastAPI: **96 tests, 0 failures, 0 errors, 0 skipped; BUILD SUCCESS**.
- Generated metadata inspection: all seven Cognitive/JWT settings present. Packaged JAR inspection: configuration processor excluded from runtime.
- Both project settings files parse as JSON. `.env`, Claude local settings and other editor files remain ignored. `git diff --check` passes.
- `docker compose -p platera-team-check -f compose.yaml -f artifacts/team-check/compose.override.yml build backend`: PASS; image rebuilt with Spring Boot 4.2.1 on Linux/Java 21.
- With the isolated COMPOSE_PROJECT_NAME/absolute COMPOSE_FILE settings, `uv --directory ai-service run --locked python ../scripts/smoke_stack.py --origin http://127.0.0.1:18059 --exercise-failure`: PASS, including database fixtures, normal readiness, Python outage and recovery.
- `uv --directory ai-service run --locked python ../scripts/validate_browse_contract.py --origin http://127.0.0.1:18059`: PASS, including live browse OpenAPI, login/profile, denied writes/admin access and development CORS.
- Flutter and Python sources are unchanged; all four Foundation jobs must still pass on the PR head before merge. Independent affected-owner review remains required.

Test services use the separate `platera-team-check` Compose project, its own named database volume and loopback ports 18059/18259/54359. Its temporary override and logs are under ignored `artifacts/team-check/`; this does not change the checked-in private service networks. An initial test attempt could not reach ports on internal-only Docker networks; the test override now connects only these disposable services to the test ingress network. An initial smoke invocation also needed absolute COMPOSE_FILE paths because `uv --directory` changes the working directory. Neither failed attempt counts as passing verification.

## Historical credits and team safety

GitHub collaborators are the three human teammates; neither AI identity appears in that access roster. The current remote main has one Copilot co-author trailer (`913b32d`). Claude trailers exist in obsolete local history; the earlier local reconciliation commit `c70e7ea` preserves that history. This feature branch deliberately starts from remote main and does not merge that obsolete history back. Do not push the old local main to restore obsolete credits.

A separate bare repository at `../Platera-Attribution-Review.git` holds a proposed metadata-only history cleanup: main `6848e0f` becomes `df43118`, six commit IDs change, and every corresponding file tree is identical. No history rewrite has been pushed. Removing existing co-author trailers requires explicit owner approval to rewrite the shared branch and coordinate teammate resynchronization, overriding the normal prohibition on force-pushing shared history. GitHub may retain cached contributor icons after a rewrite. A normal pull request cannot remove existing ancestor commit messages.

Before any approved rewrite, fetch and recheck all remote heads, retain a local bundle backup, regenerate the cleanup against the final reviewed feature head as well as main, and verify trees and human authorship. Teammates must save local work and start clean branches from the updated remote; replay only their unmerged commits. They must not merge an old main back into the rewritten history. No teammate worktree has been reset or rewritten.

AI-use disclosure: OpenAI Codex investigated the reported diagnostics, implemented these changes and ran the listed checks under the owner's authorization. Human review and the course-specific AI-use policy/disclosure requirements remain as documented in the academic references.
