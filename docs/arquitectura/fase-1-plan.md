# Fase 1 (Base distribuida): diseño y plan de tareas

> Estado: **aprobado** por el usuario el 2026-12-21 (arquitectura, alcance, estimación y recorte). Nada de esto está implementado. Servicios: [ADR-0009](../adr/0009-microservicios-y-fronteras.md). Versiones: [ADR-0003](../adr/0003-spring-boot-4-2-y-versiones-de-plataforma.md). Build: [ADR-0002](../adr/0002-gradle-como-herramienta-de-build.md).

## Objetivo y alcance

La [idea del proyecto](../vitacore-health.md) define la fase 1 como «repo, Docker Compose, CI, Keycloak, esquema de base de datos, esqueleto modular». Con microservicios, la base incluye además lo que todos los servicios necesitan antes de tener funciones de negocio: monorepo Gradle, gateway, Kafka con Schema Registry, outbox, proyección de acceso, auditoría fail-closed distribuida, seguridad, cifrado, contratos, trazas distribuidas y el arranque de FHIR.

**Objetivo:** una plataforma distribuida demostrable (**Hito A**) en la que `identity`, `audit` y el gateway funcionan de extremo a extremo, y `scheduling` y `clinicalrecord` existen como esqueletos que ya consumen la proyección de acceso.

**Criterio de terminado de la fase (Hito A):**
1. `docker compose up -d --wait` levanta `gateway`, `identity`, `scheduling`, `clinicalrecord`, `audit`, PostgreSQL, Keycloak, Kafka y Schema Registry (y, con el perfil `observability`, el colector, Tempo, Prometheus y Grafana), y todos quedan *ready*.
2. `./gradlew check` está en verde en la CI, junto con los trabajos de contratos (OpenAPI sin cambios incompatibles, AsyncAPI válido, compatibilidad de Avro) y `compose-smoke`.
3. A través del gateway, un administrador ficticio otorga un rol adicional: el evento llega a las proyecciones de `scheduling`, `clinicalrecord` y `audit`; el `AccessAudited` se ingiere en `audit`, y un auditor lo ve en `GET /api/v1/audit-events`.
4. Autootorgarse un rol responde 422 y queda auditado como `DENY`. Si la escritura en `audit_outbox` falla, la operación responde 503 `AUDIT_UNAVAILABLE` y no cambia nada.
5. Con Kafka detenido, otorgar un rol sigue funcionando; al volver Kafka, el evento de auditoría se ingiere y el punto de control del día queda `MATCHED`. Si la proyección de acceso de un servicio pasa 60 s sin latido, ese servicio deniega los permisos de personal con `DENY_AUTHZ_STALE`, auditado.
6. Una traza gateway → `identity` → Kafka → `audit` se ve en Tempo, sin ids de pacientes ni de actores en sus atributos.
7. `GET /fhir/r5/metadata` a través del gateway devuelve una `CapabilityStatement` R5 válida.
8. La prueba canario no encuentra RUN, nombres ni UUID de pacientes o actores ficticios en logs ni en trazas, ni RUN o nombres en los topics.
9. Swagger UI muestra las API de todos los servicios en `local` y responde 404 con el perfil `prod`.

**Fuera de la fase 1:** CRUD de pacientes y profesionales, disponibilidad y reservas, topics de directorio, pacientes y horas (fase 2); ficha clínica, saga atención → hora, relación tratante, recursos FHIR clínicos y acceso de emergencia (fase 3); recordatorios, despliegue de staging y demo (fase 4). Las tablas de dominio de `scheduling` y `clinicalrecord` se crean en sus fases; su DDL ya está validado como ejemplo en el [modelo de datos](modelo-datos.md).

## Supuestos

- [Supuesto: una persona, unas 3 horas al día, 5 días por semana (15 h semanales).]
- [Supuesto: los agentes escriben el código; la **jornada** de esta estimación son 3 horas de la persona dando instrucciones, revisando, verificando y corrigiendo. Los agentes en paralelo reducen esperas, pero no el tiempo de revisión, que es el cuello de botella.]
- [Supuesto: el equipo de desarrollo tiene Docker con al menos 8 GB de RAM asignados.]
- [Supuesto: la fase 1 no despliega en ningún entorno remoto; solo local y CI.]

## Estructura de los repositorios

Un repositorio por servicio ([ADR-0002](../adr/0002-gradle-como-herramienta-de-build.md)), como carpetas hermanas:

```text
vitacore-health/          # docs/, infra/, docker-compose.yml, .env.example
vitacore-platform/        # build-logic/, platform-bom/, platform-*/, event-schemas/
vitacore-gateway/         # src/, contracts/fhir/
vitacore-identity/        # src/, contracts/ (OpenAPI y AsyncAPI), db/migration
vitacore-scheduling/  vitacore-clinicalrecord/  vitacore-audit/   # misma forma
```

Donde este plan dice `services/<servicio>`, `libs/<librería>` o `contracts/avro`, lee `vitacore-<servicio>`, `vitacore-platform/<librería>` y `vitacore-platform/event-schemas/src/main/avro`. Los comandos `./gradlew :services:<servicio>:...` se ejecutan sin ese prefijo dentro del repositorio del servicio. La CI (F1-09) es una por repositorio.

## Estructura de paquetes

