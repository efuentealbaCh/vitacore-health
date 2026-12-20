# ADR-0002: Gradle como herramienta de build

- Estado: Propuesto (pendiente de ✅arquitectura)
- Fecha: 2026-12-20 (reescrito; la versión del 2026-12-19 proponía Maven)
- Decisión del usuario: Gradle con Kotlin DSL, por ser lo más usado en banca y salud.

## Contexto
La idea del proyecto no fija herramienta de build. El harness y la CI necesitan comandos estables para compilar, probar por separado unitarias e integración (Testcontainers) y medir cobertura. Hoy es un único artefacto desplegable (monolito modular, [ADR-0008](0008-estrategia-de-modulos.md)).

## Decisión
Gradle con Kotlin DSL y Gradle Wrapper (`./gradlew`, versión y suma SHA-256 de la distribución fijadas en `gradle/wrapper/gradle-wrapper.properties`). Versión recomendada: Gradle 9.9.4, compatible con Spring Boot 4.2 (ver [ADR-0003](0003-spring-boot-4-2-y-versiones-de-plataforma.md)).

- Un solo proyecto Gradle (`settings.gradle.kts` + `build.gradle.kts`), sin multiproyecto: los límites entre módulos los hace cumplir Spring Modulith, no el build.
- Versiones en un catálogo `gradle/libs.versions.toml`; las librerías de Spring las gestiona el BOM de Spring Boot.
- Pruebas unitarias en `src/test/java` (`*Test.java`, tarea `test`, sin Docker).
- Pruebas de integración en un source set propio `src/integrationTest/java` (`*IT.java`), declarado con el plugin JVM Test Suite (`testing.suites.register<JvmTestSuite>("integrationTest")`). Usan Testcontainers con PostgreSQL y Keycloak reales; sin H2.
- `check` depende de `test`, `integrationTest`, verificación de formato y análisis estático, y de `jacocoTestCoverageVerification`, que combina los datos de ambas suites y falla bajo el 70 % de líneas en los paquetes de dominio y servicios.

Comandos acordados:

| Comando | Qué hace | Necesita Docker |
| --- | --- | --- |
| `./gradlew compileJava` | Compila el código principal | No |
| `./gradlew test` | Pruebas unitarias | No |
| `./gradlew integrationTest` | Pruebas de integración con Testcontainers | Sí |
| `./gradlew check` | Todo lo anterior, formato, análisis estático, verificación de módulos y cobertura JaCoCo ≥ 70 % en dominio y servicios | Sí |

## Alternativas consideradas
- Maven con wrapper: declarativo y predecible, con soporte directo de Surefire, Failsafe y JaCoCo. Se descarta por decisión del usuario; el costo es que el build es código y debe revisarse como tal.

## Consecuencias
- `build.gradle.kts`, `settings.gradle.kts`, el catálogo de versiones y el wrapper se crean en la fase 1 ([plan](../arquitectura/fase-1-plan.md)); hasta entonces los comandos no se pueden ejecutar.
- La lógica de build se mantiene declarativa: sin tareas a medida salvo el source set de integración y la verificación de cobertura. Un plugin nuevo se propone antes de añadirse.
- La CI usa `gradle/actions/setup-gradle`, que valida el wrapper y gestiona la caché.
