# Fase 1 (Base): diseño y plan de tareas

> Estado: **borrador**, pendiente de ✅arquitectura y de ✅requisitos para el alcance de la fase. Nada de esto está implementado. Versiones: [ADR-0003](../adr/0003-spring-boot-4-2-y-versiones-de-plataforma.md). Build: [ADR-0002](../adr/0002-gradle-como-herramienta-de-build.md).

## Objetivo y alcance

La [idea del proyecto](../vitacore-health.md) define la fase 1 como «repo, Docker Compose, CI, Keycloak, esquema de base de datos, esqueleto modular». Para que la base sirva a un sistema productivo, este plan añade los cimientos que todas las fases siguientes necesitan: seguridad de base, auditoría fail-closed, perfiles y roles, cifrado de campos y el arranque del servidor FHIR.

**Criterio de terminado de la fase:**
1. `docker compose up` levanta la aplicación, PostgreSQL, Keycloak, Prometheus y Grafana, y la aplicación responde *ready*.
2. `./gradlew check` está en verde en la CI (unitarias, integración con PostgreSQL y Keycloak reales, verificación de módulos y cobertura ≥ 70 % en dominio y servicios).
3. Un administrador ficticio otorga y revoca un rol adicional con auditoría. Un intento denegado (autootorgarse un rol) queda auditado. Si la auditoría no se puede escribir, la operación responde 503 y no cambia nada.
4. `GET /fhir/r5/metadata` devuelve una `CapabilityStatement` R5 válida.
5. Ninguna prueba encuentra datos de personas ni identificadores de pacientes en los logs (prueba canario).

**Fuera de la fase 1:** CRUD de pacientes y profesionales, disponibilidad y reservas (fase 2), ficha clínica, recursos FHIR clínicos y acceso de emergencia (fase 3), recordatorios y despliegue de la demo (fase 4).

## Estructura del repositorio

```text
vitacore-health/
├── build.gradle.kts, settings.gradle.kts
├── gradle/libs.versions.toml, gradle/wrapper/…, gradlew, gradlew.bat
├── Dockerfile, .dockerignore, docker-compose.yml, .env.example
├── infra/
│   ├── postgres/init/01-roles-and-databases.sh    # bases vitacore y keycloak, roles; claves desde el entorno
│   ├── keycloak/realm-vitacore.json                # realm de desarrollo con usuarios ficticios
│   ├── prometheus/prometheus.yml
│   └── grafana/provisioning/{datasources,dashboards}/
├── .github/workflows/ci.yml, .github/workflows/codeql.yml, .github/dependabot.yml
├── src/main/java/cl/vitacore/…                      # ver «Estructura de paquetes»
├── src/main/resources/
│   ├── application.yml, application-local.yml, application-prod.yml
│   ├── db/migration/V1__…sql                         # Flyway (todas las bases)
│   ├── db/seed/…                                      # solo perfiles local y test: datos ficticios
│   └── fhir/                                          # perfiles R5 y value sets de VitaCore
├── src/test/java/…                                    # *Test.java (unitarias, sin Docker)
├── src/integrationTest/java/…                         # *IT.java (Testcontainers)
├── src/integrationTest/resources/keycloak/realm-test.json
└── docs/…
```

## Estructura de paquetes

Paquete raíz propuesto: `cl.vitacore` (`group = "cl.vitacore"`, pendiente de confirmar). Las reglas están en [ADR-0008](../adr/0008-estrategia-de-modulos.md).

```text
cl.vitacore
├── VitaCoreApplication
├── platform                      # técnico; no depende de ningún módulo de negocio
│   ├── authz      (@NamedInterface) ActorContext, ActiveGrant, Role, BaseProfile, Action, ResourceRef,
│   │                                AccessPolicy, AccessDecision, PurposeOfUse, ActorContextProvider (lo implementa identity)
│   ├── crypto     (@NamedInterface) FieldCipher, BlindIndexer, KeyPurpose
│   ├── web        (@NamedInterface) ErrorCode, ApiException, manejo global de errores (problem+json)
│   ├── security                     SecurityConfig, validación de audiencia, filtro de acr, RequestIdFilter
│   ├── fhir                         FhirServerConfig, CapabilityStatement, smart-configuration, cadena de validación
│   └── observability                métricas propias y configuración de logs
├── identity
│   ├── IdentityApi, PatientSummary, PractitionerSummary, eventos   # API pública
│   └── internal/{domain, application, persistence, web, fhir}
├── scheduling
│   ├── SchedulingApi, CareRelationshipQuery, AppointmentSummary
│   └── internal/…
├── clinicalrecord
│   ├── ClinicalRecordApi
│   └── internal/…
└── audit
    ├── AuditRecorder, AuditEntry, AuditAction, AuditOutcome, AuditQuery
    └── internal/…
```

