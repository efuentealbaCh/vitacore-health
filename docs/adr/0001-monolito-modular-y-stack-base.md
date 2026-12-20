# ADR-0001: Monolito modular y stack base

- Estado: **Reemplazado** por [ADR-0009](0009-microservicios-y-fronteras.md) en el estilo de arquitectura (2026-12-20). Las demás decisiones de stack siguen vigentes según los ADR que las precisan: [0002](0002-gradle-como-herramienta-de-build.md), [0003](0003-spring-boot-4-2-y-versiones-de-plataforma.md), [0004](0004-fhir-r5-con-hapi-fhir.md) y [0015](0015-observabilidad-distribuida.md).
- Fecha: 2026-12-19
- Fuente: [idea del proyecto](../vitacore-health.md), §3 y §4

> Nota de reemplazo (2026-12-20): el usuario decidió pasar a microservicios para demostrar conocimientos y buenas prácticas, aceptando el mayor costo y plazo. Este ADR se conserva como historia; el texto de abajo no se modificó.

## Contexto
VitaCore es una plataforma backend de agenda médica y ficha clínica que maneja datos de salud (datos sensibles según las leyes chilenas 19.628 y 21.719), debe exponer recursos HL7 FHIR y la desarrolla una sola persona con agentes en 3 a 4 semanas.

## Decisión
Se registran las decisiones ya tomadas en la idea del proyecto, sin añadir otras:
- Monolito modular con cuatro módulos: identidad, agenda, ficha clínica y auditoría.
- Java 21 y Spring Boot 3 (Spring Web, Spring Data JPA, Spring Security, Spring Batch o scheduler para recordatorios). La versión de Spring Boot queda reemplazada por [ADR-0003](0003-spring-boot-4-2-y-versiones-de-plataforma.md) (4.2).
- HAPI FHIR para modelos y validación de `Patient`, `Practitioner`, `Appointment`, `Encounter` y `Observation`.
- PostgreSQL con migraciones Flyway.
- Keycloak como proveedor de identidad (OAuth2/OIDC).
- Redis opcional, solo para caché de disponibilidad.
- Docker Compose para el entorno local; GitHub Actions para build, pruebas y análisis estático.
- JUnit 5, Mockito y Testcontainers; cobertura mínima del 70 % en dominio y servicios.
- Actuator, Micrometer, Prometheus y Grafana, con logs estructurados.

## Alternativas consideradas
- Microservicios desde el inicio: descartado por el costo operativo para una persona y un MVP de 4 semanas; la separación queda abierta si aporta valor.

## Consecuencias
- Un solo despliegue y una sola base de datos. Los límites entre módulos los hace cumplir Spring Modulith ([ADR-0008](0008-estrategia-de-modulos.md)).
- Spring Boot 3.5, la última línea 3.x, terminó su soporte OSS el 30-06-2026. [ADR-0003](0003-spring-boot-4-2-y-versiones-de-plataforma.md) propone Spring Boot 4.2 y reemplaza la mención a «Spring Boot 3» de este ADR.
- Herramienta de build: Gradle ([ADR-0002](0002-gradle-como-herramienta-de-build.md)). Versión FHIR: R5 ([ADR-0004](0004-fhir-r5-con-hapi-fhir.md)).
