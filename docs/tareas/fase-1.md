# Estado de la fase 1

Detalle, criterios y dependencias de cada tarea en el [plan de la fase 1](../arquitectura/fase-1-plan.md). Aquí solo va el estado; actualízalo al terminar o empezar una tarea.

Última actualización: 2026-12-21.

| Tarea | Estado | Notas |
| --- | --- | --- |
| F1-00 Aprobación del diseño | Hecha | |
| F1-01b Spike de mensajería | Hecha | Resultados en [ADR-0010](../adr/0010-mensajeria-con-kafka-y-eventos.md) |
| F1-02 Repositorios | Hecha | Quedan sin hacer: SBOM, catálogo de versiones (se usa el BOM), caché de configuración, Dockerfiles y CI. Falta declarar `org.apache.avro.SERIALIZABLE_PACKAGES` al arrancar los servicios que consuman eventos |
| F1-03 `platform-test` | Pendiente | Necesita el realm de F1-04 para cerrarse |
| F1-04 Realm de Keycloak | En curso | Escrito en `infra/keycloak/`, dividido en base y complemento local. Aplicado tras la revisión de seguridad (2026-12-22): MFA obligatorio del personal sin depender de `acr_values` y `minimum.acr.value=2` más PKCE en `account`/`account-console` (S-01, S-09); aprovisionador deshabilitado y sin secreto (S-02); base sin valores locales con `check-realm.py` (S-03); sin listener `jboss-logging`, sin scopes `profile`/`email` y límites de largo (S-04, S-06, S-10); nombres en Keycloak sin ir a los tokens (S-05). **Nada se probó en ejecución tras estos cambios** (Docker caído): faltan `acr_values=1` con cada usuario de personal, la consola de cuenta sin `profile`/`email`, `offline_access`, fuerza bruta, política de contraseñas, eventos y tokens de admin, administrativa y auditor (lista en la sesión de revisión). Quedan pendientes `datos-sensibles.md` (nombres en Keycloak), la retención de eventos (90 días provisional) y decidir dónde se versiona `gen.py` |
| F1-05 Migraciones | En curso | `identity` y `audit` escritas, sin aprobar; ver los [acuerdos](../arquitectura/fase-1-plan.md#acuerdos-de-f1-05-aprobados-el-2026-12-21) |
| F1-06 Compose | Pendiente | |
| F1-07 `platform-crypto` | En curso | |
| F1-08 Core y seguridad | Pendiente | |
| F1-09 CI | Pendiente | |
| F1-10 Mensajería | Pendiente | |
| F1-11 Contratos de eventos | Pendiente | |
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