Cada servicio usa el paquete raíz `cl.vitacore.<servicio>` (`group = "cl.vitacore"`) con `domain`, `application`, `web`, `fhir`, `messaging`, `persistence` y `config`. El árbol y su contenido están en el [catálogo de servicios](servicios.md#estructura-interna-de-un-servicio); las reglas de ArchUnit, en [ADR-0009](../adr/0009-microservicios-y-fronteras.md). Las librerías usan `cl.vitacore.platform.<librería>` y `cl.vitacore.events` (clases generadas desde Avro). Cada paquete tiene `package-info.java` con Javadoc y `@NullMarked` ([documentación de código](documentacion-codigo.md)).

## Build (Gradle)

- Convention plugins de `build-logic` ([ADR-0002](../adr/0002-gradle-como-herramienta-de-build.md)): Java 21, Spotless, Error Prone con NullAway, JaCoCo, suite `integrationTest`, Javadoc con *doclint* como error, generación desde Avro y, en los servicios, el plugin `org.springframework.boot` 4.2.1 con los BOM de Spring Boot y de Spring Cloud 2026.0.1, y el SBOM CycloneDX por servicio. Las versiones de los plugins que no son de Spring se fijan al crear el build; no las verifiqué en este diseño.
- `-Werror` en la compilación principal, salvo las advertencias que se acuerden.
- `jacocoTestCoverageVerification` por servicio combina `test.exec` e `integrationTest.exec` sobre `domain` y `application`, con un mínimo de 0,70 de líneas.
- Las librerías no aplican el plugin de Spring Boot ni generan `bootJar`.

## Keycloak (realm `vitacore`)

| Elemento | Diseño |
| --- | --- |
| Versión | `quay.io/keycloak/keycloak:26.8.4-2` en todos los entornos |
| Base de datos | Propia (`keycloak`), separada de las de los servicios. En local está en el mismo servidor PostgreSQL |
| Inicio de sesión | Por correo electrónico. Sin autorregistro. Verificación de correo. Protección contra fuerza bruta. Política de contraseñas: largo mínimo de 12, sin repetir las últimas 5, distinta del usuario |
| Realm roles | `patient`, `physician`, `administrative` y `administrator` (solo el perfil base). Rol `staff` (marca de personal, usada en la condición de MFA): es **hijo** de los tres perfiles de personal, es decir, `physician`, `administrative` y `administrator` son compuestos que lo incluyen. No es compuesto de ellos (así ningún médico tendría `staff` y quien lo recibiera obtendría los tres perfiles); no se asigna directamente |
| Grupos | `/patients`, `/staff/physicians`, `/staff/administrative` y `/staff/administrators`, cada uno con su realm role, para administrar más fácil |
| Clientes | `vitacore-api`: solo audiencia, sin flujos (la validan el gateway y todos los servicios). `vitacore-web`: público, Authorization Code + PKCE S256 obligatorio, redirect URIs exactas, sin implicit ni direct grants. Las pruebas no usan un cliente propio ni direct grants: obtienen los tokens con `vitacore-web` (PKCE y TOTP para el personal) mediante `platform-test`. `vitacore-provisioner`: en la fase 1 está deshabilitado, sin secreto ni cuenta de servicio; en la fase 2 lo usa `identity` con `client-jwt` y permisos finos ([realm](../../infra/keycloak/README.md#aprovisionador-vitacore-provisioner)). Clientes por servicio para *client credentials*: no hay en la fase 1 ([ADR-0013](../adr/0013-gateway-y-seguridad-entre-servicios.md)) |
| Client scopes | `vitacore-audience` (mapper de audiencia `vitacore-api`), `fhirUser` (atributo `fhir_user` → claim `fhirUser`), scopes SMART v2 como opcionales ([FHIR](fhir.md#smart-on-fhir-y-scopes)) y `acr` |
| Claims que usan los servicios | `sub`, `iss`, `aud`, `exp`, `azp`, `scope`, `realm_access.roles`, `acr` y `fhirUser`. Ningún servicio lee nombres ni correo del token |
| MFA | Flujo de navegador propio: usuario y contraseña, y luego un subflujo condicional (*Condition - User Role* `staff` **o** *Condition - Level of Authentication* = 2) que pide OTP o WebAuthn. Mapeo ACR→LoA: `1` = contraseña, `2` = MFA. Acción requerida *Configure OTP* para el personal en su primer ingreso. Para pacientes, MFA opcional |
| Tokens | Access token de 5 min. Sesión inactiva: 30 min. Sesión máxima: 10 h para el personal. Rotación de refresh token (*Revoke Refresh Token*, reutilización 0) |
| Eventos | Eventos de inicio de sesión y de administración activados, sin la representación de los objetos (que contiene datos personales). Retención: pendiente con `legal` |
| Emisor en local | `KC_HOSTNAME=http://localhost:8180`, para que el `iss` sea el mismo dentro y fuera de Docker. Los contenedores validan ese `iss` y descargan las JWKS por la red interna (`http://keycloak:8080/realms/vitacore/protocol/openid-connect/certs`) |
| Usuarios ficticios | Con `id` fijo en el JSON del realm (así el `sub` es predecible). Las semillas locales de `identity.user_account` usan esos mismos UUID |
| Primer administrador en producción | Procedimiento operativo aprobado por dos personas, nunca una semilla |

## Gateway

- `services/gateway` con `spring-cloud-starter-gateway-server-webmvc` (Spring Cloud 2026.0.1, Gateway 5.1.1) y `spring-boot-starter-oauth2-resource-server` ([ADR-0013](../adr/0013-gateway-y-seguridad-entre-servicios.md)).
- Rutas declaradas en `application.yml`, en el orden de la [tabla de rutas](servicios.md#rutas-del-gateway). La URI de cada servicio se lee del entorno (`VITACORE_ROUTES_<SERVICIO>_URI`, por defecto `http://<servicio>:8080`), para poder apuntar a un servicio que corre fuera de Docker.
- En la fase 1 tienen destino real: `/api/v1/me`, `/api/v1/users/**` y `/api/v1/role-grants/**` (`identity`), `/api/v1/audit-events/**` (`audit`), `/fhir/r5/metadata` y `/fhir/r5/.well-known/smart-configuration` (estáticos), y en `local`, `/swagger-ui/**` y `/api-docs/<servicio>`.
- Filtros: validación del JWT (401 sin llegar al servicio), eliminación de `X-Request-Id`, `X-Forwarded-*` y `X-Vitacore-*` del cliente, generación de `X-Request-Id` (UUIDv7), límites de tamaño (cuerpo de 1 MB, cabeceras de 16 KB), tiempo de espera de 10 s por ruta sin reintentos, CORS para el origen de la demo y cabeceras de seguridad (`Strict-Transport-Security` en `prod`, `X-Content-Type-Options`, `Cache-Control: no-store` en `/api` y `/fhir`).
- Métricas: peticiones por ruta, estado y servicio de destino; rechazos 401 por motivo (sin el token).

## Kafka y Schema Registry (local)

- Un nodo KRaft `apache/kafka:4.4.0` (rol combinado de *broker* y *controller*), `auto.create.topics.enable=false`. Escucha en `kafka:9092` para los contenedores y en `127.0.0.1:9094` para un servicio que corre con `bootRun`.
- `kafka-init` (contenedor de una sola ejecución con la misma imagen) crea los topics de la fase 1 con `infra/kafka/create-topics.sh`: `vitacore.identity.access.v1`, `vitacore.audit.access-event.v1` y `vitacore.audit.source-checkpoint.v1`, más sus `.dlt`, con las particiones y retenciones del [catálogo de eventos](eventos.md#topics). Los demás topics se añaden en las fases que los usan.
- `confluentinc/cp-schema-registry:8.4.1` en `schema-registry:8081` (en el equipo, `127.0.0.1:8085`), con su topic interno `_schemas`. En local y en las pruebas los servicios registran sus esquemas al arrancar (`auto.register.schemas=true`); en la CI y en producción los registra un paso del *pipeline* y los servicios solo los leen ([ADR-0010](../adr/0010-mensajeria-con-kafka-y-eventos.md)).
- Sin TLS, SASL ni ACL en local (diferencia documentada en [ADR-0013](../adr/0013-gateway-y-seguridad-entre-servicios.md)).

## Docker Compose (local)

| Servicio | Imagen | Puertos (solo `127.0.0.1`) | Notas |
| --- | --- | --- | --- |
| `postgres` | `postgres:18` | 5432 | Script de inicio que crea las bases `identity`, `scheduling`, `clinicalrecord`, `audit` y `keycloak`, y sus roles, con contraseñas del `.env`. Volumen `pgdata`. Healthcheck `pg_isready` |
| `keycloak` | `quay.io/keycloak/keycloak:26.8.4-2` | 8180 → 8080 | `start-dev --import-realm` con `infra/keycloak` en solo lectura. `KC_HEALTH_ENABLED` y `KC_METRICS_ENABLED`. Healthcheck en el puerto de gestión 9000 |
| `kafka` | `apache/kafka:4.4.0` | 9094 | KRaft, un nodo. Volumen `kafkadata`. Healthcheck con `kafka-broker-api-versions.sh` |
| `kafka-init` | `apache/kafka:4.4.0` | — | Crea los topics y termina. Los servicios esperan a que termine bien (`service_completed_successfully`) |
| `schema-registry` | `confluentinc/cp-schema-registry:8.4.1` | 8085 → 8081 | Depende de `kafka`. Healthcheck `GET /subjects` |
| `gateway` | Construida con `infra/docker/service.Dockerfile` | 8080 | Único servicio de VitaCore publicado hacia el equipo |
| `identity`, `scheduling`, `clinicalrecord`, `audit` | Construidas con `infra/docker/service.Dockerfile` | Ninguno | Perfil `local`. API en 8080 y gestión en 8081, solo en la red interna. Esperan a `postgres`, `keycloak`, `kafka-init` y `schema-registry`. Healthcheck de *readiness* |
| `otel-collector`, `tempo` | Tags fijos al implementar | 4318 (OTLP HTTP, para `bootRun`) | Perfil `observability` |
| `prometheus` | `prom/prometheus` (tag fijo al implementar) | 9090 | Perfil `observability`. Lee `/actuator/prometheus` de los cinco servicios en 8081 |
| `grafana` | `grafana/grafana` (tag fijo al implementar) | 3000 | Perfil `observability`. Fuentes Prometheus y Tempo; tableros de servicios, Kafka, outbox, proyecciones y auditoría |

- `infra/docker/service.Dockerfile` en varias etapas: compila con `./gradlew :services:${SERVICE}:bootJar` sobre un JDK 21 y ejecuta sobre un JRE 21 con un usuario sin privilegios y el jar por capas. Una imagen por servicio (`vitacore/<servicio>`).
- **Depurar un servicio fuera de Docker:** se detiene su contenedor (`docker compose stop identity`), se ejecuta `./gradlew :services:identity:bootRun` (perfil `local`, puerto 8091; `scheduling` 8092, `clinicalrecord` 8093, `audit` 8094) y se reinicia el gateway con `VITACORE_ROUTES_IDENTITY_URI=http://host.docker.internal:8091`. El servicio en el equipo usa `localhost` para PostgreSQL, Kafka (9094), Schema Registry (8085) y Keycloak (8180).
- `.env.example` solo trae valores de ejemplo, marcados como no aptos para producción, incluidos los juegos de claves de prueba de cada servicio. `.env` está en `.gitignore`.
- `docker compose down` no borra volúmenes; para borrarlos hay que pedirlo explícitamente (`-v`).

## Integración continua (GitHub Actions)

| Trabajo | Cuándo | Qué hace |
| --- | --- | --- |
| `build` | PR y push a `main` | Temurin 21 y `gradle/actions/setup-gradle` (valida el wrapper y gestiona la caché). `./gradlew check`: formato, Error Prone y NullAway, Javadoc, unitarias, ArchUnit, compatibilidad de Avro, integración con Testcontainers (PostgreSQL, Keycloak, Kafka y Schema Registry), `OpenApiContractIT` y umbral de JaCoCo por servicio. Sube los informes (datos ficticios) |
| `contracts` | PR | `oasdiff breaking --fail-on ERR` de cada `contracts/openapi/<servicio>.yaml` contra la rama base; validación de `contracts/asyncapi/*.yaml` con el CLI de AsyncAPI ([ADR-0014](../adr/0014-documentacion-de-api-y-codigo.md)). Versiones de las herramientas fijadas al implementar |
| `codeql` | PR, `main` y semanal | CodeQL `java-kotlin` con `security-extended` |
| `dependency-review` | PR | `actions/dependency-review-action`; falla con vulnerabilidades altas |
| `secrets` | PR y `main` | gitleaks sobre el diff |
| `image` | PR y `main` | Matriz por servicio: construye la imagen, la escanea con Trivy (falla con HIGH o CRITICAL que tengan corrección) y genera el SBOM CycloneDX |
| `compose-smoke` | PR y `main` | `docker compose up -d --wait` con un proyecto propio, comprueba la salud de los cinco servicios, `GET /fhir/r5/metadata` a través del gateway y un otorgamiento de rol de extremo a extremo; termina con `docker compose down -v` (solo los volúmenes de ese proyecto) |

- Permisos mínimos (`permissions: contents: read`, más lo que pida CodeQL). Acciones fijadas por SHA. Sin secretos en la CI de la fase 1: todo usa valores ficticios.
- Dependabot para `gradle`, `github-actions` y `docker`, con agrupación semanal.
- **Como quedó con un repositorio por servicio (2026-12-22, F1-09):** la CI común es el workflow reutilizable `service-ci.yml` de `vitacore-health`, y `compose-smoke` corre en `vitacore-gateway` (privado) para no construir código privado en logs públicos. Los servicios necesitan el secreto `VITACORE_READ_TOKEN` (solo lectura) para descargar `vitacore-platform`, así que sí hay un secreto en la CI. `codeql` y `dependency-review` no están: en repositorios privados exigen GitHub Advanced Security. `contracts` se añade cuando existan contratos, y el humo aún no prueba `/fhir/r5/metadata` ni un otorgamiento de rol.
- Pendiente: construir y probar solo los servicios afectados por un cambio ([pendientes](../pending.md)); en la fase 1 se construye todo. También la verificación de dependencias de Gradle (`verification-metadata.xml`).

## Observabilidad

Decisión: [ADR-0015](../adr/0015-observabilidad-distribuida.md).

- **Actuator** de cada servicio en el puerto de gestión 8081, que no se publica hacia afuera. Solo se exponen `health` (grupos `liveness` y `readiness`; *readiness* incluye su base, Kafka y Schema Registry), `info` y `prometheus`. `heapdump`, `threaddump`, `env`, `configprops` y `loggers` están deshabilitados en `prod`.
- **Métricas** (Micrometer + Prometheus), siempre con etiquetas de baja cardinalidad (`service`, ruta como plantilla, resultado, código de motivo, topic):
  - `vitacore.audit.write.failures` (alerta si es mayor que 0) y `vitacore.audit.outbox.oldest.age` (alerta a los 5 min);
  - `vitacore.outbox.pending` y `vitacore.outbox.publish.failures` por topic;
  - `vitacore.projection.staleness` por proyección (alerta a los 15 s en la de acceso);
  - `vitacore.messaging.dlt.records` (alerta si es mayor que 0) y el retraso de los consumidores;
  - `vitacore.audit.reconciliation.mismatches` y filas en la partición por defecto de `audit_event`;
  - `vitacore.access.decisions{outcome, reason, resource_type}` y `vitacore.crypto.operations{purpose, operation}`;
  - estado de los *circuit breakers* y métricas HTTP estándar.
- **Logs** estructurados en JSON (formato ECS de Spring Boot) a la salida estándar, con `service`, `request_id`, `trace_id` y `span_id`; sin el actor ni el paciente. Las reglas de exclusión están en [datos sensibles](datos-sensibles.md#qué-nunca-va-a-logs-métricas-trazas-ni-mensajes-de-error).
- **Trazas:** `spring-boot-starter-opentelemetry` en cada servicio, propagación W3C por HTTP y por cabeceras de Kafka, exportación OTLP al colector, que aplica la lista blanca de atributos y envía a Tempo. Muestreo del 100 % en local y en la CI.
- **Alertas** (Grafana): las de las métricas anteriores, más tasa de 5xx, picos de `DENY`, Keycloak o JWKS no disponibles, broker o registro no disponibles, *circuit breaker* abierto, saturación del pool de conexiones y vencimiento de certificados.

## Entornos y secretos

| Entorno | Datos | Claves de cifrado | Keycloak | Bases de datos y Kafka | Quién despliega |
| --- | --- | --- | --- | --- | --- |
| Local | Ficticios | Juegos de claves de prueba de cada servicio en el `.env` | Contenedor `start-dev` | Contenedores (un PostgreSQL con cinco bases, un nodo de Kafka) | La persona que desarrolla |
| CI | Ficticios | Juegos de claves de prueba en los recursos de prueba | Testcontainers con `realm-test.json` | Testcontainers | GitHub Actions |
| Staging o demo | **Solo ficticios** | KMS, KEK de staging por servicio | Instancia propia con modo `start` y TLS | Servicios gestionados propios; Kafka con TLS y ACL | `devops` con aprobación |
| Producción | Reales | KMS, KEK de producción por servicio | Clúster propio con su base | PostgreSQL gestionado con alta disponibilidad, PITR y respaldos en una segunda ubicación (`clinicalrecord` y `audit` en instancias propias); Kafka gestionado o propio con 3 brokers | `devops`, solo con ✅producción |

- Nunca se copian datos de producción a otro entorno, ni siquiera seudonimizados, sin aprobación y sin evaluación legal.
- **Secretos en producción**: un gestor de secretos del proveedor (o Vault) los inyecta como variables de entorno o archivos montados al arrancar. Nunca van en imágenes, en el Compose ni en el repositorio. Son, por servicio: credenciales de su base (`<servicio>_app` y, por separado, `<servicio>_migrator`, que solo usa el trabajo de migración), credenciales de Kafka y del Schema Registry, y sus juegos de claves envueltos. Además, las credenciales del cliente aprovisionador de Keycloak (fase 2, solo `identity`) y la clave del almacenamiento WORM (`audit`).
- Rotación: credenciales de base con dos usuarios alternados; juegos de claves según [datos sensibles](datos-sensibles.md#gestión-de-claves).
- Las migraciones de producción corren como un trabajo aparte por servicio antes de su despliegue, con `<servicio>_migrator`. Cada servicio arranca con `<servicio>_app` y `spring.flyway.enabled=false` en `prod`.
- RPO y RTO de producción, proveedor, región, orquestador y prueba de restauración: pendientes ([pendientes](../pending.md)).

## Contratos de API de la fase 1

Convenciones para todas las fases:
- REST bajo `/api/v1`, a través del gateway. JSON y fechas ISO-8601 en UTC (`Instant`). La zona de la sede viaja aparte.
- Los errores son `application/problem+json` (RFC 9457) con `code` estable y `requestId`. Nunca repiten los valores enviados. Los errores de validación indican la ruta del campo, no su valor.
- Concurrencia optimista: `ETag` e `If-Match` con la `version` del agregado (412 `PRECONDITION_FAILED` si no coincide).
- Errores comunes a todas las rutas autenticadas: 401 `AUTH_REQUIRED` o `AUTH_INVALID_TOKEN` (en el gateway o en el servicio), 401 `AUTH_STEP_UP_REQUIRED`, 403 `ACCESS_DENIED`, 503 `AUDIT_UNAVAILABLE` y, en los servicios que usan la proyección de acceso, 503 `AUTHZ_DATA_STALE` con `Retry-After`.
- El `status` del cuerpo del error es siempre el HTTP real. Códigos genéricos de la plataforma: `VALIDATION_FAILED` (400), `NOT_FOUND`, `METHOD_NOT_ALLOWED`, `NOT_ACCEPTABLE`, `CONFLICT`, `PRECONDITION_FAILED`, `PAYLOAD_TOO_LARGE`, `UNSUPPORTED_MEDIA_TYPE`, `TOO_MANY_REQUESTS`, `REQUEST_REJECTED` (resto de 4xx), `INTERNAL_ERROR` y `DEPENDENCY_UNAVAILABLE` (503). Cada servicio añade los suyos implementando `ApiErrorCode`.
- Además de firma, `iss`, `aud` y `exp`, se exige `typ` `Bearer` y un `azp` incluido en `vitacore.security.allowed-clients` (por defecto `vitacore-web`).
- OpenAPI con springdoc en `/v3/api-docs` de cada servicio, solo en `local` y `test`; el gateway lo agrega en `local` ([documentación de código](documentacion-codigo.md)).

| Método y ruta | Servicio | Quién | Respuesta correcta | Errores propios |
| --- | --- | --- | --- | --- |
| `GET /actuator/health/{liveness,readiness}` (puerto 8081) | Todos | Red interna | 200 `{"status":"UP"}` | 503 |
| `GET /fhir/r5/metadata` | `gateway` | Público | 200 `CapabilityStatement` R5 | — |
| `GET /fhir/r5/.well-known/smart-configuration` | `gateway` | Público | 200 JSON de descubrimiento SMART | — |
| `GET /api/v1/me` | `identity` | Autenticado | 200 `{"userId","baseProfile","activeRoles":[{"grantId","role","scopeType","siteId","validUntil"}],"mfa":true}`, sin nombres ni datos de contacto | 403 `DENY_ACCOUNT_DISABLED` como `ACCESS_DENIED` |
| `GET /api/v1/users/{userId}/role-grants?status=active\|all` | `identity` | Según la [matriz](permisos.md) | 200 lista de otorgamientos, sin el motivo | 404 `USER_NOT_FOUND` |
| `POST /api/v1/users/{userId}/role-grants` | `identity` | `ADMINISTRATOR` | 201 `{"id","userId","role","scopeType","siteId","validFrom","validUntil","grantedBy","grantedAt","status":"ACTIVE"}` | 400 `VALIDATION_FAILED`, 404 `USER_NOT_FOUND` o `SITE_NOT_FOUND`, 409 `ROLE_GRANT_OVERLAP`, 422 `ROLE_GRANT_NOT_ALLOWED` (incompatible, a sí mismo o vigencia mayor de 12 meses) |
| `POST /api/v1/role-grants/{grantId}/revoke` | `identity` | `ADMINISTRATOR` | 200 otorgamiento con `status: "REVOKED"` | 400, 404 `ROLE_GRANT_NOT_FOUND`, 409 `ROLE_GRANT_ALREADY_REVOKED` |
| `GET /api/v1/audit-events` | `audit` | `AUDITOR` | 200 (ver abajo) | 400 `VALIDATION_FAILED` (rango de más de 31 días o sin `from` y `to`) |

Cuerpo de `POST /api/v1/users/{userId}/role-grants` (datos ficticios):

```json
{
  "role": "SITE_MANAGER",
  "siteId": "6f1c2a8e-0000-4000-8000-000000000001",
  "validFrom": "2027-01-01T03:00:00Z",
  "validUntil": "2027-12-31T03:00:00Z",
  "reason": "Jefatura de la sede Centro, resolución interna 12/2026"
}
```

`GET /api/v1/audit-events?from=…&to=…[&patientId][&actorUserId][&outcome][&sourceService][&cursor][&limit≤100]` responde:

```json
{
  "items": [{
    "eventId": "0190a5b2-7c1e-7000-8000-0000000000e1",
    "sourceService": "identity",
    "occurredAt": "2027-01-20T10:00:00Z",
    "recordedAt": "2027-01-20T10:00:01Z",
    "action": "EXECUTE",
    "outcome": "DENY",
    "reasonCode": "DENY_SELF_GRANT",
    "purposeOfUse": "HSYSADMIN",
    "actorUserId": "0190a5b2-7c1e-7000-8000-000000000101",
    "actorRoles": ["ADMINISTRATOR"],
    "resourceType": "RoleGrant",
    "resourceId": null,
    "patientId": null,
    "siteId": null,
    "queryParamNames": [],
    "requestId": "0190a5b2-7c1e-7000-8000-0000000000aa"
  }],
  "nextCursor": null,
  "completeness": [
    { "sourceService": "identity", "completeUntil": "2027-01-20T10:00:05Z" },
    { "sourceService": "scheduling", "completeUntil": "2027-01-20T10:00:04Z" },
    { "sourceService": "clinicalrecord", "completeUntil": "2027-01-20T10:00:04Z" }
  ]
}
```

`completeness` indica, por servicio de origen, hasta qué instante la auditoría consolidada está completa ([ADR-0012](../adr/0012-auditoria-fail-closed-distribuida.md)). La consulta también se audita, en la propia base de `audit`.

Si falta MFA, la respuesta es `401` con `WWW-Authenticate: Bearer error="insufficient_user_authentication", acr_values="2"` (RFC 9470) y el cuerpo `{"code":"AUTH_STEP_UP_REQUIRED"}`.

Rutas previstas en las fases siguientes. Son solo orientativas; su contrato se fija con sus requisitos:

| Fase | Rutas |
| --- | --- |
| 2 | `identity`: `POST /api/v1/patients`, `POST /api/v1/patients/search` (RUN en el cuerpo), `GET /api/v1/patients/{patientId}`, profesionales, sedes y especialidades. `scheduling`: `GET /api/v1/availability/slots`, `POST /api/v1/appointments`, `POST /api/v1/appointments/{id}/reschedule`, `POST /api/v1/appointments/{id}/cancel`, `POST /api/v1/appointments/{id}/arrival`. FHIR `Patient`, `Practitioner`, `PractitionerRole`, `Location`, `Schedule`, `Slot` y `Appointment` |
| 3 | `clinicalrecord`: `POST /api/v1/patients/{patientId}/encounters`, `GET /api/v1/patients/{patientId}/clinical-record`, entradas y enmiendas. FHIR clínico, `Provenance` y `AuditEvent` (`audit`) |

## Desglose de tareas

El orden es obligatorio donde se indica una dependencia. «∥» indica que las tareas pueden ir en paralelo, en worktrees separados (`.worktrees/<agente>-<tarea>`), porque escriben en zonas disjuntas. Las jornadas son de 3 horas de la persona (ver [supuestos](#supuestos)).

| Id | Tarea | Agente | Depende de | Paralelo con | Terminado cuando | Verificación | Jornadas |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F1-00 | Aprobar el diseño, el alcance, la estimación y el recorte del MVP; resolver las preguntas bloqueantes de [pendientes](../pending.md) (paquete raíz, regla de revocación, licencia del Schema Registry) | Usuario y sesión principal | — | — | ✅arquitectura y ✅requisitos de la fase 1 dados en el prompt | — | 0,5–1 |
| F1-01b | **Spike de mensajería** (proyecto descartable): Kafka 4.4.0 y Schema Registry 8.4.1 en Testcontainers; clases generadas con `avro-compiler`; serializador de Confluent 8.4.1 (Jackson 2) junto a Jackson 3; outbox → relay con *advisory lock* → consumidor idempotente; `traceparent` en cabeceras; lista de atributos que añade la observación de Spring Kafka | `backend` | F1-00 | F1-04 | Un evento escrito en el outbox llega una sola vez al consumidor aunque el relay se reinicie a mitad; la traza enlaza productor y consumidor; informe. **Si falla, se para y vuelve a `arquitecto`** | `./gradlew integrationTest` del spike | 2–4 |
| F1-02 | Repositorios: `vitacore-platform` (cuatro convention plugins, BOM, ocho librerías, reglas ArchUnit) y un repositorio por cada uno de los cinco servicios vacíos con *health* y `@NullMarked` | `backend` | F1-01b | F1-04 | `./gradlew check` en verde en los seis; un import prohibido, una clase pública sin Javadoc o una dependencia entre servicios hacen fallar el build | `./gradlew publishAll` y `./gradlew check` | 1,5–3 |
| F1-03 | `platform-test`: contenedores únicos por JVM (PostgreSQL 18, Keycloak 26.8.4, Kafka 4.4.0 y Schema Registry 8.4.1), `realm-test.json`, ayuda para obtener tokens y configuración de JaCoCo | `qa` | F1-02 | F1-04, F1-05, F1-07 | Un `SmokeIT` por servicio obtiene un token y llega al servicio; cada contenedor se inicia una sola vez por JVM | `./gradlew integrationTest` | 1,5–3 |
| F1-04 | Realm de Keycloak como código: roles, grupos, clientes, scopes, mappers, flujo con MFA y usuarios ficticios | `devops` (revisión de `seguridad`) | F1-00 | F1-01b, F1-02, F1-03 | La importación no da errores; el personal ficticio debe configurar OTP; el token trae `aud`, `acr` y `fhirUser` | Importación en el contenedor y token decodificado en local (sin registrarlo) | 1–2 |
| F1-05 | Migraciones Flyway por servicio según el [modelo de datos](modelo-datos.md): script de bases y roles; `identity` completa; mensajería en `identity`, `scheduling` y `clinicalrecord`; proyección de acceso en `scheduling`, `clinicalrecord` y `audit`; `audit` completa con 24 particiones; semillas solo para local y test. **Punto de control: cambio de esquema** | `dba` | F1-02 | F1-03, F1-04, F1-07 | Pruebas de restricciones: superposición de roles, autootorgamiento, inmutabilidad de `audit_event` y `audit_outbox`, deduplicación por `event_id`, roles `_app` sin `DELETE`, ningún rol se conecta a otra base | `./gradlew integrationTest --tests '*Migration*IT'` | 2–3 |
| F1-06 | Compose y `service.Dockerfile`: todos los contenedores de la [tabla](#docker-compose-local), `kafka-init`, `.env.example`, script de PostgreSQL y perfil `observability` (sin tableros) | `devops` | F1-02, F1-04 | F1-07, F1-08, F1-10 | `docker compose up -d --wait` deja todo sano; inicio de sesión con un usuario ficticio; los topics de la fase 1 existen con sus particiones | `docker compose -p vc-f1 up -d --wait` y `docker compose -p vc-f1 ps` | 2–3 |
| F1-07 | `platform-crypto`: Tink, AAD, carga de juegos de claves por servicio, guarda de `prod` e índice ciego | `backend` | F1-02 | F1-03, F1-05, F1-06 | Pruebas: AAD de otra fila falla, una clave rotada sigue descifrando, `prod` con clave de prueba no arranca, RUN normalizado | `./gradlew :libs:platform-crypto:test` | 1–2 |
| F1-08 | `platform-core` y `platform-security`: *resource server* (audiencia e `iss`), exigencia de `acr` (RFC 9470), `problem+json` con códigos, `X-Request-Id`, `ActorContext`, interfaz `AccessPolicy` y tabla de la matriz, configuración de OpenTelemetry y logs; `GET /api/v1/me` en `identity` | `backend` | F1-03, F1-05, F1-07 | F1-06, F1-09, F1-10 | IT: sin token 401, audiencia incorrecta 401, personal sin `acr` 2 → 401 `AUTH_STEP_UP_REQUIRED`, token válido 200 | `./gradlew :services:identity:integrationTest --tests '*Security*IT'` | 2–3 |
| F1-09 | CI: los workflows de la [tabla](#integración-continua-github-actions) y Dependabot | `devops` | F1-02, F1-06 | F1-08, F1-10 | Una PR de prueba corre todos los trabajos en verde; bajar la cobertura bajo el 70 % hace fallar `build`; un cambio incompatible en un contrato OpenAPI hace fallar `contracts` | Ejecución de la PR en GitHub Actions | 2–3 |
| F1-10 | `platform-messaging`: outbox, relay con *advisory lock*, serialización al escribir con ids de esquema en caché, inbox, aplicación de proyecciones por versión, `.dlt` y métricas | `backend` | F1-01b, F1-03, F1-05 | F1-06, F1-08, F1-09 | IT: un fallo entre el *commit* y la publicación no pierde el evento; un duplicado se procesa una vez; un mensaje venenoso va al `.dlt`; con dos instancias publica solo una | `./gradlew :libs:platform-messaging:integrationTest` | 3–4 |
| F1-11 | Contratos de eventos de la fase 1: `.avsc` de `EventMetadata`, eventos de `vitacore.identity.access.v1`, `AccessAudited` y `AuditSourceCheckpoint`; AsyncAPI de los cuatro servicios; pruebas de compatibilidad y de lista blanca | `backend` | F1-01b, F1-02 | F1-07, F1-08 | Las pruebas fallan con un cambio incompatible o con un `string` fuera de la lista permitida; el CLI de AsyncAPI valida los documentos | `./gradlew :event-schemas:check` | 1–2 |
| F1-12 | Auditoría distribuida: `platform-audit` (`AuditRecorder` en la misma transacción y en una propia, relay del `audit_outbox`, punto de control de la fuente) y servicio `audit` (ingesta idempotente, HMAC por fila, punto de control diario, conciliación, `GET /api/v1/audit-events` y métricas) | `backend` | F1-08, F1-10, F1-11 | F1-15, F1-16 | IT: una denegación queda auditada y llega a `audit`; si el `INSERT` en `audit_outbox` falla, 503 y sin cambios; un reenvío no duplica; una diferencia de conciliación da `MISMATCH` y alerta | `./gradlew :libs:platform-audit:integrationTest :services:audit:check` | 3–5 |
| F1-13 | Perfiles y roles en `identity`: `UserAccount`, `RoleGrant`, compatibilidad, `RoleGrantService`, endpoints de la tabla de contratos, eventos al outbox y `AccessHeartbeat` | `backend` | F1-12 | F1-15, F1-16 | IT con los casos de las [secuencias](uml.md#asignar-un-rol-adicional-y-propagarlo): autootorgamiento 422 y auditado, superposición 409, revocación publicada, vigencia vencida ignorada | `./gradlew :services:identity:check` | 2,5–4 |
| F1-14 | Proyección de acceso y límite de frescura en `scheduling`, `clinicalrecord` y `audit` (consumidor en `platform-security`, guarda `DENY_AUTHZ_STALE`, métrica de frescura). En `scheduling` y `clinicalrecord`, con un controlador de prueba solo en `src/integrationTest` | `backend` | F1-10, F1-13 | F1-15, F1-16 | IT: un otorgamiento llega a la proyección en menos de 5 s; sin latido por más de 60 s, los permisos de personal se deniegan (503 `AUTHZ_DATA_STALE`, auditado) y los `OWN` siguen | `./gradlew :services:scheduling:integrationTest :services:clinicalrecord:integrationTest` | 1,5–3 |
| F1-15 | Gateway: rutas, filtros, métricas, contrato FHIR estático y Swagger UI agregado (solo `local`) | `backend` | F1-02, F1-08 | F1-12, F1-13, F1-14, F1-16 | IT: ruta desconocida 404; sin token 401 sin llegar al servicio; un `X-Request-Id` del cliente se reemplaza; `metadata` se sirve; Swagger UI da 404 con `prod`; `dependencyInsight` sin conflictos de Spring ni de Jackson con Gateway y springdoc | `./gradlew :services:gateway:check` | 1,5–2,5 |
| F1-16 | Arranque FHIR: `platform-fhir` (`RestfulServer`, cadena de validación y `OperationOutcome` con códigos), `contracts/fhir/` y la prueba de conformidad de cada servicio | `backend` | F1-08 | F1-12, F1-13, F1-14, F1-15 | IT: una ruta FHIR sin token da 401; un `Patient` inválido en `$validate` da 422 sin valores; la prueba de conformidad falla si un servicio declara un recurso que no está en el contrato; HAPI 9.0.0 funciona sobre Boot 4.2 (incluida la paginación de [FHIR](fhir.md)) | `./gradlew integrationTest --tests '*Fhir*IT'` | 1,5–3 |
| F1-17 | Observabilidad: configuración del colector con lista blanca, Tempo, Prometheus de los cinco servicios, tableros y alertas de Grafana | `devops` | F1-06, F1-10 | F1-12 a F1-16 | Con el perfil `observability`, una petición al gateway aparece como traza en Tempo; las alertas de la [lista](#observabilidad) existen | `docker compose --profile observability up -d --wait` y consulta en Grafana | 1,5–3 |
| F1-18 | Prueba canario de logs, trazas y topics | `qa` | F1-13, F1-15, F1-17 | F1-19 | La prueba falla si aparece el RUN, el nombre o el UUID de un paciente o actor ficticio en los logs o las trazas, o el RUN o el nombre en un topic; pasa con la configuración final | `./gradlew integrationTest --tests '*Canary*IT'` | 1–2 |
| F1-19 | Pruebas de extremo a extremo y de resiliencia en Compose: Kafka detenido, `audit` detenido, proyección sin latido, mensaje venenoso, dos réplicas de un servicio | `qa` | F1-06, F1-12, F1-13, F1-14, F1-15 | F1-18 | Se cumplen los puntos 3 a 5 del criterio de terminado de la fase | Script de E2E documentado en [operación](../operations.md) | 2–3 |
| F1-20 | Documentación: README con diagrama y arranque, [operación](../operations.md) con los comandos reales, mapa de cobertura y skill de verificación | `documentador` | F1-19 | — | Los comandos documentados funcionan tal cual; los enlaces son válidos | Ejecutar los comandos del README | 0,5–1 |
| F1-21 | Revisión del diff de la fase y de las zonas de escritura, y correcciones | `reviewer` + `seguridad`; correcciones del agente dueño | F1-20 | — | Sin hallazgos bloqueantes | Informes de revisión | 2–4 |
| F1-22 | Pasar este desglose a `docs/tareas/fase-1.md` y mantener su estado | `scrum` | F1-00 | Todo | El archivo de tareas refleja este plan | — | 0,5 |

Roles que no participan en la fase 1: `frontend`, `mobile`, `integraciones` (no hay terceros; Kafka es infraestructura interna), `datos-ia`, `ux`, `redactor-ux` y los de negocio.

### Acuerdos de F1-05 (aprobados el 2026-12-21)

- El script de bases y roles vive en `infra/` de `vitacore-health`, a cargo del chat de coordinación.
- `audit_outbox` y `audit_event` se crean con 24 particiones mensuales desde 2026-12.
- Las tablas de mensajería (común A) las escribe `identity` y las de proyección de acceso (común B), `audit`; los demás servicios que las llevan las copian después de que el usuario las apruebe.

### Puntos de control humano

1. **F1-00:** ✅arquitectura y ✅requisitos (incluido el cambio de la regla de revocación). Sin ellos no empieza nada.
2. **Tras F1-01b:** el usuario revisa el informe del spike. Si falla, vuelve a `arquitecto` antes de crear el monorepo.
3. **F1-05:** cambio de esquema. El usuario aprueba las migraciones antes de que otras tareas dependan de ellas.
4. **F1-09:** primer *workflow* en GitHub; el usuario confirma los permisos del repositorio.
5. **F1-21:** revisión aprobada antes de dar la fase por terminada.
6. Commits, PR, fusiones y tags: solo los propone el agente; los ejecuta la sesión principal con confirmación del usuario.

## Estimación

En jornadas de 3 horas de la persona (ver [supuestos](#supuestos)), con 5 jornadas por semana:

| Alcance | Optimista | Probable | Pesimista | Semanas (probable) |
| --- | --- | --- | --- | --- |
| Fase 1 (Hito A) | 39 | 52 | 67 | ≈ 10 (8 a 13) |
| Recorte del MVP (Hito B), después del Hito A | 25 | 32 | 40 | ≈ 6,5 (5 a 8) |
| **Hasta el Hito B** | 64 | 84 | 107 | **≈ 17 (13 a 21), unos 4 meses** |
| Resto de las fases 2 y 3 después del Hito B | 35 | 44 | 50 | ≈ 9 |
| Fase 4 (recordatorios, staging y demo) | 15 | 20 | 25 | ≈ 4 |
| **MVP completo** | 114 | 148 | 182 | **≈ 30 (23 a 36), unos 7 meses** |

- La idea original estimaba de 3 a 4 semanas para todo el MVP. Con microservicios, esa cifra no es realista: solo la fase 1 tiene 23 tareas, y más de un tercio existe solo por la distribución (Kafka, outbox, gateway, varias bases, contratos de eventos y trazas distribuidas).
- Por el mismo método, el monolito modular habría costado aproximadamente la mitad hasta un primer entregable equivalente. Es una estimación, no una medición; la diferencia es el costo que [ADR-0009](../adr/0009-microservicios-y-fronteras.md) acepta.
- Lo que más puede alargar el plazo: el spike F1-01b, la compatibilidad de HAPI FHIR (sin spike previo), la depuración de pruebas distribuidas (contenedores, tiempos y orden de mensajes) y las rondas de revisión. Se recalcula al terminar F1-08, con datos reales.

## Recorte del MVP

**Hito A (fin de la fase 1):** plataforma distribuida demostrable, según el criterio de terminado de arriba. No tiene funciones clínicas ni de agenda, pero muestra lo difícil: seguridad, auditoría fail-closed distribuida, eventos, proyecciones, contratos y trazas.

**Hito B (primera entrega demostrable de negocio):** un flujo completo y vertical, sin el resto de las funciones:

| Incluido | Servicio |
| --- | --- |
| Registrar un paciente y buscarlo por RUN exacto | `identity` |
| Sedes, especialidades y profesionales cargados como semillas (sin pantallas de mantención) | `identity` |
| Disponibilidad creada por el jefe de sede o el médico; reservar y cancelar una hora con choque de horario; registrar la llegada | `scheduling` |
| Registrar una atención con diagnóstico; la saga pasa la hora a `FULFILLED`; relación tratante | `clinicalrecord` y `scheduling` |
| Leer la ficha: el paciente la suya (`OWN`) y el médico tratante (`TREATING`); un acceso ajeno se deniega y se audita | `clinicalrecord` |
| El auditor consulta los accesos de un paciente | `audit` |
| FHIR de solo lectura: `Patient`, `Appointment` y `Encounter` | Varios |
| Prueba de extremo a extremo con Kafka detenido durante una reserva | Todos |

**Queda para después del Hito B:** reprogramar, inasistencia, enmiendas y «registrado por error», antecedentes, observaciones, recetas, indicaciones, consentimientos, acceso de emergencia, `Patient/$everything`, escrituras FHIR, `/fhir/r4`, recordatorios, limitación de tasa, *token exchange*, despliegue en staging y solicitudes de derechos de los titulares.

## Riesgos

| Riesgo | Impacto | Mitigación |
| --- | --- | --- |
| HAPI FHIR 9.0.0 compilado contra Boot 4.0 y Jackson 3.0 falla con Boot 4.2 | Bloquea FHIR | Sin spike previo (decisión del usuario, 2026-12-21): se comprueba en F1-15 y F1-16. Salidas: fijar las versiones conflictivas o esperar HAPI 9.2. Nunca volver a Boot 3 |
| El serializador de Confluent (Jackson 2) choca con Jackson 3 | Bloquea los eventos | Spike F1-01b. Salida: serializador Avro propio sobre `avro` y la API REST del registro, o Apicurio ([ADR-0010](../adr/0010-mensajeria-con-kafka-y-eventos.md)) |
| Licencia del servidor de Schema Registry (Confluent Community License) | Restricción de uso comercial como servicio | Revisión de `legal` antes de producción; Apicurio Registry es compatible con la API de Confluent y se puede cambiar sin tocar los productores |
| Plazo: la estimación supera con creces la idea original | Atraso y desgaste | Hito A y Hito B como entregas intermedias; recalcular tras F1-08 |
| Complejidad operativa (Kafka, varias bases, colector) para una persona | Más fallas de entorno que de código | Compose con *healthchecks*, `kafka-init`, `compose-smoke` en la CI y runbooks en [operación](../operations.md) |
| Errores de consistencia eventual (orden, duplicados, proyecciones atrasadas) | Permisos o estados incorrectos | Versiones de agregado, inbox, límite de frescura fail-closed, pruebas de resiliencia (F1-19) |
| CI lenta (cinco servicios con Testcontainers y Kafka) | Retroalimentación lenta | Contenedores únicos por JVM, caché de Gradle y, después, construir solo lo afectado ([pendientes](../pending.md)) |
| RAM del equipo de desarrollo | Compose no levanta todo | Perfil `observability` opcional; un nodo de Kafka; 8 GB para Docker |
| Spring Boot 4.2 y Spring Cloud 2026.0 pierden el soporte OSS el 2027-12-31 | Sin parches | Planificar el salto a las líneas siguientes antes de esa fecha; Dependabot para los parches |
| La interoperabilidad con otros prestadores exige R4 o CL Core | Hay que construir la fachada `/fhir/r4` | Dominio independiente de la versión y convertidores de HAPI ([ADR-0004](../adr/0004-fhir-r5-con-hapi-fhir.md)) |
| La Ley 21.719 rige desde el 2027-10-15 | Obligaciones nuevas (derechos, brechas, evaluación de impacto) | Diseño alineado desde ya y revisión de `legal` ([cumplimiento](legal-cumplimiento.md)) |
| Perder la KEK o un juego de claves de un servicio | Pérdida irreversible de los datos cifrados de ese servicio | Protección contra borrado en el KMS, respaldo de los juegos de claves envueltos y prueba de restauración que incluya el descifrado |
