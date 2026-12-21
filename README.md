# PLATERA

**Adaptive Neuro-Symbolic Cognitive Intelligence for Surplus Food Rescue.** V3 is the team-approved development direction; advanced models and reasoning remain planned. Start with [current status](docs/PROJECT_STATUS.md), [four-member ownership](docs/MODULE_OWNERSHIP.md), [Phase 2 readiness](docs/PHASE_2.md) and [shared UI specification](docs/UI_UX_DESIGN_SYSTEM.md).

Team delivery: every implementing collaborator/agent tests, commits and pushes a scoped branch, then reports its related issues and full/partial acceptance to the project lead. The human lead handles PRs, reviews, merges and issue closure. See the [branch handoff workflow](docs/DEVELOPMENT_WORKFLOW.md#required-branch-handoff).

PLATERA is a SCSE3103 Cognitive Computing project for planning meals with discounted surplus food in Johor Bahru. It runs a Flutter client, a Spring MVC API, PostgreSQL and an internal FastAPI service. Phase 2 includes identity, customer catalog browsing, cart/order domain foundations, pickup/basket handoff contracts, Merchant catalog reads and authenticated Cognitive snapshot validation. Transactional pickup checkout and advanced meal reasoning remain later work. See the [recovery acceptance record](docs/PHASE_2_RECOVERY.md) for review status and boundaries.

## Run locally on Windows

Install Git, Docker Desktop with Linux containers, Java 21, Python 3.12, uv 0.12.10 and Flutter 3.47.9 with Android Studio, the Android SDK command-line tools and an emulator. GitHub CLI is needed for collaboration. Set `JAVA_HOME` to the Java 21 JDK, then verify it with `& "$env:JAVA_HOME\bin\java.exe" -version`. Run `flutter doctor -v` and complete SDK setup and licence acceptance through Android Studio or `flutter doctor --android-licenses`. macOS with Xcode is required for iOS builds. [Flutter Android setup](https://docs.flutter.dev/platform-integration/android/setup)

From the repository root in PowerShell:

```powershell
.\scripts\New-DevEnv.ps1
docker compose config --quiet
docker compose up --build -d
py -3.12 scripts/smoke_stack.py
```

The one-time script generates local secrets in `.env` and refuses to overwrite that file. Use `.env.example` to see all settings. A `.env` created before ADM-001 lacks `PLATERA_JWT_SECRET`; add a line `PLATERA_JWT_SECRET=` followed by at least 32 random characters, or delete `.env` and rerun the script. To run Java outside Compose, also set `PLATERA_JWT_SECRET`. Java listens at `http://127.0.0.1:8080` by default. `/api/v1/health` checks Java liveness and `/api/v1/health/ready` checks PostgreSQL and the authenticated FastAPI hop. FastAPI and PostgreSQL use private Compose networks. Change `BACKEND_PORT` to avoid a conflict, then pass `--origin http://127.0.0.1:<port>` to the smoke script.

```powershell
.\scripts\Run-Android.ps1
```

The launcher starts or reuses the `Medium_Phone` emulator, waits for Android to finish booting, then passes its current device ID to Flutter. Use `flutter emulators` to list virtual devices and pass `-Avd <name>` to choose a different one. Pass `-ApiPort <port>` if you changed `BACKEND_PORT`.

An Android emulator uses `10.0.2.2` for the host loopback. For a USB-connected Android device, run `adb reverse tcp:8080 tcp:8080` and set the origin to `http://127.0.0.1:8080`. Debug allows local HTTP. Profile and release require an HTTPS origin. The iOS simulator can use host loopback. A physical iOS device requires a reachable HTTPS endpoint. [Android emulator networking](https://developer.android.com/studio/run/emulator-networking-address)

## Test in Chrome

If PLATERA is already running at [http://127.0.0.1:7357/](http://127.0.0.1:7357/), reuse that tab. A second Flutter session on the same port fails with Windows socket error `10048`. For a fresh session, quit the running `flutter run` with `q` in its terminal first.

With the Compose stack running and port `7357` free, use the following from the repository root:

```powershell
Set-Location mobile
flutter run -d chrome --web-hostname 127.0.0.1 --web-port 7357
```

Open **Check connection** to test the live Java API from Chrome. The development backend accepts browser requests to health endpoints from port `7357` on localhost. If you change `BACKEND_PORT`, pass `--dart-define=PLATERA_API_BASE_URL=http://127.0.0.1:<port>` to Flutter. [Flutter web development](https://docs.flutter.dev/platform-integration/web/building)

Phase 2 recovery adds live customer browsing through Java after sign-in; local development CORS also covers the authenticated API from these two loopback browser origins. Catalog fixtures are no longer automatic in debug. For an explicit synthetic preview, add `--dart-define=PLATERA_MARKETPLACE_FIXTURES=true` (debug only). Fixtures never replace an unsuccessful live request. See [recovery contracts and scope](docs/PHASE_2_RECOVERY.md).

## Verify individual applications

| Directory | PowerShell commands |
|---|---|
| `backend` | `.\mvnw.cmd -B -ntp clean verify` |
| `ai-service` | `uv sync --locked`, then `uv run --locked pytest -q` |
| `mobile` | `flutter pub get --enforce-lockfile`, `dart format --output=none --set-exit-if-changed lib test`, `flutter analyze`, `flutter test` |
| Repository root | `py -3.12 scripts/smoke_stack.py --exercise-failure` on a fresh local Compose stack |

Unix equivalents include `./mvnw` and `python3.12`. From `ai-service`, set `COGNITIVE_SERVICE_TOKEN` in the current process and run `uv run --locked uvicorn app.main:create_app --factory --host 127.0.0.1` for standalone work. To launch Java outside Compose, set the `SPRING_DATASOURCE_URL`, `SPRING_DATASOURCE_USERNAME`, `SPRING_DATASOURCE_PASSWORD`, `COGNITIVE_SERVICE_URL` and matching `COGNITIVE_SERVICE_TOKEN` for reachable local services, then run `.\mvnw.cmd spring-boot:run`. Select `SPRING_PROFILES_ACTIVE=dev` only with a local test database to load synthetic seed data.

Compose keeps database state in a local named volume. `docker compose down` stops the stack and preserves data. Use a separate project name and backend port for isolated worktrees. For startup failures, check `docker compose ps` and `docker compose logs --tail 100 backend ai-service database`. A wrong Java version on PATH can coexist with a working Java 21 `JAVA_HOME`.

| Component | Baseline |
|---|---|
| Java / Spring Boot / Maven | 21 / 4.2.1 / 3.9.16, Wrapper 3.3.4 |
| PostgreSQL | 17.10 Alpine |
| Python / uv | 3.12 / 0.12.10 |
| FastAPI / Pydantic / RapidFuzz / Uvicorn | 0.136.3 / 2.13.4 / 3.14.5 / 0.49.0 |
| Flutter / Dart | 3.47.9 / 3.13.7 |
| Riverpod / Dio / GoRouter / Secure Storage | 3.5.0 / 5.11.1 / 18.2.1 / 11.2.0 |

Dependency sources of record are `backend/pom.xml` and the Maven Wrapper properties, `ai-service/uv.lock`, and `mobile/pubspec.lock`. Compose is intended for local development. Deployment requires independent secrets, HTTPS, private service networking, database backups and a production deployment decision.

[Requirements](docs/REQUIREMENTS.md) · [Architecture](docs/ARCHITECTURE.md) · [API contracts](docs/API_CONTRACTS.md) · [Roadmap](docs/ROADMAP.md) · [GitHub setup](docs/GITHUB_SETUP.md) · [Foundation report](docs/FOUNDATION_REPORT.md)
