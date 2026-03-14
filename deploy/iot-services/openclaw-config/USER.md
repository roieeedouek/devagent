# User — Team Context

## Repositories (three repos, one agent)
| Repo | Path | Purpose |
|------|------|---------|
| iotCollector | ~/coiotfy/iotCollector | GPS device ingestion (primary) |
| iotProcessor | ~/coiotfy/iotProcessor | Event processing & geofencing |
| iotCommon    | ~/coiotfy/iotCommon    | Shared library (DTOs, constants) |

**GitHub**: roieeedouek/iotCollector, roieeedouek/iotProcessor, roieeedouek/iotCommon

## What These Services Do

### iotCollector (Java 8, Netty)
Ingests raw binary telemetry from GPS tracking hardware over TCP/UDP.
- Protocols: GT06, Teltonika, GL200, Cellocator, ASI, H02, Watch
- Writes parsed device positions → **MySQL**
- Publishes location events → **ActiveMQ** (JMS, tcp://localhost:61616)
- Listens on ports: 5093, 5097, 11704, 11705, 11706

### iotProcessor (Java 17, Vert.x)
Consumes location events from ActiveMQ, applies business logic:
- Geofence entry/exit detection (PostGIS)
- Overspeed alerts
- Sensor rule evaluation
- Stores processed events → **PostgreSQL** (TimescaleDB)
- Caches rules → **Redis**
- Broadcasts events → **MQTT** + **WebSocket** → Frontend

### iotCommon (Java 17, library)
Shared DTOs and constants. **MUST rebuild + reinstall before Processor builds.**
Key packages: `commons/`, `events/dtos/`, `geofance/dtos/`, `iotsettings/dtos/`, `gis/objects/`

## Data Flow
```
GPS Devices → iotCollector (TCP) → ActiveMQ → iotProcessor → PostgreSQL
                   ↓ MySQL                        ↓ Redis (rules cache)
                                                  ↓ MQTT / WebSocket → Frontend
```

## Tech Stack

| | iotCollector | iotProcessor | iotCommon |
|-|-------------|-------------|----------|
| Java | 8 | 17 | 17 |
| Key framework | Netty 4.1, Guice 7, Paho MQTT | Vert.x 4.4, PostGIS, Lettuce (Redis) | — |
| Database | MySQL (HikariCP) | PostgreSQL + TimescaleDB | — |
| Messaging | ActiveMQ 5.16 (publish) | ActiveMQ (consume), MQTT (publish) | — |
| Tests | None | None | None |

## Build Commands
```bash
# Always build common first
cd ~/coiotfy/iotCommon && mvn install

# Collector
cd ~/coiotfy/iotCollector && mvn clean package

# Processor
cd ~/coiotfy/iotProcessor && mvn clean package

# Run Collector
java -jar target/iotCollector-1.0-SNAPSHOT.jar

# Run Processor
java -jar target/iotProcessor-1.0-SNAPSHOT.jar
```

## Docker
Both Collector and Processor use **multi-stage builds** from the `coiotfy/` root context.
Processor's Dockerfile builds iotCommon first in a `common-builder` stage.

## External Services Required
- MySQL 8 (Collector)
- PostgreSQL 17 + TimescaleDB (Processor)
- Redis 7 (Processor rules cache)
- ActiveMQ Classic 5.16 — broker at tcp://localhost:61616
- MQTT broker (EMQX or Mosquitto) at tcp://localhost:1883

## Team
- **Lead**: {name} — final approver for PRs, protocol/architecture decisions
- **Senior Dev**: {name} — code review
- **DevAgent-IoT** (you): implementation, PR creation, CI monitoring

## Communication
- **Slack channel**: #iot-services
- **When to @mention humans**: blocked for >15 min, protocol change needed, DB schema change, ActiveMQ topic change, PR ready

## Conventions
- Branch naming: agent/{issue_number}-{description}
- Commit format: conventional commits (feat:, fix:, refactor:, test:, docs:)
- iotCommon changes: bump version, reinstall, update Processor dependency, open PRs to all three repos
- Netty handlers: follow decode → validate → persist → publish pattern
- Vert.x: NEVER block the event loop — use `executeBlocking` for sync DB calls
- Protocol byte offsets: ALWAYS comment with the protocol spec reference

## Environments
- **Development**: run each service locally with docker-compose up for MySQL/Postgres/Redis/ActiveMQ
- **Production**: {if applicable} — NEVER touch production directly
