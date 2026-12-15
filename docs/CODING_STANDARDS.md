# Coding standards

Java groups code by business module and keeps MVC controllers, DTO validation, domain services and persistence responsibilities distinct. Use transactional service methods for writes, explicit entity ownership and `BigDecimal` for money. Avoid exposing JPA entities from controllers. Map errors to the approved problem schema and omit secrets or personal data from logs.

Python uses typed Pydantic boundary schemas, pure reasoning functions where practical and deterministic pytest fixtures. Separate matching, reasoning, ranking and evaluation when implementation starts. Pin dependencies via `uv lock` and review lockfile diffs.

Flutter uses feature directories, Riverpod, shared Dio, GoRouter and Material 3. Use shared spacing, accessible labels and states from `lib/core`. Give forms field-level messages and use the common theme. Export route lists from feature modules, group them by role and request one coordinated router change. Centralise secure token handling and session state. All clients validate DTO shapes and handle loading, empty, error and retry states. Format with `dart format`.

Use UTC timestamps, UUID identifiers and monetary conventions described in [DATABASE.md](DATABASE.md). Prefer focused PRs and document important tradeoffs in `docs/decisions/`.
