# Catálogo de eventos (Kafka)

> Estado: **borrador técnico**, aprobado el 2026-12-21. Decisiones: [ADR-0010](../adr/0010-mensajeria-con-kafka-y-eventos.md) (Kafka, Avro y registro), [ADR-0011](../adr/0011-consistencia-outbox-y-proyecciones.md) (outbox, inbox y proyecciones) y [ADR-0012](../adr/0012-auditoria-fail-closed-distribuida.md) (auditoría). Este documento es la vista legible; los contratos son los `.avsc` de `contracts/avro/` y los documentos AsyncAPI de `contracts/asyncapi/` ([documentación del código](documentacion-codigo.md#eventos-asyncapi-y-avro)).

## Convenciones

- **Nombre del topic:** `vitacore.<servicio-dueño>.<entidad>.v<N>`. Su `.dlt` es `<topic>.dlt`.
- **Nombre del evento:** en inglés, en pasado y con el término del [glosario](../../GLOSSARY.md) (`AppointmentBooked` = HoraReservada). Espacio de nombres Avro: `cl.vitacore.events.<servicio-dueño>`.
- **Metadatos:** todo evento empieza con el campo `metadata` (tipo común `cl.vitacore.events.common.EventMetadata`): `eventId` (UUIDv7), `occurredAt` (UTC, microsegundos), `producer` (enum del servicio) y `correlationId` (el `X-Request-Id` de la petición que lo originó; vacío si lo originó un proceso programado). Por eso es `string` y no `uuid`: es la única excepción aprobada de la lista blanca en los metadatos (2026-12-23).
- **Cabeceras Kafka:** `traceparent` (W3C) y `vc_event_type` (nombre completo del registro). Nunca datos del negocio en las cabeceras.
- **Tipos:** UUID como `string` con tipo lógico `uuid`; instantes como `long` con `timestamp-micros`; días como `int` con `date`; códigos como `enum` con un símbolo por defecto `UNKNOWN`, para que añadir un símbolo sea compatible.
- **Estado completo en los topics compactados:** cada evento lleva el estado actual de la entidad y su `aggregateVersion`. Un consumidor aplica el evento solo si la versión es mayor que la que tiene.
- **Claves** en texto (`StringSerializer`). Algunas contienen el UUID del paciente: igual que el resto del evento, nunca van a logs, métricas ni trazas.

## Topics

| Topic | Dueño (publica) | Tipo | Particiones | Retención | Clave | Eventos | Consumidores |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `vitacore.identity.access.v1` | `identity` | Compactado | 1 (orden total y un solo latido) | Compactación (`min.compaction.lag.ms` = 1 h) | `user:<uuid>`, `grant:<uuid>` o `heartbeat` | `UserAccountChanged`, `RoleGranted`, `RoleRevoked`, `AccessHeartbeat` | `scheduling`, `clinicalrecord`, `audit` |
| `vitacore.identity.directory.v1` | `identity` | Compactado | 1 | Compactación | `site:<uuid>`, `specialty:<uuid>`, `practitioner:<uuid>` o `practitioner-role:<uuid>` | `SiteChanged`, `SpecialtyChanged`, `PractitionerChanged`, `PractitionerRoleChanged` | `scheduling`, `clinicalrecord` |
| `vitacore.identity.patient.v1` | `identity` | Compactado | 3 | Compactación | `patientId` | `PatientChanged` | `scheduling`, `clinicalrecord` |
| `vitacore.scheduling.appointment.v1` | `scheduling` | Compactado | 6 | Compactación | `appointmentId` | `AppointmentBooked`, `AppointmentRescheduled`, `AppointmentCancelled`, `AppointmentStatusChanged`, `AppointmentFulfillmentRejected` | `clinicalrecord`, `identity` |
| `vitacore.scheduling.reminder.v1` | `scheduling` | Por tiempo | 3 | 7 días | `appointmentId` | `ReminderScheduled`, `ReminderCancelled`, `ReminderDue` (fase 4) | Ninguno en el MVP |
| `vitacore.clinicalrecord.encounter.v1` | `clinicalrecord` | Por tiempo | 6 | 7 días | `encounterId` | `EncounterRegistered` | `scheduling` |
| `vitacore.clinicalrecord.care-relationship.v1` | `clinicalrecord` | Compactado | 6 | Compactación | `<practitionerId>:<patientId>` | `CareRelationshipChanged` | `identity` |
| `vitacore.audit.access-event.v1` | `audit` (lo publican `identity`, `scheduling` y `clinicalrecord`) | Por tiempo | 6 | 30 días | `eventId` | `AccessAudited` | `audit` |
| `vitacore.audit.source-checkpoint.v1` | `audit` (lo publican `identity`, `scheduling` y `clinicalrecord`) | Por tiempo | 1 | 90 días | Nombre del servicio | `AuditSourceCheckpoint` | `audit` |

- En local: un broker, factor de replicación 1. En producción: factor 3 y `min.insync.replicas = 2`.
- Cada `.dlt` tiene las mismas particiones que su topic y 30 días de retención.
- En la operación normal, los topics compactados no reciben lápidas (*tombstones*): las entidades no se borran, cambian de estado. La única excepción es la supresión de los datos de un titular o el borrado de una ficha al vencer su plazo de conservación; ese procedimiento está pendiente ([datos sensibles](datos-sensibles.md#eventos-y-kafka), [pendientes](../pending.md)).
- El orden solo importa por clave. Entre topics distintos no hay orden; por eso cada evento de estado es autosuficiente.

## Eventos

Solo los campos listados. «?» marca un campo opcional (unión con `null`, por defecto `null`).

### Acceso (`vitacore.identity.access.v1`)

| Evento | Glosario | Campos (además de `metadata`) |
| --- | --- | --- |
| `UserAccountChanged` | Alta o cambio de usuario o de perfil base | `userId`, `aggregateVersion`, `baseProfile`, `status` (`ACTIVE`, `DISABLED`), `patientId?`, `practitionerId?` |
| `RoleGranted` | Otorgamiento de rol (RolAsignado) | `grantId`, `aggregateVersion`, `userId`, `role`, `origin` (`BASE`, `ADDITIONAL`), `scopeType` (`GLOBAL`, `SITE`), `siteId?`, `validFrom`, `validUntil?`, `status` (`ACTIVE`), `revokedAt?` |
| `RoleRevoked` | Revocación | Los mismos campos que `RoleGranted`, con `status = REVOKED` y `revokedAt` |
| `AccessHeartbeat` | Latido de frescura | `sequence` |

Nunca viajan el motivo del otorgamiento ni de la revocación (texto libre cifrado) ni quién otorgó.

### Directorio (`vitacore.identity.directory.v1`)

| Evento | Campos |
| --- | --- |
| `SiteChanged` | `siteId`, `aggregateVersion`, `code`, `timeZone`, `status` |
| `SpecialtyChanged` | `specialtyId`, `aggregateVersion`, `code`, `status` |
| `PractitionerChanged` | `practitionerId`, `aggregateVersion`, `userAccountId`, `status` |
| `PractitionerRoleChanged` | `practitionerRoleId`, `aggregateVersion`, `practitionerId`, `siteId`, `specialtyId`, `activeFrom`, `activeUntil?` |

Sin RUN ni nombres: los consumidores referencian por id. El nombre visible del profesional se obtiene de `identity`.

### Pacientes (`vitacore.identity.patient.v1`)

| Evento | Campos |
| --- | --- |
| `PatientChanged` | `patientId`, `aggregateVersion`, `active` (booleano) |

Por minimización, no se publica el motivo de la inactividad (por ejemplo, fallecimiento).

### Horas (`vitacore.scheduling.appointment.v1`)

Todos llevan `state` (tipo `AppointmentState`): `appointmentId`, `aggregateVersion`, `patientId`, `practitionerId`, `siteId`, `periodStart`, `periodEnd` y `status`.

| Evento | Glosario | Campos adicionales |
| --- | --- | --- |
| `AppointmentBooked` | Reserva (HoraReservada) | — |
| `AppointmentRescheduled` | Reprogramación (HoraReprogramada) | `previousPeriodStart`, `previousPeriodEnd` |
| `AppointmentCancelled` | Cancelación (HoraCancelada) | `cancellationReason` (código de catálogo) |
| `AppointmentStatusChanged` | Llegada, inasistencia, completada o anulada por error | `previousStatus` |
| `AppointmentFulfillmentRejected` | La saga no pudo completar la hora | `encounterId`, `rejectionCode` |

Nunca viajan el motivo escrito por el paciente ni la especialidad (sensible por inferencia).

### Recordatorios (`vitacore.scheduling.reminder.v1`, fase 4)

| Evento | Glosario | Campos |
| --- | --- | --- |
| `ReminderScheduled` | Recordatorio programado (RecordatorioProgramado) | `reminderId`, `appointmentId`, `dueAt` |
| `ReminderCancelled` | Recordatorio anulado (al cancelar o reprogramar la hora) | `reminderId`, `appointmentId` |
| `ReminderDue` | Recordatorio por enviar | `reminderId`, `appointmentId`, `patientId`, `appointmentStart`, `siteId` |

El contacto del paciente no viaja: quien envíe el recordatorio lo pedirá a `identity` con su identidad de servicio, autorizado y auditado.

### Ficha (`vitacore.clinicalrecord.*`)

| Evento | Glosario | Campos |
| --- | --- | --- |
| `EncounterRegistered` | Atención registrada (AtencionRegistrada) | `encounterId`, `appointmentId`, `patientId`, `practitionerId`, `siteId`, `registeredAt` |
| `CareRelationshipChanged` | Relación tratante | `practitionerId`, `patientId`, `aggregateVersion`, `activePeriods` (lista de `{start, end}`) |

Nunca viaja contenido de la ficha (motivo, diagnósticos, indicaciones, recetas, observaciones ni consentimientos).

### Auditoría (`vitacore.audit.*`)

| Evento | Glosario | Campos |
| --- | --- | --- |
| `AccessAudited` | Evento de auditoría (AccesoAuditado) | `sourceService`, `action`, `outcome`, `reasonCode`, `purposeOfUse`, `actorUserId?`, `actorRoles`, `clientId?`, `sourceIp?`, `resourceType`, `resourceId?`, `patientId?`, `siteId?`, `queryParamNames`, `requestId` |
| `AuditSourceCheckpoint` | Punto de control de la fuente | `sourceService`, `day`, `eventCount`, `eventIdsDigest` (SHA-256 de los `eventId` del día, ordenados) |

`queryParamNames` lleva solo nombres de parámetros, nunca sus valores.

## Campos permitidos

Los únicos campos `string` que no son UUID son: `code` (sede y especialidad), `timeZone`, `reasonCode`, `clientId`, `sourceIp`, `resourceType` y `queryParamNames`. Todos son códigos o datos técnicos. La prueba de lista blanca de `libs/event-schemas` falla si un esquema declara otro campo `string` libre, y la revisión de `seguridad` aprueba cada ampliación de esta lista ([datos sensibles](datos-sensibles.md#eventos-y-kafka)).

## Ejemplo de esquema

`contracts/avro/clinicalrecord/EncounterRegistered.avsc` (ilustrativo; los tipos comunes se declaran una vez en `contracts/avro/common/` y se referencian por nombre):

```json
{
  "type": "record",
  "name": "EncounterRegistered",
  "namespace": "cl.vitacore.events.clinicalrecord",
  "doc": "Una atención quedó registrada en la ficha clínica. No lleva contenido clínico.",
  "fields": [
    { "name": "metadata", "type": "cl.vitacore.events.common.EventMetadata",
      "doc": "Id, instante, productor y correlación del evento." },
    { "name": "encounterId", "type": { "type": "string", "logicalType": "uuid" },
      "doc": "Id sustituto de la atención." },
    { "name": "appointmentId", "type": { "type": "string", "logicalType": "uuid" },
      "doc": "Hora que originó la atención." },
    { "name": "patientId", "type": { "type": "string", "logicalType": "uuid" },
      "doc": "Id sustituto (seudónimo) del paciente." },
    { "name": "practitionerId", "type": { "type": "string", "logicalType": "uuid" },
      "doc": "Profesional que registró la atención." },
    { "name": "siteId", "type": { "type": "string", "logicalType": "uuid" },
      "doc": "Sede donde ocurrió la atención." },
    { "name": "registeredAt", "type": { "type": "long", "logicalType": "timestamp-micros" },
      "doc": "Instante del registro, en UTC." }
  ]
}
```

En la versión 2, un campo nuevo solo se admite con valor por defecto (por ejemplo, `{"name": "channel", "type": ["null", "string"], "default": null}`), porque la compatibilidad es `FULL_TRANSITIVE`.

## Cómo se añade o cambia un evento

1. Se escribe o modifica el `.avsc` en `event-schemas/src/main/avro/<servicio-dueño>/` de `vitacore-platform`, con `doc` en el registro y en cada campo; cada versión, incluida la primera, se copia a `history/<Evento>.v<N>.avsc` en la misma carpeta.
2. `./gradlew :libs:event-schemas:test` comprueba la compatibilidad con todas las versiones anteriores y la lista blanca de campos.
3. Se actualiza el documento AsyncAPI del productor y de cada consumidor, y este catálogo.
4. Revisión de `seguridad` si cambia qué datos viajan.
5. En staging y producción, la CI registra el esquema antes de desplegar el productor.
6. Si el cambio es incompatible: topic nuevo `.v<N+1>`, publicación doble durante la migración y retiro anunciado del anterior ([ADR-0010](../adr/0010-mensajeria-con-kafka-y-eventos.md)).
