# ADR-0002: Gradle multiproyecto como herramienta de build

- Estado: Aceptado (aprobado por el usuario el 2026-12-21)
- Fecha: 2026-12-20 (revisado para microservicios; la versión del 2026-12-19 proponía Maven y la primera del 2026-12-20, un solo proyecto Gradle)
- Decisión del usuario: Gradle con Kotlin DSL, por ser lo más usado en banca y salud; ahora como monorepo multiproyecto con *convention plugins* y catálogo de versiones.

## Contexto
La idea del proyecto no fija herramienta de build. Con microservicios ([ADR-0009](0009-microservicios-y-fronteras.md)) hay cinco desplegables y varias librerías técnicas compartidas en un mismo repositorio. Todos deben compilarse con la misma configuración (Java 21, formato, análisis estático, pruebas, cobertura y documentación) sin copiarla en cada proyecto, y cada servicio debe poder construirse, probarse y ejecutarse por separado.

## Decisión
Gradle con Kotlin DSL y Gradle Wrapper (`./gradlew`, versión y suma SHA-256 de la distribución fijadas en `gradle/wrapper/gradle-wrapper.properties`). Versión recomendada: Gradle 9.9.4, compatible con Spring Boot 4.2 ([ADR-0003](0003-spring-boot-4-2-y-versiones-de-plataforma.md)).

- **Monorepo multiproyecto:** `settings.gradle.kts` incluye `services:gateway`, `services:identity`, `services:scheduling`, `services:clinicalrecord`, `services:audit` y las librerías de `libs/` ([plan de la fase 1](../arquitectura/fase-1-plan.md#estructura-del-repositorio)). Un servicio puede depender de librerías, nunca de otro servicio.
- **Convention plugins** en un build incluido `build-logic/` (*precompiled script plugins*):
  - `vitacore.java-conventions`: toolchain Java 21, Spotless, Error Prone con NullAway, JaCoCo, suite `integrationTest` y Javadoc con *doclint*;
  - `vitacore.library-conventions`: librería Java sin Spring Boot ejecutable;
  - `vitacore.service-conventions`: plugin de Spring Boot, `bootJar`, BOM de Spring Boot y de Spring Cloud, y umbral de cobertura;
  - `vitacore.avro-conventions`: genera las clases Java desde `contracts/avro/` con `avro-compiler`. Es la única tarea a medida además de la suite de integración y la cobertura, porque el plugin de Gradle para Avro más usado está archivado ([ADR-0010](0010-mensajeria-con-kafka-y-eventos.md)).
- **Catálogo de versiones** `gradle/libs.versions.toml`, accesible también desde `build-logic`. Las librerías de Spring las gestionan los BOM de Spring Boot y de Spring Cloud; el catálogo fija lo demás (HAPI FHIR, springdoc, Avro, el serializador de Confluent, Tink y testcontainers-keycloak).
- **Pruebas:** unitarias en `src/test/java` (`*Test.java`, tarea `test`, sin Docker). Integración en `src/integrationTest/java` (`*IT.java`, plugin JVM Test Suite) con Testcontainers: PostgreSQL, Keycloak, Kafka y Schema Registry reales; sin H2 ni brokers en memoria.
- **`check`** de cada proyecto depende de `test`, `integrationTest`, formato, análisis estático, Javadoc y `jacocoTestCoverageVerification`, que combina ambas suites y falla bajo el 70 % de líneas en `domain` y `application` de cada servicio.
- **Repositorios:** Maven Central y, solo para el grupo `io.confluent`, el repositorio de Confluent (contenido exclusivo por grupo).
- Caché de build y *configuration cache* activadas, para que un cambio en un servicio no recompile los demás.

Comandos acordados:

| Comando | Qué hace | Necesita Docker |
| --- | --- | --- |
| `./gradlew compileJava` | Compila todos los proyectos | No |
| `./gradlew test` | Unitarias y reglas de ArchUnit de todo el monorepo | No |
| `./gradlew integrationTest` | Integración con Testcontainers de todo el monorepo | Sí |
| `./gradlew check` | Todo lo anterior, formato, análisis estático, Javadoc, compatibilidad de esquemas Avro, contrato OpenAPI y cobertura ≥ 70 % por servicio | Sí |
| `./gradlew :services:<servicio>:check` | Lo mismo para un servicio (y las librerías que usa) | Sí |
| `./gradlew :services:<servicio>:bootRun` | Ejecuta un servicio con el perfil `local` contra la infraestructura de Compose | Sí (la infraestructura) |
| `./gradlew :libs:<librería>:test` | Unitarias de una librería | No |

## Alternativas consideradas
- **Maven multimódulo con wrapper:** declarativo y predecible. Se descarta por decisión del usuario; el costo es que el build es código y se revisa como tal.
- **Un repositorio por servicio (polyrepo):** despliegues y permisos más aislados, pero cada cambio de una librería compartida o de un contrato exigiría versiones publicadas y varias PR coordinadas. Para una persona, el monorepo con un solo commit atómico es más simple. Se reconsidera si hay equipos distintos por servicio.

## Consecuencias
- `build-logic`, `settings.gradle.kts`, el catálogo y el wrapper se crean en la fase 1 ([plan](../arquitectura/fase-1-plan.md)); hasta entonces los comandos no se pueden ejecutar.
- Un cambio en una librería reconstruye y prueba todos los servicios que la usan. La CI construye todo el monorepo en la fase 1; ejecutar solo lo afectado queda pendiente ([pendientes](../pending.md)).
- La CI usa `gradle/actions/setup-gradle`, que valida el wrapper y gestiona la caché.
- Un plugin nuevo se propone antes de añadirse.
