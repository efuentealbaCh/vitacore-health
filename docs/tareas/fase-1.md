# Estado de la fase 1

Detalle, criterios y dependencias de cada tarea en el [plan de la fase 1](../arquitectura/fase-1-plan.md). Aquí solo va el estado; actualízalo al terminar o empezar una tarea.

Última actualización: 2026-12-24.

| Tarea | Estado | Notas |
| --- | --- | --- |
| F1-00 Aprobación del diseño | Hecha | |
| F1-01b Spike de mensajería | Hecha | Resultados en [ADR-0010](../adr/0010-mensajeria-con-kafka-y-eventos.md) |
| F1-02 Repositorios | Hecha | Quedan sin hacer: catálogo de versiones (se usa el BOM) y caché de configuración. El Dockerfile llegó con F1-06 y la CI con SBOM con F1-09. Falta declarar `org.apache.avro.SERIALIZABLE_PACKAGES` al arrancar los servicios que consuman eventos |
| F1-03 `platform-test` | Hecha | `platform-test` y un `SmokeIT` por servicio, fusionados con la CI en verde. La exigencia del token la prueban los tests de seguridad de F1-08 |
| F1-04 Realm de Keycloak | Hecha | En `infra/keycloak/`, base y complemento local, con los hallazgos de la revisión de seguridad aplicados. Probado el 2026-12-22 contra Keycloak 26.8.3 ([qué se comprobó](../../infra/keycloak/README.md#comprobado-en-ejecución)). Para F1-08: rechazar personal con `acr` < 2 y pedir `acr_values=2`. Sin probar: WebAuthn y la vista de la consola de cuenta. Pendiente: retención de eventos (`legal`) y dónde se versiona `gen.py` |
| F1-05 Migraciones | Hecha | Fusionadas en los cuatro servicios; `scheduling` y `clinicalrecord` llevan mensajería y proyección de acceso (aprobado el 2026-12-23). Desde F1-10 los cuatro servicios las aplican al arrancar en local y Compose. Ver los [acuerdos](../arquitectura/fase-1-plan.md#acuerdos-de-f1-05-aprobados-el-2026-12-21) |
| F1-06 Compose | Hecha | `compose.yaml`, `infra/docker/service.Dockerfile`, roles y bases, topics y perfil `observability`. Probado el 2026-12-22 desde volúmenes vacíos, en local y en la CI de `gateway`. Desde F1-08 y F1-10 los servicios validan tokens y aplican sus migraciones; aún no se conectan a Kafka (F1-13 y F1-14). El 2026-12-23 se volvió a Java 21 y PostgreSQL 18, que dos PR de Dependabot habían subido, y se probó Keycloak 26.8.4 (61 de 61 comprobaciones del realm) |
| F1-07 `platform-crypto` | En curso | Implementado, con los hallazgos S-01 (guarda que falla cerrado) y S-02 (índice ciego con tabla y tipo de documento) aplicados; fusionado en `vitacore-platform`. Quedan ocho hallazgos bajos (S-03 a S-10) y la elección del KMS. Variables: `VITACORE_KEYSET_<PROPOSITO>` (índice ciego con `_V<n>` y `_CURRENT_VERSION`) |
| F1-08 Core y seguridad | Hecha | `platform-core` y `platform-security` usados por los servicios y el `gateway`. `GET /api/v1/me` es provisional: responde desde el token, sin roles activos ni rechazo de cuentas desactivadas (F1-13). La matriz solo cubre `identity` y `audit`; lo demás se deniega. El acceso del paciente a sus propios accesos queda denegado. Falta documentar `/me` en OpenAPI (necesita springdoc) y auditar las denegaciones (F1-12) |
| F1-09 CI | En curso | Workflows fusionados y en verde en los siete repositorios, con el secreto `VITACORE_READ_TOKEN` cargado; el humo de Compose pasó en el PR de `gateway`. Falta lo que anota el plan (`contracts`, CodeQL, `dependency-review`, humo de FHIR y roles) y comprobar que bajar la cobertura rompe la CI. La CI de `vitacore-health` no construye imágenes, y el humo de `gateway` usa un commit fijo de este repositorio |
| F1-10 Mensajería | Hecha | Outbox, relay, inbox, proyecciones y `.dlt` en `platform-messaging`. Los servicios aún no dependen del módulo (F1-13 y F1-14). La disponibilidad solo incluye la base y Flyway solo corre en el perfil `local`. Pendiente: probar que el consumidor continúa la traza, `FULL_TRANSITIVE` en el registro de Compose y paso de registro de esquemas (inline) antes del despliegue (F1-09) |
| F1-11 Contratos de eventos | Hecha | Esquemas en `vitacore-platform` y AsyncAPI en los cuatro servicios, fusionados (`patientId` viaja como UUID seudónimo). Antes de F1-12: definir cómo se calcula el resumen de `AuditSourceCheckpoint` y decidir si `reasonCode` y `resourceType` pasan a enum. El trabajo `contracts` de la CI queda en F1-09 |
| F1-12 Auditoría distribuida | Pendiente | |
| F1-13 Perfiles y roles | Pendiente | |
| F1-14 Proyección de acceso | Pendiente | |
| F1-15 Gateway | Pendiente | |
| F1-16 FHIR | Pendiente | |
| F1-17 Observabilidad | Pendiente | |
| F1-18 Prueba canario | Pendiente | |
| F1-19 E2E y resiliencia | Pendiente | |
| F1-20 Documentación | Pendiente | |
| F1-21 Revisión | Pendiente | |
| F1-22 Seguimiento de tareas | En curso | Este archivo |
