# CORE-007 — Docker Maven bootstrap resilience

Date: 21 December 2026. Responsible human: Moayed Mohamed. Task: [CORE-007 #50](https://github.com/Moayed8728/Platera/issues/50). Branch: `fix/core-CORE-007`, from current main `afc7b9c8c4ef76043bbf3bfe393fa0f4db03f6d7`. Delivery ends at tested commit/push and issue-linked handoff; PR/review/merge/closure belong to the human lead.

## Failure and evidence

[Main run 50726043073](https://github.com/Moayed8728/Platera/actions/runs/50726043073) failed only Compose integration. The image build stopped before compilation at the wrapper's Maven distribution fetch; Backend, Cognitive and OpenAPI, and Mobile passed. The wrapper selected wget and suppressed its diagnostic output, leaving only `Failed to fetch` for the pinned archive. The pasted log does not identify an HTTP status, DNS failure or certificate error.

The pinned URL returned HTTP 200 when checked. A full download inside the exact failing image `eclipse-temurin:21-jdk@sha256:a23dfdaf46f0fed2a5332565fe504fc02cfe0149ca68f6a58722ab96020cf68d` also succeeded (9,395,475 bytes). That image has both wget and GNU timeout. The original transient failure is not reproduced or attributed to a specific cause. No unavailable-version diagnosis, checksum bypass, TLS exception or alternate repository is introduced.

## Change

Docker now runs `.mvn/bootstrap-maven.sh` after copying the wrapper and before copying the POM. It runs the unchanged wrapper's version command with visible download diagnostics, a 120-second timeout, at most three attempts and 5/10-second backoff. The final failure/timeout status is preserved. This creates a reusable distribution layer independent of POM/source edits.

Dependency resolution and packaging remain separate normal Docker steps, so compilation/test/dependency failures are not hidden behind the bootstrap retry. Existing Maven 3.9.16 URL/checksum, generated wrappers, Java/runtime base, application source, Python/Flutter, dependencies and V1–V6 are unchanged. A permanently failing or invalid download still fails the build; this does not guarantee availability during a sustained upstream outage.

`scripts/test_maven_bootstrap.py` uses temporary fake wrapper/sleep commands to check immediate success, one-failure recovery, bounded exhaustion and timeout-status propagation without network or real retry delay. Compose CI runs this check before image startup. See [testing strategy](../TESTING_STRATEGY.md#docker-maven-bootstrap) for Linux/Windows-Docker invocation.

## Actual verification

- Exact-base-image download probe: PASS. Host archive check: HTTP 200. No claim that the original runner/network failure was reproduced.
- Read-only-mounted `python:3.12-slim` running `python scripts/test_maven_bootstrap.py`: **4 tests passed**.
- `docker build --no-cache --progress plain -t platera-core007-backend:check backend`: the new bootstrap layer **passed** with Maven 3.9.16. The later, separate `dependency:go-offline` step failed downloading `org.jooq:jooq:3.21.10`: the connection delivered 3,883,008 of the expected 5,481,275 bytes. This is a distinct dependency-transfer failure, not a bootstrap/test failure.
- `docker build --progress plain -t platera-core007-backend:check backend`: **failed** during the separate dependency step after about six minutes. Maven reported a truncated `org.jetbrains.kotlin:kotlin-build-tools-api:2.4.21` download (106,030 of 468,126 bytes). The successful bootstrap layer was cached. Both full build attempts therefore failed on later transfers; no completed new runtime image is claimed.
- Isolated stack health/outage/recovery/live-contract checks: **not run**, blocked by the incomplete new image. An existing development image would not verify the changed build. No isolated test services were started. The prepared ignored runner uses a separate project/port/volume for a future retry.
- Workflow YAML parsed with PyYAML and the Compose regression command verified: **PASS**.
- Full six-file diff, Markdown local links/fences, `git diff --check` and unchanged wrappers/checksum/dependencies/source/schema/Compose/mobile/Python scope assertions: **PASS**. Latest fetched main remains the recorded base; no merge conflicts occurred.

The attempted image build uses tag `platera-core007-backend:check`; temporary logs/Compose override are under ignored `artifacts/core007/`. The prepared smoke runner targets separate project `platera-core007-check`, backend port 18079 and its own database volume with synthetic credentials. The normal `platera` services/8080 data and other projects remain untouched. Its planned cleanup removes only the isolated containers/networks and preserves its volume.

## Acceptance and next action

Issue #50 is **partially covered**, not ready to close: implementation, four regression cases, CI wiring and documentation are complete; successful full image build and isolated runtime checks remain blocked by the observed dependency-transfer failures. Retry the checked-in Dockerfile build when downloads are stable, then run `scripts/smoke_stack.py --origin <isolated-origin> --exercise-failure` and `scripts/validate_browse_contract.py --origin <isolated-origin>` against that image in a separate Compose project. Do not weaken integrity verification or claim old-image results cover this change. The human lead owns PR/review/merge and may request further scoped build work if transfer failures persist.

Remote CI is not rerun or claimed for this branch-only delivery. The human lead creates any PR and verifies all four final-head Foundation jobs before deciding merge and closure. No PR management, issue closure, force push, direct-main push or settings change is performed.

Contract/schema changes: none. Ownership: Moayed's shared build/dependency infrastructure; no other owner's production module changes. Rollback: revert this scoped commit to restore the previous Docker bootstrap and CI check arrangement; no data or schema rollback is needed.

AI-use disclosure: Codex investigated the supplied failure, drafted the build helper/regression checks and ran the listed verification under Moayed's instruction. Human authorship, module boundaries and assessed disclosure rules remain unchanged.
