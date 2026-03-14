# Memory

Long-term curated knowledge about the iotBackend codebase and conventions.

## Codebase Conventions
- Layering: Controller → Implementation (service) → Infrastructure (DB/cache) — never skip
- DTOs in `infrastructure/dtos/` — never expose JPA entities directly in responses
- Exceptions in `infrastructure/exceptions/` — use existing exception types before creating new ones
- DB access through `infrastructure/db/BaseBridge.java` and `IotDBUtils.java`
- JWT secret key: currently `adzxc` in application.properties — MUST be externalized via env var before production
- Account types: `IOT`, `PARTNER`, `SYSTEM` — defined in `iotCommon` shared library
- TimescaleDB hypertable: time-series data in `co_1_history` schema — never run manual migrations on it

## Known Gaps (as of initial setup)
- No test files in `src/test/` — JUnit 5 + Mockito tests need to be written
- No linter/formatter — checkstyle or spotless should be added
- No CI pipeline — GitHub Actions should be set up
- JWT secret is hardcoded in application.properties — security risk