- Los enums de autorización (`Role`, `BaseProfile` y `PurposeOfUse`) viven en `platform.authz`, para que `platform` no dependa de `identity`. `identity` implementa `ActorContextProvider`.
- Las entidades JPA, los repositorios y los controladores siempre van en `internal`.

## Build (Gradle)

- Plugins: `java`, `org.springframework.boot` 4.2.1, `jacoco`, `com.diffplug.spotless` (formato), `net.ltgt.errorprone` (Error Prone + NullAway) y `org.cyclonedx.bom` (SBOM). Las dependencias se gestionan con `platform(SpringBootPlugin.BOM_COORDINATES)` y el BOM de Spring Modulith. Las versiones de los plugins que no son de Spring se fijan al crear el build; no las verifiqué en este diseño.
- Toolchain Java 21. `-Werror` en la compilación principal, salvo las advertencias que se acuerden.
- Suite `integrationTest` (JVM Test Suite) con Testcontainers. `check` depende de ella.
- `jacocoTestCoverageVerification` combina `test.exec` e `integrationTest.exec`, incluye `**/internal/domain/**` y `**/internal/application/**` y exige un mínimo de 0,70 de líneas.

## Keycloak (realm `vitacore`)

| Elemento | Diseño |
| --- | --- |
| Versión | `quay.io/keycloak/keycloak:26.8.3` en todos los entornos |
| Base de datos | Propia (`keycloak`), separada de la de VitaCore. En local está en el mismo servidor PostgreSQL |
| Inicio de sesión | Por correo electrónico. Sin autorregistro (pendiente). Verificación de correo. Protección contra fuerza bruta. Política de contraseñas: largo mínimo de 12, sin repetir las últimas 5, distinta del usuario |
| Realm roles | `patient`, `physician`, `administrative` y `administrator` (solo el perfil base). Rol compuesto `staff` = `physician` + `administrative` + `administrator`, usado en la condición de MFA |
| Grupos | `/patients`, `/staff/physicians`, `/staff/administrative` y `/staff/administrators`, cada uno con su realm role, para administrar más fácil |
| Clientes | `vitacore-api`: solo audiencia, sin flujos. `vitacore-web`: público, Authorization Code + PKCE S256 obligatorio, redirect URIs exactas, sin implicit ni direct grants. `vitacore-api-tests`: **solo en `realm-test.json`**, con direct access grants para las pruebas. `vitacore-provisioner`: confidencial con cuenta de servicio y permisos mínimos de `realm-management` (fase 2) |
| Client scopes | `vitacore-audience` (mapper de audiencia `vitacore-api`), `fhirUser` (atributo `fhir_user` → claim `fhirUser`), scopes SMART v2 como opcionales ([FHIR](fhir.md#smart-on-fhir-y-scopes)) y `acr` |
| Claims usadas por la aplicación | `sub`, `iss`, `aud`, `exp`, `azp`, `scope`, `realm_access.roles`, `acr` y `fhirUser`. La aplicación no lee nombres ni correo del token |
| MFA | Flujo de navegador propio: usuario y contraseña, y luego un subflujo condicional (*Condition - User Role* `staff` **o** *Condition - Level of Authentication* = 2) que pide OTP o WebAuthn. Mapeo ACR→LoA: `1` = contraseña, `2` = MFA. Acción requerida *Configure OTP* para el personal en su primer ingreso. Para pacientes, MFA opcional |
| Tokens | Access token de 5 min. Sesión inactiva: 30 min. Sesión máxima: 10 h para el personal. Rotación de refresh token (*Revoke Refresh Token*, reutilización 0) |
| Eventos | Eventos de inicio de sesión y de administración activados, sin la representación de los objetos (que contiene datos personales). Retención: pendiente con `legal` |
| Emisor en local | `KC_HOSTNAME=http://localhost:8180`, para que el `iss` sea el mismo dentro y fuera de Docker. La aplicación valida ese `iss` y descarga las JWKS por la red interna (`http://keycloak:8080/realms/vitacore/protocol/openid-connect/certs`) |
| Usuarios ficticios | Con `id` fijo en el JSON del realm (así el `sub` es predecible). Las semillas locales de `user_account` usan esos mismos UUID |
| Primer administrador en producción | Procedimiento operativo aprobado por dos personas, nunca una semilla |

## Docker Compose (local)

| Servicio | Imagen | Puertos (solo `127.0.0.1`) | Notas |
| --- | --- | --- | --- |
| `postgres` | `postgres:18` | 5432 | Script de inicio que crea las bases y los roles con contraseñas del `.env`. Volumen `pgdata`. Healthcheck `pg_isready` |
| `keycloak` | `quay.io/keycloak/keycloak:26.8.3` | 8180 → 8080 | `start-dev --import-realm` con `infra/keycloak` en solo lectura. `KC_HEALTH_ENABLED` y `KC_METRICS_ENABLED`. Healthcheck en el puerto de gestión 9000 |
| `app` | Construida con el `Dockerfile` | 8080 (API), 8081 (gestión) | Perfil `local`. Espera a que `postgres` y `keycloak` estén sanos. Healthcheck de *readiness* |
| `prometheus` | `prom/prometheus` (tag fijo al implementar) | 9090 | Lee `app:8081/actuator/prometheus` |
| `grafana` | `grafana/grafana` (tag fijo al implementar) | 3000 | Fuente de datos y tableros provisionados (JVM, HTTP, auditoría y accesos denegados) |

- `Dockerfile` en varias etapas: compila con `./gradlew bootJar` sobre un JDK 21 y ejecuta sobre un JRE 21 con un usuario sin privilegios, con el jar por capas y sin herramientas de shell en la imagen final si se usa una imagen *distroless*.
- `.env.example` solo trae valores de ejemplo, marcados como no aptos para producción, incluidos los juegos de claves de prueba. `.env` está en `.gitignore`.
- `docker compose down` no borra volúmenes; para borrarlos hay que pedirlo explícitamente (`-v`).

## Integración continua (GitHub Actions)

| Trabajo | Cuándo | Qué hace |
| --- | --- | --- |
| `build` | PR y push a `main` | Temurin 21 y `gradle/actions/setup-gradle` (valida el wrapper y gestiona la caché). Ejecuta `./gradlew check`: formato (Spotless), Error Prone y NullAway, unitarias, `ModularityTest`, ArchUnit, integración con Testcontainers y umbral de JaCoCo. Sube los informes de pruebas y de cobertura (datos ficticios) |
| `codeql` | PR, `main` y semanal | CodeQL `java-kotlin` con `security-extended` |
| `dependency-review` | PR | `actions/dependency-review-action`; falla con vulnerabilidades altas |
| `secrets` | PR y `main` | gitleaks sobre el diff |
| `image` | PR y `main` | Construye la imagen, la escanea con Trivy (falla con HIGH o CRITICAL que tengan corrección) y genera el SBOM CycloneDX |
| `compose-smoke` | PR y `main` | `docker compose up -d --wait` con un proyecto propio, comprueba la salud por Actuator y `GET /fhir/r5/metadata`, y termina con `docker compose down -v` (solo los volúmenes de ese proyecto) |

- Permisos mínimos (`permissions: contents: read`, más lo que pida CodeQL). Acciones fijadas por SHA. Sin secretos en la CI de la fase 1: todo usa valores ficticios.
- Dependabot para `gradle`, `github-actions` y `docker`, con agrupación semanal.
- Pendiente: `.github/paths-filter.yml` ([pendientes](../pending.md)) y la verificación de dependencias de Gradle (`verification-metadata.xml`), que mejora la cadena de suministro pero cuesta mantenimiento.

## Observabilidad

- **Actuator** en un puerto de gestión aparte (8081), que no se publica hacia afuera. Solo se exponen `health` (grupos `liveness` y `readiness`, con base de datos), `info` y `prometheus`. `heapdump`, `threaddump`, `env`, `configprops` y `loggers` están deshabilitados en `prod`.
- **Métricas** (Micrometer + Prometheus), siempre con etiquetas de baja cardinalidad:
  - `vitacore.audit.write.failures` (contador; alerta si es mayor que 0);
  - `vitacore.access.decisions{outcome, reason, resource_type}`;
  - `vitacore.crypto.operations{purpose, operation}` (temporizador);
  - las métricas HTTP estándar con la ruta como plantilla.
- **Logs** estructurados en JSON (formato ECS de Spring Boot) a la salida estándar. El MDC lleva `request_id`, `trace_id` y `span_id`; no lleva el actor ni el paciente. Las reglas de exclusión están en [datos sensibles](datos-sensibles.md#qué-nunca-va-a-logs-métricas-trazas-ni-mensajes-de-error).
- **Trazas**: Micrometer Tracing con exportación OTLP opcional, desactivada en local salvo que se habilite (fase 4).
- **Alertas** (Grafana): fallas de auditoría, tasa de 5xx, picos de `DENY`, Keycloak o JWKS no disponibles, saturación del pool de conexiones y vencimiento de certificados.

## Entornos y secretos

| Entorno | Datos | Claves de cifrado | Keycloak | Base de datos | Quién despliega |
| --- | --- | --- | --- | --- | --- |
| Local | Ficticios | Juegos de claves de prueba del `.env` | Contenedor `start-dev` | Contenedor | La persona que desarrolla |
| CI | Ficticios | Juegos de claves de prueba en los recursos de prueba | Testcontainers con `realm-test.json` | Testcontainers | GitHub Actions |
| Staging o demo | **Solo ficticios** | KMS, KEK de staging | Instancia propia con modo `start` y TLS | Servicio gestionado propio | `devops` con aprobación |
| Producción | Reales | KMS, KEK de producción | Clúster propio con su base | Servicio gestionado con alta disponibilidad, PITR y respaldos en una segunda ubicación | `devops`, solo con ✅producción |

- Nunca se copian datos de producción a otro entorno, ni siquiera seudonimizados, sin aprobación y sin evaluación legal.
- **Secretos en producción**: un gestor de secretos del proveedor (o Vault) los inyecta como variables de entorno o archivos montados al arrancar. Nunca van en imágenes, en el Compose de producción ni en el repositorio. Son: credenciales de base (`vitacore_app` y, por separado, `vitacore_migrator`, que solo usa el trabajo de migración), juegos de claves envueltos, credenciales del cliente aprovisionador de Keycloak (fase 2) y la clave del almacenamiento WORM.
- Rotación: credenciales de base con dos usuarios alternados; juegos de claves según [datos sensibles](datos-sensibles.md#gestión-de-claves).
- Las migraciones de producción corren como un trabajo aparte antes del despliegue, con `vitacore_migrator`. La aplicación arranca con `vitacore_app` y `spring.flyway.enabled=false` en `prod`.
- RPO y RTO de producción, proveedor, región y prueba de restauración: pendientes ([pendientes](../pending.md)).

## Contratos de API de la fase 1

Convenciones para todas las fases:
- REST bajo `/api/v1`, JSON y fechas ISO-8601 en UTC (`Instant`). La zona de la sede viaja aparte.
- Los errores son `application/problem+json` (RFC 9457) con `code` estable y `requestId`. Nunca repiten los valores enviados. Los errores de validación indican la ruta del campo, no su valor.
- Concurrencia optimista: `ETag` e `If-Match` con la `version` del agregado (412 `PRECONDITION_FAILED` si no coincide).
- OpenAPI con springdoc en `/v3/api-docs`, solo en `local` y `test`.

| Método y ruta | Quién | Respuesta correcta | Errores |
| --- | --- | --- | --- |
| `GET /actuator/health/{liveness,readiness}` (puerto 8081) | Público en la red interna | 200 `{"status":"UP"}` | 503 |
| `GET /fhir/r5/metadata` | Público | 200 `CapabilityStatement` R5 | — |
| `GET /fhir/r5/.well-known/smart-configuration` | Público | 200 JSON de descubrimiento SMART | — |
| `GET /api/v1/me` | Autenticado | 200 `{"userId","baseProfile","activeRoles":[{"grantId","role","scopeType","siteId","validUntil"}],"mfa":true}`, sin nombres ni datos de contacto | 401 `AUTH_REQUIRED` o `AUTH_INVALID_TOKEN`, 403 `DENY_ACCOUNT_DISABLED` como `ACCESS_DENIED` |
| `GET /api/v1/users/{userId}/role-grants?status=active\|all` | Según la [matriz](permisos.md) | 200 lista de otorgamientos, sin el motivo | 401, 401 `AUTH_STEP_UP_REQUIRED`, 403 `ACCESS_DENIED`, 404 `USER_NOT_FOUND`, 503 `AUDIT_UNAVAILABLE` |
| `POST /api/v1/users/{userId}/role-grants` | `ADMINISTRATOR` | 201 `{"id","userId","role","scopeType","siteId","validFrom","validUntil","grantedBy","grantedAt","status":"ACTIVE"}` | 400 `VALIDATION_FAILED`, 401, 403 `ACCESS_DENIED`, 404 `USER_NOT_FOUND` o `SITE_NOT_FOUND`, 409 `ROLE_GRANT_OVERLAP`, 422 `ROLE_GRANT_NOT_ALLOWED` (incompatible, a sí mismo o vigencia mayor de 12 meses), 503 `AUDIT_UNAVAILABLE` |
| `POST /api/v1/role-grants/{grantId}/revoke` | `ADMINISTRATOR` | 200 otorgamiento con `status: "REVOKED"` | 400, 401, 403, 404 `ROLE_GRANT_NOT_FOUND`, 409 `ROLE_GRANT_ALREADY_REVOKED`, 503 |

Cuerpo de `POST /api/v1/users/{userId}/role-grants`:

```json
{
  "role": "SITE_MANAGER",
  "siteId": "6f1c2a8e-0000-4000-8000-000000000001",
  "validFrom": "2027-01-01T03:00:00Z",
  "validUntil": "2027-12-31T03:00:00Z",
  "reason": "Jefatura de la sede Centro, resolución interna 12/2026"
}
```

Si falta MFA, la respuesta es `401` con `WWW-Authenticate: Bearer error="insufficient_user_authentication", acr_values="2"` (RFC 9470) y el cuerpo `{"code":"AUTH_STEP_UP_REQUIRED"}`.

Rutas previstas en las fases siguientes. Son solo orientativas; su contrato se fija con sus requisitos:

| Fase | Rutas |
| --- | --- |
| 2 | `POST /api/v1/patients`, `POST /api/v1/patients/search` (RUN en el cuerpo), `GET /api/v1/availability/slots`, `POST /api/v1/appointments`, `POST /api/v1/appointments/{id}/reschedule`, `POST /api/v1/appointments/{id}/cancel`, `POST /api/v1/appointments/{id}/arrival`, más `Patient`, `Practitioner`, `PractitionerRole`, `Location`, `Schedule`, `Slot` y `Appointment` en `/fhir/r5` |
| 3 | `POST /api/v1/patients/{patientId}/encounters`, `GET /api/v1/patients/{patientId}/clinical-record`, entradas y enmiendas, `GET /api/v1/audit-events`, más los recursos clínicos, `AuditEvent` y `Provenance` en `/fhir/r5` |

## Desglose de tareas

El orden es obligatorio donde se indica una dependencia. «∥» indica que las tareas pueden ir en paralelo, en worktrees separados (`.worktrees/<agente>`), porque escriben en zonas disjuntas.

| Id | Tarea | Agente | Depende de | Paralelo con | Terminado cuando | Verificación |
| --- | --- | --- | --- | --- | --- | --- |
| F1-00 | Aprobar el diseño y el alcance; resolver las preguntas bloqueantes de [pendientes](../pending.md) (paquete raíz) | Usuario y sesión principal | — | — | ✅arquitectura y ✅requisitos de la fase 1 dados en el prompt | — |
| F1-01 | Build Gradle mínimo + **spike de compatibilidad**: Boot 4.2.1, HAPI 9.0.0 (structures-r5, server, validation), Modulith 2.2.0, springdoc 3.3.0, Tink y Testcontainers 2.0 | `backend` | F1-00 | — | La aplicación arranca y `/fhir/r5/metadata` responde R5. `dependencyInsight` sin conflictos de Spring ni Jackson. Informe del spike. **Si falla, se para y vuelve a `arquitecto`** | `./gradlew compileJava test` y `./gradlew dependencyInsight --dependency tools.jackson.core` |
| F1-02 | Esqueleto modular: paquetes, `package-info` con dependencias permitidas, `ModularityTest` y reglas ArchUnit | `backend` | F1-01 | F1-03 ∥ F1-04 ∥ F1-05 | `ModularityTest` y ArchUnit en verde; un import prohibido de prueba hace fallar el build | `./gradlew test` |
| F1-03 | Soporte de integración: contenedores únicos de PostgreSQL 18 y Keycloak 26.8.3, `realm-test.json`, ayuda para obtener tokens y configuración de JaCoCo | `qa` | F1-01 | F1-02 ∥ F1-04 ∥ F1-05 | Un `SmokeIT` obtiene un token del realm de prueba y llega a la aplicación; Keycloak se inicia una sola vez por JVM | `./gradlew integrationTest` |
| F1-04 | Realm de Keycloak como código (`infra/keycloak/realm-vitacore.json`): roles, grupos, clientes, scopes, mappers, flujo con MFA y usuarios ficticios | `devops` (revisión de `seguridad`) | F1-01 | F1-02 ∥ F1-03 ∥ F1-05 | La importación no da errores. El personal ficticio debe configurar OTP. El token trae `aud`, `acr` y `fhirUser` | Importación en el contenedor y token decodificado en local (sin registrarlo) |
| F1-05 | Migraciones Flyway V1…Vn según el [modelo de datos](modelo-datos.md): esquemas, privilegios, tablas, `EXCLUDE`, triggers y particiones de auditoría; más semillas solo para local y test | `dba` | F1-01 | F1-02 ∥ F1-03 ∥ F1-04 | Pruebas de migración y de restricciones: choque de horario, superposición de roles, autootorgamiento, inmutabilidad de la auditoría y de la ficha, `vitacore_app` sin `DELETE` | `./gradlew integrationTest --tests '*Migration*IT'` |
| F1-06 | Compose y Dockerfile: servicios, `.env.example`, script de inicio de PostgreSQL y provisión de Prometheus y Grafana | `devops` | F1-04 | F1-07 | `docker compose up` deja todo sano; inicio de sesión con un usuario ficticio; métricas visibles en Prometheus | `docker compose -p vc-f1 up -d --wait` y `curl` a `readiness` |
| F1-07 | Cifrado de campos (`platform.crypto`): Tink, AAD, carga de juegos de claves, guarda de `prod` e índice ciego | `backend` | F1-02 | F1-06 | Pruebas: AAD de otra fila falla, una clave rotada sigue descifrando, `prod` con clave de prueba no arranca, RUN normalizado | `./gradlew test` |
| F1-08 | Seguridad base: resource server, audiencia e `iss`, `ActorContextProvider`, exigencia de `acr` (RFC 9470), problem+json con códigos, `RequestIdFilter`, Actuator y `GET /api/v1/me` | `backend` | F1-03, F1-05, F1-07 | F1-09 | IT: sin token 401, audiencia incorrecta 401, personal sin `acr` 2 → 401 `AUTH_STEP_UP_REQUIRED`, token válido 200 | `./gradlew integrationTest --tests '*Security*IT'` |
| F1-09 | CI: workflows, Dependabot y `compose-smoke` | `devops` | F1-06 | F1-08 | La PR de prueba corre todos los trabajos en verde; bajar la cobertura bajo el 70 % hace fallar `build` | Ejecución de la PR en GitHub Actions |
| F1-10 | Auditoría fail-closed (`audit`): `AuditRecorder` en la misma transacción y en una propia, HMAC por fila, punto de control diario y métricas | `backend` | F1-08 | — | IT: una denegación queda auditada; si la escritura de auditoría falla, la respuesta es 503 y no hay cambio; `UPDATE` y `DELETE` de auditoría fallan | `./gradlew integrationTest --tests '*Audit*IT'` |
| F1-11 | Perfiles y roles (`identity`): `UserAccount`, `RoleGrant`, compatibilidad, `RoleGrantService` y los endpoints de la tabla de contratos | `backend` | F1-10 | — | IT con los casos del [diagrama de secuencia](uml.md#asignar-un-rol-adicional): autootorgamiento 422 y auditado, superposición 409, revocación con efecto inmediato y vigencia vencida ignorada | `./gradlew integrationTest --tests '*RoleGrant*IT'` |
| F1-12 | Arranque FHIR: `RestfulServer` en `/fhir/r5`, `CapabilityStatement`, `smart-configuration`, cadena de validación y `OperationOutcome` con códigos | `backend` | F1-08 | F1-10, F1-11 en otro worktree | IT: `metadata` público y válido; otra ruta FHIR sin token da 401; un `Patient` inválido en `$validate` da 422 sin valores | `./gradlew integrationTest --tests '*Fhir*IT'` |
| F1-13 | Prueba canario de logs y revisión de la configuración de logging | `qa` | F1-11, F1-12 | — | La prueba falla si aparece el RUN, el nombre o el UUID de un paciente ficticio en los logs capturados; pasa con la configuración final | `./gradlew integrationTest --tests '*LogCanary*IT'` |
| F1-14 | Documentación: README con diagrama y arranque, `docs/operations.md`, mapa de cobertura y verificación | `documentador` | F1-13 | — | Los comandos documentados funcionan tal cual; los enlaces son válidos | Ejecutar los comandos del README |
| F1-15 | Revisión del diff de la fase y de las zonas de escritura | `reviewer` + `seguridad` | F1-14 | — | Sin hallazgos bloqueantes | Informe de revisión |
| F1-16 | Pasar este desglose a `docs/tareas/fase-1.md` y mantener su estado | `scrum` | F1-00 | Todo | El archivo de tareas refleja este plan | — |

Prioridad si falta tiempo (la fase dura una semana de unas 3 horas al día, lo que es ajustado para este alcance): **imprescindibles** F1-01 a F1-11 y F1-13; **se pueden mover a la fase 2** F1-12 (salvo `metadata`) y parte de F1-06 (Grafana).

## Riesgos

| Riesgo | Impacto | Mitigación |
| --- | --- | --- |
| HAPI FHIR 9.0.0 compilado contra Boot 4.0 y Jackson 3.0 falla con Boot 4.2 | Bloquea FHIR | Spike F1-01 primero. Salidas: fijar las versiones conflictivas o esperar HAPI 9.2. Nunca volver a Boot 3 |
| La interoperabilidad con otros prestadores exige R4 o CL Core | Hay que construir la fachada `/fhir/r4` | Dominio independiente de la versión y convertidores de HAPI ([ADR-0004](../adr/0004-fhir-r5-con-hapi-fhir.md)) |
| Spring Boot 4.2 pierde el soporte OSS el 2027-12-31 | Sin parches | Actualizar a la línea siguiente antes de esa fecha; Dependabot ayuda con los parches |
| La Ley 21.719 rige desde el 2027-10-15 | Obligaciones nuevas (derechos, brechas, evaluación de impacto) | Diseño alineado desde ya y revisión de `legal` ([cumplimiento](legal-cumplimiento.md)) |
| Perder la KEK o el juego de claves | Pérdida irreversible de los datos cifrados | Protección contra borrado en el KMS, respaldo de los juegos de claves envueltos y prueba de restauración que incluya el descifrado |
| Costo de una consulta de otorgamientos y una inserción de auditoría por cada acceso | Latencia | Índices dedicados. Medir con `performance` en la fase 3 antes de añadir caché |
| Alcance de la fase 1 mayor que una semana | Atraso | Prioridad indicada arriba |
| Arranque lento de Keycloak en la CI | CI lenta | Contenedor único por JVM y caché de imágenes |
