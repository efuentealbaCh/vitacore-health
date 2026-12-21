---
name: verify-vitacore-health
description: Verifica cambios en VitaCore (microservicios con un repositorio por servicio) con datos aislados, las comprobaciones del servicio o la librería afectados, los contratos y los flujos entre servicios relevantes.
---

# Verificar VitaCore

Úsala tras cambiar VitaCore o cuando pidan verificarlo. Lee [el mapa de cobertura](coverage.md), elige las rutas afectadas e informa qué se ejercitó y qué no.

> El código está en los repositorios hermanos `../vitacore-platform` y `../vitacore-<servicio>`; `docker-compose.yml` y `contracts/` aún no existen. Donde esta skill dice `:services:<servicio>:` o `:libs:<librería>:`, ejecuta la tarea dentro del repositorio correspondiente (para una librería, `./gradlew :<librería>:test` en la plataforma). Lo que falte, infórmalo como NO VERIFICADO; no lo crees para verificar.

## Identificar el objetivo
Desde la raíz, registra `pwd`, `git rev-parse HEAD` y `git status --short`, y las versiones de `java -version`, `./gradlew --version`, `docker version` y `docker compose version` según la ruta elegida. Identifica qué proyectos toca el cambio (`services/<servicio>`, `libs/<librería>`, `contracts/`, `infra/`). Un cambio en una librería afecta a todos los servicios que la usan ([librerías](../../../docs/arquitectura/servicios.md#librerías-compartidas-libs)). Las pruebas unitarias no usan servicios externos; las de integración (`*IT.java`) levantan PostgreSQL, Keycloak, Kafka y Schema Registry efímeros con Testcontainers, y el entorno completo se levanta con Docker Compose. Usa siempre datos ficticios, nunca datos reales de pacientes. Antes de ejecutar algo que escribe datos, confirma que el entorno (contenedores, puertos, volúmenes, topics, `.env` y revisión) pertenece a este checkout y está aislado de otras personas y de producción. Una URL que responde no lo demuestra. Si no puedes confirmarlo, deja esa ruta como NO VERIFICADO.

## Ejecutar comprobaciones
Ejecuta las comprobaciones más pequeñas que cubran el cambio:

| Cambio en | Comprobación mínima | Además, si toca persistencia, mensajería, seguridad, auditoría o FHIR |
| --- | --- | --- |
| Un servicio | `./gradlew :services:<servicio>:compileJava :services:<servicio>:test` | `./gradlew :services:<servicio>:check` |
| Una librería | `./gradlew :libs:<librería>:test` y el `test` de cada servicio que la usa | `./gradlew check` |
| `contracts/avro` o `libs/event-schemas` | `./gradlew :libs:event-schemas:check` (compatibilidad y lista blanca de campos) | `check` del productor y de los consumidores del evento |
| `contracts/openapi` o un controlador | `./gradlew :services:<servicio>:integrationTest --tests OpenApiContractIT` | `oasdiff breaking --fail-on ERR` contra la rama base, si está instalado |
| `contracts/asyncapi` | Validación con el CLI de AsyncAPI, si está instalado | — |
| `build-logic`, catálogo de versiones o varias áreas | `./gradlew compileJava test` | `./gradlew check` |

Para un cambio en autorización o en la ficha clínica, comprueba también el caso denegado (un usuario sin permiso no ve una ficha ajena), que el intento queda en el `audit_outbox` del servicio y llega a `audit`, y revisa que ningún log ni traza de la ejecución contenga datos de salud ni identificadores de pacientes.
Para un cambio en eventos, comprueba un duplicado (se procesa una vez) y, si el consumidor tiene efectos, un mensaje fuera de orden (no pisa un estado más nuevo).
Para un cambio en el entorno local o en un flujo entre servicios, levanta el entorno con un nombre de proyecto propio (`docker compose -p <nombre> up -d --wait`), comprueba que todos los servicios están *ready* (`docker compose -p <nombre> ps`), ejercita el flujo a través del gateway (`127.0.0.1:8080`) y cierra con `docker compose -p <nombre> down`. Usa `-v` solo con un proyecto que creaste tú; nunca borres volúmenes ajenos.

## Evidencia y limpieza
Guarda comandos, resultados, revisión y destino fuera del repositorio. Informa VERIFICADO, NO VERIFICADO o INCONCLUSO por cada ruta elegida. Cierra solo lo que arrancaste y conserva la evidencia.
