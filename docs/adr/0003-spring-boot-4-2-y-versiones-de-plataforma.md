# ADR-0003: Spring Boot 4.2 y versiones de la plataforma

- Estado: Propuesto (pendiente de ✅arquitectura)
- Fecha: 2026-12-20
- Decisión del usuario: usar la versión de Spring Boot que esté recibiendo soporte; mantener Java 21 salvo razón de peso.
- Sustituye: la mención a «Spring Boot 3» de [ADR-0001](0001-monolito-modular-y-stack-base.md) y de la [idea del proyecto](../vitacore-health.md).

## Contexto
La idea fija Spring Boot 3, pero la última línea 3.x (3.5) terminó su soporte OSS el 30-06-2026. VitaCore se diseña como sistema productivo con datos de salud reales, así que necesita parches de seguridad durante toda su vida. Datos verificados el 2026-12-20 en la API oficial de generaciones de Spring y en endoflife.date:

| Línea | Lanzamiento | Fin soporte OSS | Último parche |
| --- | --- | --- | --- |
| 3.5 | 2025-05-31 | 2026-06-30 (terminado) | 3.5.16 |
| 4.0 | 2025-11-30 | 2026-12-31 (en 11 días) | 4.0.11 |
| 4.1 | 2026-06-30 | 2027-07-31 | 4.1.4 |
| 4.2 | 2026-11-30 | 2027-12-31 | 4.2.1 (2026-12-17) |

HAPI FHIR, la única dependencia grande fuera del ecosistema Spring, pasó a Spring Boot 4 en la versión 9.0.0 (2026-11-19): «HAPI FHIR now builds on Spring Boot 4.0, Spring Framework 7.0, Hibernate ORM 7.2, Hibernate Search 8.2 and Jakarta EE 11» y migró de Jackson 2 a Jackson 3. Las versiones 8.x siguen en Spring Boot 3.5 y no conviven con Boot 4.

## Decisión
Spring Boot **4.2.1** sobre **Java 21** (LTS). Versiones recomendadas:

| Componente | Versión | Cómo se fija | Nota |
| --- | --- | --- | --- |
| JDK | Temurin 21 (21.0.13 o posterior) | Toolchain de Gradle e imagen base | Soporte de Temurin 21 hasta 2031-09-30. Boot 4.2 admite de Java 17 a 27 |
| Spring Boot | 4.2.1 | Plugin `org.springframework.boot` | OSS hasta 2027-12-31 |
| Spring Framework | 7.1.x | BOM de Boot | 7.1.0 en Boot 4.2.0 |
| Spring Security (incl. OAuth2 Resource Server) | 7.2.x | BOM de Boot | Sin adaptador de Keycloak (ver abajo) |
| Spring Data JPA / Hibernate ORM | 2026.1 / 7.4.x | BOM de Boot | Hibernate 7.4.15.Final en Boot 4.2.0 |
| Spring Batch | 6.1.x | BOM de Boot | Solo si se adopta para recordatorios (pendiente, fase 4) |
| Spring Modulith | 2.2.0 | BOM `spring-modulith-bom` | Generación publicada junto a Boot 4.2 ([ADR-0008](0008-estrategia-de-modulos.md)) |
| Flyway | 12.11.x | BOM de Boot | En Boot 4 la autoconfiguración exige el starter `spring-boot-starter-flyway` (verificar al crear el build) |
| Jackson | 3.1.x (`tools.jackson`) | BOM de Boot | El BOM sigue gestionando Jackson 2.21 para librerías que lo necesiten |
| HAPI FHIR | 9.0.0 | Catálogo de versiones | Solo módulos sin JPA ([ADR-0004](0004-fhir-r5-con-hapi-fhir.md)) |
| PostgreSQL (servidor) | 18 (18.7 o posterior) | Imagen de Compose y de Testcontainers | Soporte hasta 2030-11-14. La 19.0 salió el 2026-11-19: se reevalúa tras la 19.2 |
| Driver PostgreSQL | 42.7.x | BOM de Boot | 42.7.14 en Boot 4.2.0 |
| Keycloak (servidor) | 26.8.3 | Imagen `quay.io/keycloak/keycloak:26.8.3` | Mismo tag en Compose, Testcontainers y producción |
| Testcontainers | 2.0.x | BOM de Boot | 2.0.5 en Boot 4.2.0. Los artefactos cambian de nombre (`testcontainers-postgresql`) |
| testcontainers-keycloak | 4.4.1 | Catálogo de versiones | Compilado contra Testcontainers 2.0.5 y Keycloak 26.8.2 |
| JUnit Jupiter / Mockito | 6.1.x / 5.24.x | BOM de Boot | |
| springdoc-openapi | 3.3.0 | Catálogo de versiones | La línea 3.x es la de Boot 4; confirmar su matriz para 4.2 en la tarea de spike |
| Gradle | 9.9.4 | Wrapper | Boot 4.2 admite Gradle 8.14+ y 9.x ([ADR-0002](0002-gradle-como-herramienta-de-build.md)) |

