# ADR-0002: Gradle como build, con un repositorio por servicio

- Estado: Aceptado (aprobado por el usuario el 2026-12-21; el mismo día cambió de monorepo a repositorios separados)
- Fecha: 2026-12-20 (revisado el 2026-12-21)
- Decisión del usuario: Gradle con Kotlin DSL, por ser lo más usado en banca y salud; microservicios **sin monorepo**.

## Contexto
Hay cinco desplegables y varias librerías técnicas compartidas ([ADR-0009](0009-microservicios-y-fronteras.md)). Todos deben compilarse con la misma configuración (Java 21, formato, análisis estático, pruebas, cobertura y documentación) sin copiarla en cada proyecto, y cada servicio debe poder construirse, probarse, versionarse y desplegarse por separado.

## Decisión
Gradle 9.9.4 con Kotlin DSL y Gradle Wrapper, y **un repositorio git por servicio**:

| Repositorio | Contenido |
| --- | --- |
| `vitacore-health` | Documentación, Docker Compose e infraestructura |
| `vitacore-platform` | Convention plugins (`build-logic/`), BOM (`platform-bom`), las librerías técnicas y los esquemas Avro (`event-schemas/src/main/avro/`) |
| `vitacore-gateway`, `vitacore-identity`, `vitacore-scheduling`, `vitacore-clinicalrecord`, `vitacore-audit` | Un servicio cada uno, con sus contratos OpenAPI y AsyncAPI en `contracts/`. Los contratos FHIR agregados van en `vitacore-gateway` |

- `vitacore-platform` se publica con `./gradlew publishAll` como artefactos `cl.vitacore:*`. En desarrollo van al repositorio Maven local; el registro remoto (por ejemplo, GitHub Packages) se define al crear la CI.
- Convention plugins: `cl.vitacore.java-conventions` (Java 21, Spotless, Error Prone con NullAway, JaCoCo, suite `integrationTest` y Javadoc con *doclint*), `cl.vitacore.library-conventions`, `cl.vitacore.service-conventions` (Spring Boot, BOM y cobertura ≥ 70 % en `domain` y `application`) y `cl.vitacore.avro-conventions`.
- Las versiones las fija `platform-bom` (Spring Boot, Spring Cloud y librerías propias), no un catálogo por repositorio.
- Un servicio puede depender de librerías, nunca de otro servicio: el build rechaza cualquier otro artefacto `cl.vitacore`.
- Pruebas: unitarias en `src/test/java` sin Docker; integración en `src/integrationTest/java` con Testcontainers, sin H2 ni brokers en memoria.
- Repositorios de dependencias: Maven Central, el local solo para `cl.vitacore` y Confluent solo para `io.confluent`.

| Comando (dentro de cada repositorio) | Qué hace |
| --- | --- |
| `./gradlew check` | Formato, análisis estático, pruebas, arquitectura, Javadoc y cobertura |
| `./gradlew test` | Unitarias y reglas de ArchUnit |
| `./gradlew bootRun --args='--spring.profiles.active=local'` | Arranca un servicio |
| `./gradlew publishAll` | Solo en `vitacore-platform`: publica convenciones, BOM y librerías |

## Alternativas consideradas
- **Monorepo multiproyecto:** un cambio compartido sería un solo commit y no habría que publicar librerías. Descartado por decisión del usuario.
- **Maven:** descartado por decisión del usuario.

## Consecuencias
- Las librerías se publican con versión; un cambio compartido exige publicar y actualizar cada servicio que lo use, con varios PR.
- Cada repositorio necesita su CI y su configuración.
- Las rutas `services/<servicio>`, `libs/<librería>` y `contracts/avro` que aparecen en otros documentos corresponden a `vitacore-<servicio>`, `vitacore-platform/<librería>` y `vitacore-platform/event-schemas/src/main/avro`.
