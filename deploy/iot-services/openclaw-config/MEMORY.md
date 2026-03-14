# Memory

Long-term curated knowledge about the iotCollector, iotProcessor, and iotCommon codebases.

## Architecture Rules
- iotCommon is a shared library — any change requires coordinated PRs to Collector and/or Processor
- Build order: iotCommon → iotCollector / iotProcessor (independently)
- iotCollector publishes to ActiveMQ; iotProcessor consumes from it — queue names must stay in sync

## iotCollector Conventions (Java 8 / Netty)
- Netty pipeline: Decoder → Validator → Persister → Publisher
- Each GPS protocol lives in `com.iot.collector.protocol.{ProtocolName}/`
- Binary protocol implementations: comment every byte offset with spec reference
- Device positions written to MySQL via HikariCP connection pool
- Published to ActiveMQ JMS queue after successful MySQL write

## iotProcessor Conventions (Java 17 / Vert.x)
- NEVER block the Vert.x event loop — use `executeBlocking` for any sync DB/Redis calls
- Geofence logic uses PostGIS spatial queries — test with real polygon boundary cases
- Rules are Redis-cached — cache invalidation triggers when rules change in DB
- Event processing order: parse → geofence check → sensor check → overspeed check → publish

## iotCommon Conventions
- Package: `org.coiotify.share.*`
- Domain enums (EventType, SensorType, DeviceState) live in `commons/IotConstants.java`
- After any change: `mvn install` locally, then rebuild dependents

## Known Gaps (as of initial setup)
- No tests in any of the three repos — JUnit 5 tests need to be added
- iotCollector uses Java 8 — upgrade path to Java 17 should be planned
- No CI pipeline in any repo — GitHub Actions should be added
- No linter in any repo — checkstyle should be configured