Integración con Keycloak: Spring Security OAuth2 Resource Server con JWT (validación por JWKS del realm). No se usa el adaptador Java de Keycloak: fue deprecado en Keycloak 24 y retirado en su mayoría en Keycloak 25.

Java 21 se mantiene: es LTS con soporte largo, HAPI FHIR exige como mínimo JDK 17 y no hay una función de Java 25 que este diseño necesite. Pasar a Java 25 queda como mejora posterior sin cambio de arquitectura.

## Alternativas consideradas
- Spring Boot 3.5.x: sin parches OSS desde el 2026-06-30 (solo soporte comercial). Descartada para un sistema con datos de salud.
- Spring Boot 4.0.x: es la línea contra la que compila HAPI FHIR 9.0.0, pero su soporte OSS termina el 2026-12-31. Descartada.
- Spring Boot 4.1.x: soporte hasta 2027-07-31, cinco meses menos que 4.2 y sin ventaja de compatibilidad sobre 4.2.

## Consecuencias
- HAPI FHIR 9.0.0 compila contra Spring Framework 7.0 y Jackson 3.0, y VitaCore usará Spring 7.1 y Jackson 3.1. Como solo se usan módulos de HAPI sin JPA (estructuras, servidor REST y validación), el riesgo es bajo pero no nulo: la primera tarea de la fase 1 es un spike que lo comprueba ([plan](../arquitectura/fase-1-plan.md), tarea F1-01). Si falla, las salidas son fijar las versiones conflictivas o esperar HAPI 9.2 (anunciado para el 2027-02-18), no volver a Boot 3.
- La línea 4.2 deja de tener soporte OSS el 2027-12-31: hay que planificar el salto a la línea siguiente antes de esa fecha (registrado en [pendientes](../pending.md)).
- Las versiones con «.x» se fijan al parche más reciente al crear el build. Dependabot propone las subidas de parche y cada subida pasa por `./gradlew check`.

## Fuentes (consultadas el 2026-12-20)
- [API de generaciones de Spring Boot](https://api.spring.io/projects/spring-boot/generations) y [endoflife.date/spring-boot](https://endoflife.date/spring-boot)
- [Requisitos de sistema de Spring Boot 4.2](https://docs.spring.io/spring-boot/system-requirements.html) y [versiones de dependencias](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html)
- [Notas de versión de Spring Boot 4.2](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.2-Release-Notes)
- [Changelog de HAPI FHIR](https://hapifhir.io/hapi-fhir/docs/introduction/changelog.html) (9.0.0) y [hilo «Spring 7/Boot 4»](https://groups.google.com/g/hapi-fhir/c/iSsodoRfuvI)
- [Generaciones de Spring Modulith](https://api.spring.io/projects/spring-modulith/generations)
- [Descargas de Keycloak](https://www.keycloak.org/downloads) y [notas de versión](https://www.keycloak.org/docs/latest/release_notes/index.html)
- [testcontainers-keycloak en Maven Central](https://central.sonatype.com/artifact/com.github.dasniko/testcontainers-keycloak)
- [endoflife.date/postgresql](https://endoflife.date/postgresql), [endoflife.date/eclipse-temurin](https://endoflife.date/eclipse-temurin), [Gradle releases](https://gradle.org/releases/), [springdoc-openapi](https://springdoc.org/)
