# Estado de la fase 1

Detalle, criterios y dependencias de cada tarea en el [plan de la fase 1](../arquitectura/fase-1-plan.md). Aquí solo va el estado; actualízalo al terminar o empezar una tarea.

Última actualización: 2026-12-21.

| Tarea | Estado | Notas |
| --- | --- | --- |
| F1-00 Aprobación del diseño | Hecha | |
| F1-01b Spike de mensajería | Hecha | Resultados en [ADR-0010](../adr/0010-mensajeria-con-kafka-y-eventos.md) |
| F1-02 Repositorios | Hecha | Quedan sin hacer: SBOM, catálogo de versiones (se usa el BOM), caché de configuración, Dockerfiles y CI. Falta declarar `org.apache.avro.SERIALIZABLE_PACKAGES` al arrancar los servicios que consuman eventos |
| F1-03 `platform-test` | Pendiente | Necesita el realm de F1-04 para cerrarse |
| F1-04 Realm de Keycloak | Pendiente | |
| F1-05 Migraciones | Pendiente | Antes, resolver las tres preguntas de [pendientes](../pending.md#antes-de-las-migraciones-f1-05) |
| F1-06 Compose | Pendiente | |
| F1-07 `platform-crypto` | Pendiente | |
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
