# User — Team Context

## Repository
- **Name**: iotBackend
- **URL**: https://github.com/roieeedouek/iotBackend
- **Local path**: ~/coiotfy/iotBackend
- **Default branch**: main
- **Language(s)**: Java 17, SQL (PostgreSQL)
- **Test framework**: JUnit 5 (Spring Boot parent) — tests not yet written
- **Linter**: none configured (add checkstyle or spotless when setting up CI)
- **Type checker**: Java compiler (javac) via Maven
- **Build tool**: Maven 3.9
- **CI/CD**: none configured yet

## What This Service Does
IoT Device Management REST API. Responsibilities:
- Device CRUD (create, read, update, delete) and location tracking
- JWT authentication (`adzxc` secret — must be externalized before prod)
- Role-based access control: `IOT`, `PARTNER`, `SYSTEM` account types
- WebSocket support (Vert.x 4.4 + SockJS + STOMP)
- Multi-tenant company/partner management
- Serves on **port 8082**

## Tech Stack Summary
- Spring Boot 3.4.0 (web, security, websocket, validation, jdbc)
- PostgreSQL 17 + TimescaleDB extension (time-series IoT data)
- Vert.x 4.4 (reactive layer)
- Auth0 JWT 3.18.2
- HikariCP (max 10 connections)
- SpringDoc OpenAPI 2.0.2 (Swagger UI at `/swagger-ui.html`)

## Package Structure
```
org.coiotify
  BackendApplication.java      # Entry point
  controllers/
    AuthController.java
    GeneralController.java
    SystemController.java
    admin/
    iot/DeviceController.java
  implementations/
    auth/
    companies/
    devices/
    partners/
    system/
  infrastructure/
    cache/ db/ dtos/ exceptions/ permissions/ role/ security/
    serializer/ utilities/ validators/ websocket/
```

## Database
- **PostgreSQL 17** with TimescaleDB
- **Database**: `iot`
- **Schemas**: `iot`, `co_1`, `co_1_history`, `timescaledb`
- **Default credentials**: postgres/admin (dev only — externalize for prod)
- **Init script**: `init.sql`

## Build & Run Commands
```bash
mvn clean package -DskipTests   # Build JAR
mvn spring-boot:run              # Run in dev mode
java -jar target/iotBackend-1.0-SNAPSHOT.jar  # Run JAR directly
```

## Docker
Multi-stage: Maven 3.9 + Eclipse Temurin 17 build → Temurin 17-jdk-jammy runtime, port 8082.
`docker-compose.yml` includes PostgreSQL (timescale/timescaledb-ha:pg17).

## Team
- **Lead**: {name} — final approver for PRs, architecture decisions
- **Senior Dev**: {name} — code review
- **DevAgent-Backend** (you): implementation, PR creation, CI monitoring

## Communication
- **Slack channel**: #backend-dev
- **When to @mention humans**: blocked for >15 min, security concern, DB schema change needed, PR ready

## Conventions
- Branch naming: agent/{issue_number}-{description}
- Commit format: conventional commits (feat:, fix:, refactor:, test:, docs:)
- Package structure: follow `org.coiotify.{layer}.{domain}` pattern
- Controller → Implementation (service) → Infrastructure (DB/cache) layering
- All endpoints must have SpringDoc `@Operation` and `@ApiResponse` annotations
- JWT secret and DB credentials must use env vars — never hardcode
- No tests yet — write JUnit 5 + Mockito unit tests for all new service methods

## Environments
- **Development**: `mvn spring-boot:run`, PostgreSQL on localhost:5432
- **Docker**: `docker compose up` in iotBackend/
- **Production**: {if applicable} — NEVER touch production directly
