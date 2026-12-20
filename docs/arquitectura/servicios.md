# Catálogo de servicios

> Estado: **borrador técnico**, pendiente de ✅arquitectura. Decisión: [ADR-0009](../adr/0009-microservicios-y-fronteras.md). Los eventos están en el [catálogo de eventos](eventos.md), las tablas en el [modelo de datos](modelo-datos.md) y los permisos en la [matriz](permisos.md).

## Resumen

| Servicio | Responsabilidad | Base | Juegos de claves | Expone | Nivel |
| --- | --- | --- | --- | --- | --- |
| `gateway` | Entrada única: TLS (en producción lo termina el ingress), enrutamiento, validación del JWT, `X-Request-Id`, `CapabilityStatement` agregada y, en `local`, Swagger UI | Ninguna | Ninguno | Todas las rutas públicas | 0 |
| `identity` | Identidad y organización: usuarios, perfil base, roles adicionales, pacientes, profesionales, sedes y especialidades | `identity` | `identity-pii`, `blind-index` | `/api/v1/me`, `/api/v1/users/**`, `/api/v1/role-grants/**`, `/api/v1/patients` (alta, búsqueda y lectura de un paciente), `/api/v1/practitioners/**`, `/api/v1/sites/**`, `/api/v1/specialties/**`; FHIR `Patient`, `Practitioner`, `PractitionerRole`, `Location`, `Organization` | 0 |
| `scheduling` | Agenda: disponibilidad, horas, choques de horario y recordatorios | `scheduling` | `appointment-note` (si se aprueba) | `/api/v1/availability/**`, `/api/v1/appointments/**`; FHIR `Schedule`, `Slot`, `Appointment` | 1 |
| `clinicalrecord` | Ficha clínica y relación tratante | `clinicalrecord` | `clinical` | `/api/v1/patients/{patientId}/clinical-record/**`, `/api/v1/patients/{patientId}/encounters/**`; FHIR `Encounter`, `Condition`, `Observation`, `MedicationRequest`, `AllergyIntolerance`, `CarePlan`, `Consent`, `Provenance` | 1 |
| `audit` | Registro consolidado de auditoría, integridad y conciliación | `audit` | `audit-integrity` | `/api/v1/audit-events/**`; FHIR `AuditEvent` | 1 |

