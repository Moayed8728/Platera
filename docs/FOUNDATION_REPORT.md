# PLATERA foundation report

## A. Executive summary

Phase 0 and Phase 1 established the local development foundation. The Java API, PostgreSQL and Python service run together. Android foundation checks passed locally. The team can start independent work from fixtures, and module owners can review the auth and catalog slices in parallel. Remote collaboration and the final academic design still need the project owner and course decisions below.

## B. Repository structure

The [repository tree](REPOSITORY_TREE.md) shows the actual tracked layout. It includes the three applications, setup scripts, versioned contracts, migration and fixture SQL, CI, issue and PR templates, module task definitions and shared AI instructions. Feature folders will appear with their first owned implementations. Platform-native files were generated for Android and iOS.

## C. Architecture

Flutter calls Java over JSON. Java uses Spring MVC, Spring Security, JPA, Flyway and PostgreSQL and calls Python over the authenticated internal FastAPI endpoint. Python receives validated snapshots for future cognitive reasoning. Java owns authoritative basket, stock, purchase and identity state. [Diagrams and cognitive flow](ARCHITECTURE.md)

## D. Requirements

The course permits a mobile interface and requires an end-to-end cognitive prototype, traceable and permitted knowledge, evaluated results, reliable and responsible design, contribution evidence, documentation and a live demo. The team chose Flutter, simulated Johor Bahru stores, MYR, three roles, explainable recommendations and single-store pickup. Suggested evaluation thresholds and enhancements are proposals. Obtain the approved proposal and AI-use rules before treating the team's choices as approved academic design. [Traceability and exclusions](REQUIREMENTS.md)

## E. Database

The initial migration covers user identities, stores, ingredients, products, listings, inventory and recipes. Java owns writes. The development profile adds a repeatable synthetic fixture with available and expired listings. The transaction, lifecycle and future migration strategy cover checkout, reservations and pickup. [Schema and ownership](DATABASE.md)

## F. API contracts

Two Java health operations, local Python liveness and authenticated Python health are live. Business OpenAPI proposes registration, login, profile, discovery, availability, listing management, pickup, cart, checkout, orders, recipe and recommendation endpoints, substitutions, statistics and admin operations. Stock mutation is a Java module interface. The candidate service payload has bounded snapshots and explainable recommendation outputs. Acceptance of these interfaces is scoped to future owner-reviewed tasks. [Contracts](API_CONTRACTS.md)

## G. AI collaboration

[AGENTS.md](../AGENTS.md) is the canonical entry point. Claude imports it from `CLAUDE.md`. Agents read the same requirements, task, boundaries, tests and decisions. The workflow documents branch sync, scoped Git permissions, CI, human review and how to resume from another agent. [Handover prompts](AI_HANDOVER.md) · [Development workflow](DEVELOPMENT_WORKFLOW.md)

## H. GitHub workflow

The foundation was prepared locally. The [GitHub setup runbook](GITHUB_SETUP.md) contains exact PowerShell and GitHub CLI commands for initial publication, collaborator invitations and issue creation, plus ruleset, CI activation, CODEOWNERS and Projects instructions. The repository owner must choose destination and visibility and verify write access. CODEOWNERS is a commented template until all handles are confirmed.

## I. Verification

| Check | Commands executed | Result |
|---|---|---|
| Tool and Git inspection | `git status --short`, `git remote -v`, `gh auth status`, `gh repo list`, `java -version`, `py -0p`, `uv --version`, `flutter doctor -v`, `docker desktop status` | Git, authenticated GitHub CLI, Java 21 via Android Studio JBR, Python 3.12.7, Flutter 3.47.9 and Docker available. PATH resolves Java 8 and the existing JAVA_HOME path was invalid. The build process used the verified Android Studio JBR. |
| Java | `.\mvnw.cmd -B -ntp clean verify` | 8 tests passed. Initial MVC test configuration lacked active web security; explicit configuration resolved it. |
| Python and OpenAPI | `uv lock`, `uv sync --locked`, `uv run --locked pytest -q` | 10 tests passed, including validation of 4 OpenAPI specs. Updated the dev HTTP client to the supported TestClient transport. |
| Flutter | `flutter pub get`, `dart format lib test`, `flutter analyze`, `flutter test`, `flutter build apk --debug` | Analyzer clean, 2 widget tests passed and Android APK built. Installed the APK with adb on a headless Android emulator and selected Check connection. The app displayed Services online against Compose. adb reported an activity-launch wait timeout before the UI became available. |
| Compose | `docker desktop start --detach`, `docker compose config --quiet`, `docker compose up --build -d`, `py -3.12 scripts/smoke_stack.py --exercise-failure` | PostgreSQL schema and seed passed, Java authenticated to Python, dependency failure produced 503 and recovery produced 200. Initial image build lacked unzip and selected a different Maven archive; the build now installs unzip and verifies the ZIP checksum. |
| Workflow and repo checks | `actionlint -no-color .github/workflows/foundation.yml`, `git diff --cached --check`, `git check-ignore` | Workflow and staged whitespace checks passed. `.env` and the local course reference are ignored. |
| Evaluation tooling | Python 3.12 scorer smoke with synthetic predictions | Verified 30-case basket denominator and wrong-basket detection. Cognitive metrics remain pending feature implementation. |

GitHub Actions jobs could not run on GitHub without a remote. iOS build and test execution require macOS/Xcode. Flutter doctor flagged missing Android SDK command-line tools and unknown licence status. The installed SDK still built a debug APK. Release signing, iOS secure storage entitlement verification and production deployment remain future tasks.

## J. Assignments

| Developer | First task | Responsibility and scope | Dependency and acceptance |
|---|---|---|---|
| Moayed Mohamed | COG-001 | Cognitive Java/Flutter and Python; first change in Python extraction and tests | Local foundation. Deterministic annotations, missing and conflicting cases. |
| Omar Qaid | MKT-001 | Marketplace Java and Flutter, mirrored tests and module docs | Start with fixture. Verify loading, empty, failure and listing UI, then integrate reviewed catalog projection. |
| Garrah Thabit | MER-001 | Merchant Java and Flutter, mirrored tests and module docs | Foundation schema and coordinated catalog review. Verify active/unexpired stock, package units and money. |
| Omar Elnamla | ADM-001 | Admin Java and Flutter, mirrored tests and module docs; core changes coordinated | Reviewed auth contract. Password hashing, verified JWT/profile, role authorization and token lifecycle tests. |

[Full file scopes](MODULE_OWNERSHIP.md) · [Exact teammate prompts and acceptance tests](tasks/README.md#exact-first-task-prompts)

## K. Parallel development

Start extraction, the catalog projection, browse UI with fixtures, and auth contract review in parallel. Live customer browsing requires Merchant's projections. Real role navigation requires verified Java profiles. Cognitive basket results require the recipe and catalog snapshot and approved reasoning contract. Checkout and fulfillment wait for the inventory and order transaction interface.

## L. Remaining risks

Verify academic proposal alignment, AI-use policy, charter and approval path with Dr. Sim. Review merchant permissions, stock and pickup transaction invariants and ownership integration with the four owners. Agree evaluation targets and build a more representative held-out benchmark before making accuracy claims. Set up an approved GitHub repository with visible CI and eligible human reviewers.

## M. Next steps

The intended initial commit message is `chore(core): initialize PLATERA foundation`. Publish using the runbook after approving the destination and sharing permissions. The first PR should activate real CODEOWNERS and record the outcomes of the design and contract reviews. Before inviting members, verify the repository visibility, sharing rights, branch and CI protections, task ownership and responsible AI disclosure requirements.
