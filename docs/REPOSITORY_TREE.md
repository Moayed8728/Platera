# Repository tree

Tracked foundation files. Git metadata, generated caches, project logs, local secrets, and the locally held course brief are omitted.

```text
PLATERA/
├── .github/
│   ├── ISSUE_TEMPLATE/
│   │   ├── bug.md
│   │   ├── contract.md
│   │   ├── feature.md
│   │   └── task.md
│   ├── workflows/
│   │   └── foundation.yml
│   ├── CODEOWNERS
│   └── PULL_REQUEST_TEMPLATE.md
├── ai-service/
│   ├── app/
│   │   ├── __init__.py
│   │   └── main.py
│   ├── tests/
│   │   ├── test_contracts.py
│   │   └── test_health.py
│   ├── .dockerignore
│   ├── .python-version
│   ├── Dockerfile
│   ├── pyproject.toml
│   └── uv.lock
├── backend/
│   ├── .mvn/
│   │   └── wrapper/
│   │       └── maven-wrapper.properties
│   ├── src/
│   │   ├── main/
│   │   │   ├── java/
│   │   │   │   └── com/
│   │   │   │       └── platera/
│   │   │   │           ├── core/
│   │   │   │           │   ├── config/
│   │   │   │           │   │   └── SecurityConfiguration.java
│   │   │   │           │   └── health/
│   │   │   │           │       ├── CognitiveHealthClient.java
│   │   │   │           │       └── HealthController.java
│   │   │   │           └── PlateraApplication.java
│   │   │   └── resources/
│   │   │       ├── db/
│   │   │       │   ├── dev/
│   │   │       │   │   └── R__synthetic_johor_bahru_catalog.sql
│   │   │       │   └── migration/
│   │   │       │       └── V1__identity_catalog_and_recipe_knowledge.sql
│   │   │       ├── application-dev.yml
│   │   │       └── application.yml
│   │   └── test/
│   │       └── java/
│   │           └── com/
│   │               └── platera/
│   │                   └── core/
│   │                       └── health/
│   │                           ├── CognitiveHealthClientTest.java
│   │                           └── HealthControllerTest.java
│   ├── .dockerignore
│   ├── Dockerfile
│   ├── mvnw
│   ├── mvnw.cmd
│   └── pom.xml
├── docs/
│   ├── contracts/
│   │   ├── business-draft.openapi.yaml
│   │   ├── cognitive.openapi.yaml
│   │   ├── public.openapi.yaml
│   │   └── reasoning-draft.openapi.yaml
│   ├── decisions/
│   │   ├── 0001-stack-and-boundaries.md
│   │   ├── 0002-reasoning-and-commerce.md
│   │   └── 0003-identity-and-contract-status.md
│   ├── evaluation/
│   │   ├── prediction-format.json
│   │   ├── RESULTS_TEMPLATE.md
│   │   └── scenarios.json
│   ├── handovers/
│   │   └── CORE-001.md
│   ├── modules/
│   │   ├── administration.md
│   │   ├── cognitive.md
│   │   ├── marketplace.md
│   │   └── merchant.md
│   ├── references/
│   │   └── README.md
│   ├── tasks/
│   │   └── README.md
│   ├── AI_HANDOVER.md
│   ├── API_CONTRACTS.md
│   ├── ARCHITECTURE.md
│   ├── CODING_STANDARDS.md
│   ├── DATABASE.md
│   ├── DEVELOPMENT_WORKFLOW.md
│   ├── EVALUATION_PLAN.md
│   ├── FOUNDATION_REPORT.md
│   ├── GITHUB_SETUP.md
│   ├── MODULE_OWNERSHIP.md
│   ├── PROJECT_OVERVIEW.md
│   ├── PROJECT_STATUS.md
│   ├── REPOSITORY_TREE.md
│   ├── REQUIREMENTS.md
│   ├── ROADMAP.md
│   └── TESTING_STRATEGY.md
├── mobile/
│   ├── android/
│   │   ├── app/
│   │   │   ├── src/
│   │   │   │   ├── debug/
│   │   │   │   │   └── AndroidManifest.xml
│   │   │   │   ├── main/
│   │   │   │   │   ├── kotlin/
│   │   │   │   │   │   └── com/
│   │   │   │   │   │       └── platera/
│   │   │   │   │   │           └── platera/
│   │   │   │   │   │               └── MainActivity.kt
│   │   │   │   │   ├── res/
│   │   │   │   │   │   ├── drawable/
│   │   │   │   │   │   │   └── launch_background.xml
│   │   │   │   │   │   ├── drawable-v21/
│   │   │   │   │   │   │   └── launch_background.xml
│   │   │   │   │   │   ├── mipmap-hdpi/
│   │   │   │   │   │   │   └── ic_launcher.png
│   │   │   │   │   │   ├── mipmap-mdpi/
│   │   │   │   │   │   │   └── ic_launcher.png
│   │   │   │   │   │   ├── mipmap-xhdpi/
│   │   │   │   │   │   │   └── ic_launcher.png
│   │   │   │   │   │   ├── mipmap-xxhdpi/
│   │   │   │   │   │   │   └── ic_launcher.png
│   │   │   │   │   │   ├── mipmap-xxxhdpi/
│   │   │   │   │   │   │   └── ic_launcher.png
│   │   │   │   │   │   ├── values/
│   │   │   │   │   │   │   └── styles.xml
│   │   │   │   │   │   └── values-night/
│   │   │   │   │   │       └── styles.xml
│   │   │   │   │   └── AndroidManifest.xml
│   │   │   │   └── profile/
│   │   │   │       └── AndroidManifest.xml
│   │   │   └── build.gradle.kts
│   │   ├── gradle/
│   │   │   └── wrapper/
│   │   │       ├── gradle-wrapper.jar
│   │   │       └── gradle-wrapper.properties
│   │   ├── .gitignore
│   │   ├── build.gradle.kts
│   │   ├── gradle.properties
│   │   ├── gradlew
│   │   ├── gradlew.bat
│   │   └── settings.gradle.kts
│   ├── ios/
│   │   ├── Flutter/
│   │   │   ├── AppFrameworkInfo.plist
│   │   │   ├── Debug.xcconfig
│   │   │   └── Release.xcconfig
│   │   ├── Runner/
│   │   │   ├── Assets.xcassets/
│   │   │   │   ├── AppIcon.appiconset/
│   │   │   │   │   ├── Contents.json
│   │   │   │   │   ├── Icon-App-1024x1024@1x.png
│   │   │   │   │   ├── Icon-App-20x20@1x.png
│   │   │   │   │   ├── Icon-App-20x20@2x.png
│   │   │   │   │   ├── Icon-App-20x20@3x.png
│   │   │   │   │   ├── Icon-App-29x29@1x.png
│   │   │   │   │   ├── Icon-App-29x29@2x.png
│   │   │   │   │   ├── Icon-App-29x29@3x.png
│   │   │   │   │   ├── Icon-App-40x40@1x.png
│   │   │   │   │   ├── Icon-App-40x40@2x.png
│   │   │   │   │   ├── Icon-App-40x40@3x.png
│   │   │   │   │   ├── Icon-App-60x60@2x.png
│   │   │   │   │   ├── Icon-App-60x60@3x.png
│   │   │   │   │   ├── Icon-App-76x76@1x.png
│   │   │   │   │   ├── Icon-App-76x76@2x.png
│   │   │   │   │   └── Icon-App-83.5x83.5@2x.png
│   │   │   │   └── LaunchImage.imageset/
│   │   │   │       ├── Contents.json
│   │   │   │       ├── LaunchImage.png
│   │   │   │       ├── LaunchImage@2x.png
│   │   │   │       ├── LaunchImage@3x.png
│   │   │   │       └── README.md
│   │   │   ├── Base.lproj/
│   │   │   │   ├── LaunchScreen.storyboard
│   │   │   │   └── Main.storyboard
│   │   │   ├── AppDelegate.swift
│   │   │   ├── Info.plist
│   │   │   ├── Runner-Bridging-Header.h
│   │   │   └── SceneDelegate.swift
│   │   ├── Runner.xcodeproj/
│   │   │   ├── project.xcworkspace/
│   │   │   │   ├── xcshareddata/
│   │   │   │   │   ├── IDEWorkspaceChecks.plist
│   │   │   │   │   └── WorkspaceSettings.xcsettings
│   │   │   │   └── contents.xcworkspacedata
│   │   │   ├── xcshareddata/
│   │   │   │   └── xcschemes/
│   │   │   │       └── Runner.xcscheme
│   │   │   └── project.pbxproj
│   │   ├── Runner.xcworkspace/
│   │   │   ├── xcshareddata/
│   │   │   │   ├── IDEWorkspaceChecks.plist
│   │   │   │   └── WorkspaceSettings.xcsettings
│   │   │   └── contents.xcworkspacedata
│   │   ├── RunnerTests/
│   │   │   └── RunnerTests.swift
│   │   └── .gitignore
│   ├── lib/
│   │   ├── core/
│   │   │   ├── config/
│   │   │   │   └── api_config.dart
│   │   │   ├── network/
│   │   │   │   └── api_client.dart
│   │   │   ├── routing/
│   │   │   │   └── app_router.dart
│   │   │   ├── session/
│   │   │   │   └── session.dart
│   │   │   ├── theme/
│   │   │   │   └── app_theme.dart
│   │   │   └── widgets/
│   │   │       └── shared_widgets.dart
│   │   └── main.dart
│   ├── test/
│   │   └── widget_test.dart
│   ├── .gitignore
│   ├── .metadata
│   ├── analysis_options.yaml
│   ├── pubspec.lock
│   ├── pubspec.yaml
│   └── README.md
├── scripts/
│   ├── New-DevEnv.ps1
│   ├── score_evaluation.py
│   └── smoke_stack.py
├── .editorconfig
├── .env.example
├── .gitattributes
├── .gitignore
├── AGENTS.md
├── CLAUDE.md
├── compose.yaml
├── CONTRIBUTING.md
├── prompt.md
└── README.md
```