Nivel 0: si cae, afecta a todo el sistema (al menos 2 réplicas en producción). Nivel 1: si cae, afecta a su función. Las rutas de las fases 2 y 3 son orientativas hasta sus requisitos ([plan](fase-1-plan.md#contratos-de-api-de-la-fase-1)).

## Dueño de cada dato

Cada dato tiene un solo servicio dueño, que es el único que lo escribe. Los demás solo tienen proyecciones de solo lectura, construidas desde eventos, sin datos personales.

| Dato | Dueño | Lo replican | Cómo | Qué se replica |
| --- | --- | --- | --- | --- |
| Cuenta de usuario y perfil base | `identity` | `scheduling`, `clinicalrecord`, `audit` | `vitacore.identity.access.v1` | Id, perfil base, estado y vínculo con paciente o profesional |
| Otorgamiento de rol | `identity` | `scheduling`, `clinicalrecord`, `audit` | `vitacore.identity.access.v1` | Rol, origen, alcance, sede y vigencia; nunca el motivo ni el otorgante |
| Paciente (identificación y contacto) | `identity` | Nadie | — | Solo su estado viaja en `vitacore.identity.patient.v1`, sin datos personales |
| Sede, especialidad, profesional y su rol por sede | `identity` | `scheduling`, `clinicalrecord` | `vitacore.identity.directory.v1` | Ids, estados, zona horaria y periodos; sin RUN ni nombres |
| Disponibilidad | `scheduling` | Nadie | — | — |
| Hora y su historial | `scheduling` | `clinicalrecord`, `identity` | `vitacore.scheduling.appointment.v1` | Paciente, profesional, sede, periodo y estado; nunca el motivo |
| Recordatorio | `scheduling` | Nadie (en el futuro, `notification`) | `vitacore.scheduling.reminder.v1` | Ids y fecha de envío |
| Ficha, atención, entradas clínicas y consentimientos | `clinicalrecord` | Nadie | — | Solo el hecho de la atención (`EncounterRegistered`), sin contenido |
| Relación tratante | `clinicalrecord` | `identity` | `vitacore.clinicalrecord.care-relationship.v1` | Profesional, paciente y periodos vigentes |
| Evento de auditoría | `audit` (consolidado) | — | Cada servicio lo escribe primero en su `audit_outbox` y lo publica en `vitacore.audit.access-event.v1` | Contenido mínimo de [ADR-0012](../adr/0012-auditoria-fail-closed-distribuida.md) |
| Usuario de Keycloak, credenciales y sesiones | Keycloak | — | — | Solo el `sub` y los claims del token |

## Contratos entre servicios

### Asíncronos (Kafka)

| Productor | Topic | Consumidores | Para qué |
| --- | --- | --- | --- |
| `identity` | `vitacore.identity.access.v1` | `scheduling`, `clinicalrecord`, `audit` | Contexto del actor y autorización |
| `identity` | `vitacore.identity.directory.v1` | `scheduling`, `clinicalrecord` | Profesional activo en la sede, zona horaria y alcance `SITE` |
| `identity` | `vitacore.identity.patient.v1` | `scheduling`, `clinicalrecord` | Paciente existente y activo |
| `scheduling` | `vitacore.scheduling.appointment.v1` | `clinicalrecord`, `identity` | Relación tratante y hora de la atención (`clinicalrecord`); alcance `LOOKUP` al leer un paciente (`identity`) |
| `scheduling` | `vitacore.scheduling.reminder.v1` | Ninguno en el MVP | Futuro `notification` |
| `clinicalrecord` | `vitacore.clinicalrecord.encounter.v1` | `scheduling` | Pasar la hora a `FULFILLED` (saga) |
| `clinicalrecord` | `vitacore.clinicalrecord.care-relationship.v1` | `identity` | Alcance `TREATING` en los datos del paciente |
| `identity`, `scheduling`, `clinicalrecord` | `vitacore.audit.access-event.v1` | `audit` | Consolidar la auditoría |
| `identity`, `scheduling`, `clinicalrecord` | `vitacore.audit.source-checkpoint.v1` | `audit` | Conciliación diaria |

### Síncronos (HTTP)

| Llamante | Llamado | Ruta | Cuándo | Identidad | Resiliencia |
| --- | --- | --- | --- | --- | --- |
| `gateway` | Cada servicio | Las de la [tabla de rutas](#rutas-del-gateway) | Toda petición externa | Token del usuario, sin cambios | Tiempo de espera por ruta; sin reintentos |
| `clinicalrecord` | `scheduling` | `GET /api/v1/appointments/{id}` | Al registrar una atención, para confirmar que la hora está `ARRIVED` y es del mismo profesional y sede | Token del usuario propagado; `scheduling` autoriza (`SELF`) y audita | 500 ms de conexión, 2 s de respuesta, 2 reintentos con *jitter*, *circuit breaker* ([ADR-0011](../adr/0011-consistencia-outbox-y-proyecciones.md)) |
| Cada servicio | Keycloak | JWKS del realm | Al arrancar y al rotar claves | — | Caché de JWKS |
| Cada servicio | Schema Registry | API de sujetos | Al arrancar (resolver ids de esquema) | Credencial del servicio | Sin registro no está *ready* |

No hay más llamadas síncronas entre servicios. Una nueva se propone con su justificación y su política de resiliencia antes de implementarse.

## Rutas del gateway

| Ruta pública | Servicio | Notas |
| --- | --- | --- |
| `/api/v1/me`, `/api/v1/users/**`, `/api/v1/role-grants/**` | `identity` | |
| `/api/v1/patients/{patientId}/clinical-record/**` y `/api/v1/patients/{patientId}/encounters/**` | `clinicalrecord` | Se evalúa antes que la fila siguiente |
| `/api/v1/patients`, `/api/v1/patients/search` y `/api/v1/patients/{patientId}` (sin más segmentos) | `identity` | La búsqueda por RUN va en el cuerpo |
| `/api/v1/practitioners/**`, `/api/v1/sites/**`, `/api/v1/specialties/**` | `identity` | |
| `/api/v1/availability/**`, `/api/v1/appointments/**` | `scheduling` | |
| `/api/v1/audit-events/**` | `audit` | |
| `/fhir/r5/metadata`, `/fhir/r5/.well-known/smart-configuration` | `gateway` | Contrato estático de `contracts/fhir/`; públicos |
| `/fhir/r5/{Patient,Practitioner,PractitionerRole,Location,Organization}/**` | `identity` | |
| `/fhir/r5/{Schedule,Slot,Appointment}/**` | `scheduling` | |
| `/fhir/r5/{Encounter,Condition,Observation,MedicationRequest,AllergyIntolerance,CarePlan,Consent,Provenance}/**` | `clinicalrecord` | |
| `/fhir/r5/AuditEvent/**` | `audit` | |
| `/swagger-ui/**` y `/api-docs/<servicio>` | `gateway` → cada servicio | Solo con el perfil `local` |
| Cualquier otra | — | 404 |

## Estructura interna de un servicio

Paquete raíz `cl.vitacore.<servicio>` (`group = "cl.vitacore"`, pendiente de confirmar). Las reglas de ArchUnit están en [ADR-0009](../adr/0009-microservicios-y-fronteras.md).

```text
cl.vitacore.scheduling
├── SchedulingApplication
├── domain        # agregados, reglas y política de acceso del servicio (sin Spring Web, JPA, Kafka ni HAPI)
├── application   # casos de uso @Transactional; usan AuditRecorder y el outbox
├── web           # controladores /api/v1, DTO (record) y anotaciones OpenAPI
├── fhir          # IResourceProvider de sus recursos R5
├── messaging     # mapeo de eventos, consumidores, proyecciones e inbox
├── persistence   # entidades JPA, repositorios y conversores de campos cifrados
└── config        # configuración de Spring
```

## Librerías compartidas (`libs/`)

Solo técnicas; ninguna contiene tipos ni reglas de dominio.

| Librería | Contenido | La usan |
| --- | --- | --- |
| `platform-core` | Errores `problem+json` con códigos estables, `X-Request-Id`, convenciones de logs y métricas | Todos |
| `platform-security` | *Resource server* JWT, exigencia de `acr`, `ActorContext`, `AccessPolicy` (interfaz), consumidor y tablas de la proyección de acceso y límite de frescura | `identity`, `scheduling`, `clinicalrecord`, `audit` |
| `platform-crypto` | `FieldCipher`, `BlindIndexer`, carga de juegos de claves y guarda de `prod` (Tink) | `identity`, `scheduling`, `clinicalrecord`, `audit` |
| `platform-messaging` | Outbox, relay con *advisory lock*, inbox, aplicación de proyecciones por versión, configuración de productores, consumidores y `.dlt` | `identity`, `scheduling`, `clinicalrecord`, `audit` |
| `platform-audit` | `AuditRecorder` que escribe en `audit_outbox`, `AuditEntry` y la tarea del punto de control de la fuente | `identity`, `scheduling`, `clinicalrecord` |
| `platform-fhir` | Arranque de `RestfulServer`, cadena de validación y `OperationOutcome` con códigos | `identity`, `scheduling`, `clinicalrecord`, `audit` |
| `event-schemas` | Clases Java generadas desde `contracts/avro/` y pruebas de compatibilidad y lista blanca | Todos los que publican o consumen |
| `platform-test` | Contenedores de prueba (PostgreSQL, Keycloak, Kafka y Schema Registry), tokens de prueba y reglas ArchUnit comunes | Pruebas de todos |
