# Modelo de datos (ejemplo ilustrativo)

> Estado: **borrador técnico**, aprobado el 2026-12-21. Es un **ejemplo para fijar las decisiones** (una base por servicio, claves, restricciones, cifrado, outbox, proyecciones e inmutabilidad). Las migraciones Flyway reales las escribe `dba` en cada servicio (tarea F1-05 del [plan](fase-1-plan.md)), y puede ajustar nombres y tipos sin cambiar estas reglas. El cifrado se explica en [datos sensibles](datos-sensibles.md); los eventos, en el [catálogo de eventos](eventos.md).

## Reglas del modelo

- PostgreSQL 18. **Una base por servicio** (`identity`, `scheduling`, `clinicalrecord` y `audit`), más la de Keycloak. Cada base tiene sus propios roles; ningún rol de un servicio puede conectarse a la base de otro (`CONNECT` revocado a `PUBLIC`).
- En cada base hay tres tipos de esquema:
  - el **esquema de dominio**, con el nombre del servicio (`identity`, `scheduling`, `clinicalrecord` o `audit`): datos de los que el servicio es dueño;
  - **`messaging`**: outbox de eventos, outbox de auditoría e inbox ([ADR-0011](../adr/0011-consistencia-outbox-y-proyecciones.md), [ADR-0012](../adr/0012-auditoria-fail-closed-distribuida.md));
  - **`projection`**: réplicas de solo lectura de datos de otros servicios, construidas desde Kafka. Se pueden vaciar y reconstruir; **nunca hay claves foráneas hacia ellas**.
- **No hay claves foráneas entre servicios**: se referencia por UUID y la existencia se valida con una proyección o con el dueño ([tabla de abajo](#referencias-entre-servicios)). Dentro de un esquema de dominio sí hay claves foráneas.
- Claves primarias UUID generadas en la aplicación (v7, ordenables por tiempo). La auditoría y los outbox usan `bigint` de identidad.
- Tiempos en `timestamptz`. Los intervalos son `tstzrange` semiabiertos `[inicio, fin)`. La zona de cada sede se guarda aparte (`America/Santiago` por defecto) para mostrar las horas locales.
- Columnas cifradas: `bytea` con sufijo `_enc`. Índices ciegos: `bytea` con sufijo `_bidx`.
- Bloqueo optimista con la columna `version` en los agregados que se editan; esa versión viaja en los eventos como `aggregateVersion`.
- Roles por servicio: `<servicio>_migrator` (dueño de la base y de los esquemas; lo usa solo Flyway) y `<servicio>_app` (ejecución, **sin `DELETE` en ninguna tabla de dominio ni de auditoría**). Además, `identity_rekey` y `clinicalrecord_rekey` (recifrado) y `clinicalrecord_retention` (eliminación al vencer el plazo de conservación), que solo actúan en procesos aprobados.

## Bases y esquemas

| Base | Servicio | Esquemas | Proyecciones que mantiene |
| --- | --- | --- | --- |
| `identity` | `identity` | `identity`, `messaging`, `projection` | Relación tratante y horas (solo para el alcance `LOOKUP`) |
| `scheduling` | `scheduling` | `scheduling`, `messaging`, `projection` | Acceso, directorio y estado del paciente |
| `clinicalrecord` | `clinicalrecord` | `clinicalrecord`, `messaging`, `projection` | Acceso, directorio, estado del paciente y horas |
| `audit` | `audit` | `audit`, `projection` | Acceso |
| `keycloak` | Keycloak | Los suyos | — |

En local, las cinco bases están en un mismo servidor PostgreSQL. En producción, `clinicalrecord` y `audit` van en instancias propias ([despliegue](uml.md#despliegue)).

## Referencias entre servicios

Lo que en una sola base sería una clave foránea y ahora no puede serlo:

| Columna | Dato del dueño | Cómo se valida |
| --- | --- | --- |
| `scheduling.availability.practitioner_id`, `site_id`, `specialty_id` | Profesional, sede y especialidad (`identity`) | Proyección de directorio: el profesional tiene un rol vigente en esa sede y especialidad |
| `scheduling.appointment.patient_id` | Paciente (`identity`) | Proyección del estado del paciente: existe y está activo |
| `scheduling.appointment.booked_by`, `appointment_change.changed_by` | Usuario (`identity`) | Es el actor del token; no se valida contra otra tabla |
| `clinicalrecord.clinical_record.patient_id` | Paciente (`identity`) | Proyección del estado del paciente |
| `clinicalrecord.encounter.appointment_id` | Hora (`scheduling`) | Llamada síncrona a `scheduling` al registrar la atención |
| `clinicalrecord.encounter.practitioner_id`, `site_id` | Profesional y sede (`identity`) | La hora confirmada y la proyección de directorio |
| `identity.projection.care_relationship` | Relación tratante (`clinicalrecord`) | Versión del evento |
| `audit.audit_event.actor_user_id`, `patient_id`, `resource_id`, `site_id` | Todos | No se valida: la auditoría registra lo ocurrido aunque el recurso no exista o haya cambiado |

## Diagrama entidad-relación del dominio

Las líneas punteadas son referencias por UUID entre servicios, sin clave foránea.

```mermaid
erDiagram
    identity_user_account ||--o| identity_patient : "es"
    identity_user_account ||--o| identity_practitioner : "es"
    identity_user_account ||--o{ identity_role_grant : "recibe"
    identity_site ||--o{ identity_role_grant : "alcance"
    identity_practitioner ||--o{ identity_practitioner_role : "atiende como"
    identity_site ||--o{ identity_practitioner_role : "en"
    identity_specialty ||--o{ identity_practitioner_role : "de"

    scheduling_availability ||--o{ scheduling_appointment : "contiene"
    scheduling_appointment ||--o{ scheduling_appointment_change : "historial"
    identity_practitioner ||..o{ scheduling_availability : "ref por id"
    identity_patient ||..o{ scheduling_appointment : "ref por id"

    clinicalrecord_clinical_record ||--o{ clinicalrecord_encounter : "registra"
    clinicalrecord_clinical_record ||--o{ clinicalrecord_clinical_entry : "contiene"
    clinicalrecord_encounter ||--o{ clinicalrecord_clinical_entry : "origina"
    clinicalrecord_clinical_entry |o--o| clinicalrecord_clinical_entry : "reemplaza"
    clinicalrecord_clinical_record ||--o{ clinicalrecord_consent : "guarda"
    identity_patient ||..o| clinicalrecord_clinical_record : "ref por id"
    scheduling_appointment |o..o| clinicalrecord_encounter : "ref por id"
    identity_practitioner ||..o{ clinicalrecord_care_relationship : "ref por id"

    identity_patient ||..o{ audit_audit_event : "ref por id"
    identity_user_account ||..o{ audit_audit_event : "actor"

    identity_user_account {
        uuid id PK
        text keycloak_subject UK
        text base_profile
        text status
    }
    identity_patient {
        uuid id PK
        uuid user_account_id FK "nullable"
        bytea run_enc
        bytea run_bidx UK
        bytea names_enc
        text status
    }
    identity_practitioner {
        uuid id PK
        uuid user_account_id FK
        bytea run_bidx UK
        text display_name
    }
    identity_site {
        uuid id PK
        text code UK
        text time_zone
    }
    identity_specialty {
        uuid id PK
        text code UK
    }
    identity_practitioner_role {
        uuid id PK
        uuid practitioner_id FK
        uuid site_id FK
        uuid specialty_id FK
        tstzrange active_period
    }
    identity_role_grant {
        uuid id PK
        uuid user_account_id FK
        text role
        text scope_type
        uuid site_id FK
        tstzrange validity
        timestamptz revoked_at
        bigint version
    }
    scheduling_availability {
        uuid id PK
        uuid practitioner_id
        uuid site_id
        tstzrange period
        text status
    }
    scheduling_appointment {
        uuid id PK
        uuid patient_id
        uuid practitioner_id
        uuid availability_id FK
        tstzrange period "EXCLUDE por profesional"
        text status
        bigint version
    }
    scheduling_appointment_change {
        bigint id PK
        uuid appointment_id FK
        text change_type
    }
    clinicalrecord_clinical_record {
        uuid id PK
        uuid patient_id UK
        timestamptz retain_until
    }
    clinicalrecord_encounter {
        uuid id PK
        uuid clinical_record_id FK
        uuid appointment_id UK
        uuid practitioner_id
        bytea payload_enc
    }
    clinicalrecord_clinical_entry {
        uuid id PK
        uuid clinical_record_id FK
        uuid encounter_id FK
        text entry_type
        uuid supersedes_id FK
        bytea payload_enc
    }
    clinicalrecord_consent {
        uuid id PK
        uuid clinical_record_id FK
        bytea payload_enc
    }
    clinicalrecord_care_relationship {
        uuid practitioner_id PK
        uuid patient_id PK
        tstzmultirange active_periods
        bigint version
    }
    audit_audit_event {
        bigint id PK
        timestamptz occurred_at PK "particion"
        uuid event_id
        text source_service
        uuid patient_id
        text outcome
        bytea row_hmac
    }
```

## Tablas comunes de mensajería y proyecciones

```mermaid
erDiagram
    messaging_outbox_event {
        bigint id PK
        uuid event_id UK
        text topic
        text message_key
        bytea payload "formato del registro"
        timestamptz published_at
    }
    messaging_audit_outbox {
        bigint id PK
        timestamptz occurred_at PK "particion"
        uuid event_id
        bytea payload "AccessAudited"
        timestamptz published_at "unico cambio admitido"
    }
    messaging_inbox_message {
        text consumer PK
        uuid event_id PK
        timestamptz processed_at
    }
    projection_access_user_account {
        uuid user_id PK
        text base_profile
        uuid patient_id
        uuid practitioner_id
        bigint source_version
    }
    projection_access_role_grant {
        uuid grant_id PK
        uuid user_id
        text role
        tstzrange validity
        timestamptz revoked_at
        bigint source_version
    }
    projection_watermark {
        text source_topic PK
        timestamptz last_heartbeat_at
    }
```

| Tabla | Bases | Escribe | Regla |
| --- | --- | --- | --- |
| `messaging.outbox_event` | `identity`, `scheduling`, `clinicalrecord` | El caso de uso (misma transacción) y el relay (`published_at`) | El relay la lee en orden de `id`; las filas publicadas se borran a los 7 días |
| `messaging.audit_outbox` | `identity`, `scheduling`, `clinicalrecord` | `AuditRecorder` (misma transacción que el acceso) y el relay (`published_at`) | Particionada por mes en `occurred_at`; un trigger solo admite cambiar `published_at`; sin `DELETE`; las particiones se eliminan con el rol migrador tras 90 días y conciliación |
| `messaging.inbox_message` | `identity`, `scheduling`, `clinicalrecord` | Manejadores con efectos | Clave `(consumer, event_id)`; se borra a los 30 días |
| `projection.access_*` y `projection.watermark` | `scheduling`, `clinicalrecord`, `audit` | Consumidor de `vitacore.identity.access.v1` | Upsert solo si `source_version` es mayor; latido en `watermark` |
| `projection.directory_*` y `projection.patient_status` | `scheduling`, `clinicalrecord` | Consumidores de `vitacore.identity.directory.v1` y `vitacore.identity.patient.v1` | Igual |
| `projection.appointment` | `clinicalrecord`, `identity` | Consumidor de `vitacore.scheduling.appointment.v1` | Igual |
| `projection.care_relationship` | `identity` | Consumidor de `vitacore.clinicalrecord.care-relationship.v1` | Igual |

## Agenda: choque de horario y disponibilidad

- **Choque del profesional**: `EXCLUDE USING gist (practitioner_id WITH =, period WITH &&)` sobre las horas en estado activo (`BOOKED`, `ARRIVED`, `FULFILLED`). Si dos reservas o reprogramaciones simultáneas se superponen, una falla con `SQLSTATE 23P01`, que se traduce a 409 `APPOINTMENT_SLOT_TAKEN`. La comprobación previa del servicio es solo para dar un buen mensaje; la garantía la da la restricción ([estándares](../../CODING_STANDARDS.md)).
- **Dentro de la disponibilidad**: el servicio bloquea la disponibilidad con `SELECT … FOR SHARE` y comprueba que esté `OPEN`, que `period @> hora.period` y que el inicio esté alineado con `slot_minutes`, en la misma transacción que el `INSERT` o el `UPDATE` de la hora. El bloqueo impide cerrar la disponibilidad a la vez.
- **Disponibilidades del mismo profesional**: tampoco se superponen, aunque sean en sedes distintas (`EXCLUDE` análogo).
- **Choque del paciente** (dos horas suyas superpuestas con profesionales distintos): está pendiente de ✅requisitos. Si se aprueba, se añade la restricción comentada en el DDL.
- **Reprogramar** cambia el `period` de la misma hora (mismo id y `version + 1`) y deja una fila en `appointment_change`. La restricción `EXCLUDE` se vuelve a evaluar.
- Los bloques libres (`Slot` en FHIR) no se guardan: se calculan como la disponibilidad menos las horas activas.
- Todo esto ocurre dentro de la base `scheduling`: el choque de horario no depende de ningún otro servicio.

## Ficha clínica: autenticidad, conservación y relación tratante

- Las entradas no se borran ni se sobrescriben. Para corregir una entrada, se crea otra con `supersedes_id` y la original pasa a `AMENDED`, o la entrada se marca `ENTERED_IN_ERROR`. Un trigger impide cambiar el contenido, el autor y las fechas. Así se cumple el requisito de «autenticidad de su contenido y de los cambios efectuados» (Ley 20.584, art. 12).
- Una atención es editable por su autor mientras está `IN_PROGRESS`. Al completarla queda inmutable, salvo marcarla como `ENTERED_IN_ERROR`.
- El recifrado por rotación de claves es la única excepción al trigger: lo ejecuta el rol `clinicalrecord_rekey` y no puede cambiar el estado.
- `retain_until` = última entrada + 15 años (Decreto 41, art. 11). La eliminación al vencer el plazo la hace un proceso con el rol `clinicalrecord_retention`, que requiere aprobación y no se implementa en el MVP.
- **Relación tratante** (`clinicalrecord.care_relationship`): una fila por profesional y paciente con sus periodos vigentes (`tstzmultirange`), calculados con la [regla propuesta](permisos.md#condiciones-de-alcance) desde las atenciones propias y la proyección de horas. Se recalcula al llegar un evento de hora y al registrar una atención, y se publica con su `version`.

## Auditoría

- `audit.audit_event` está particionada por mes en **`occurred_at`**, para que la restricción única `(event_id, occurred_at)` detecte un reenvío aunque llegue otro día ([ADR-0012](../adr/0012-auditoria-fail-closed-distribuida.md)). La ingesta usa `INSERT … ON CONFLICT DO NOTHING`.
- Las particiones de `audit.audit_event` y `messaging.audit_outbox` se crean por adelantado (la migración inicial crea 24 meses desde 2026-12; los ejemplos de DDL muestran solo una, y un proceso programado mantiene el horizonte). Una partición por defecto recibe lo que no tenga partición; si recibe filas, se alerta y `dba` las mueve antes de crear la partición de ese rango.
- `audit_app` solo tiene `INSERT` y `SELECT` en `audit_event` y `audit_checkpoint`. Además, los triggers rechazan `UPDATE`, `DELETE` y `TRUNCATE`. La barrera principal son los privilegios.
- `row_hmac` = HMAC-SHA256 de la serialización canónica de la fila. `audit_checkpoint` guarda un resumen diario (por `recorded_at`) encadenado al del día anterior.
- `audit.source_checkpoint` guarda los puntos de control que publica cada servicio y el resultado de la conciliación (`PENDING`, `MATCHED` o `MISMATCH`). Es la única tabla de `audit` que admite `UPDATE`.

## Respaldos y restauración con varias bases

Cada base se respalda por separado (PITR). Restaurar una sola base a un punto anterior deja las proyecciones de otros servicios por delante de ella. El procedimiento (a cargo de `devops` y `dba`, pendiente de escribir) es: restaurar, republicar el estado del servicio restaurado desde sus tablas (un evento por entidad en los topics compactados) y dejar que los consumidores apliquen por versión. Las versiones de los agregados nunca retroceden, así que un evento viejo no pisa uno nuevo.

## DDL de ejemplo

**Ejemplo ilustrativo; no es una migración.** `dba` lo reescribe como `V<n>__*.sql` en `services/<servicio>/src/main/resources/db/migration`. Los bloques comunes se aplican en cada base indicada; `${app_role}` es un *placeholder* de Flyway que se reemplaza por el rol de ejecución del servicio (`scheduling_app`, …). Las migraciones corren con el rol `<servicio>_migrator`, que queda como dueño de los objetos.

### Clúster: roles y bases

```sql
-- En local lo ejecuta el script de inicio de PostgreSQL con las contraseñas del entorno (aquí se omiten).
CREATE ROLE identity_migrator        LOGIN;
CREATE ROLE identity_app             LOGIN;
CREATE ROLE identity_rekey           LOGIN;
CREATE ROLE scheduling_migrator      LOGIN;
CREATE ROLE scheduling_app           LOGIN;
CREATE ROLE clinicalrecord_migrator  LOGIN;
CREATE ROLE clinicalrecord_app       LOGIN;
CREATE ROLE clinicalrecord_rekey     LOGIN;
CREATE ROLE clinicalrecord_retention LOGIN;
CREATE ROLE audit_migrator           LOGIN;
CREATE ROLE audit_app                LOGIN;

CREATE DATABASE identity       OWNER identity_migrator;
CREATE DATABASE scheduling     OWNER scheduling_migrator;
CREATE DATABASE clinicalrecord OWNER clinicalrecord_migrator;
CREATE DATABASE audit          OWNER audit_migrator;

-- Nadie se conecta a una base que no es la suya.
REVOKE ALL ON DATABASE identity, scheduling, clinicalrecord, audit FROM PUBLIC;
GRANT CONNECT ON DATABASE identity       TO identity_app, identity_rekey;
GRANT CONNECT ON DATABASE scheduling     TO scheduling_app;
GRANT CONNECT ON DATABASE clinicalrecord TO clinicalrecord_app, clinicalrecord_rekey, clinicalrecord_retention;
GRANT CONNECT ON DATABASE audit          TO audit_app;
```

### Común A: mensajería (bases `identity`, `scheduling` y `clinicalrecord`)

```sql
CREATE SCHEMA messaging;

CREATE TABLE messaging.outbox_event (
    id           bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id     uuid        NOT NULL UNIQUE,
    topic        text        NOT NULL,
    message_key  text        NOT NULL,
    event_type   text        NOT NULL,              -- nombre completo del registro Avro
    payload      bytea       NOT NULL,              -- byte mágico, id de esquema y Avro binario
    trace_parent text,                              -- cabecera W3C de la petición que lo originó
    occurred_at  timestamptz NOT NULL,
    created_at   timestamptz NOT NULL DEFAULT clock_timestamp(),
    published_at timestamptz,
    attempts     integer     NOT NULL DEFAULT 0,
    last_error   text                               -- solo un código estable, nunca el mensaje del broker
);
CREATE INDEX outbox_event_pending_idx ON messaging.outbox_event (id) WHERE published_at IS NULL;

CREATE TABLE messaging.audit_outbox (
    id           bigint      GENERATED ALWAYS AS IDENTITY,
    event_id     uuid        NOT NULL,
    occurred_at  timestamptz NOT NULL,
    payload      bytea       NOT NULL,              -- AccessAudited en el formato del registro
    trace_parent text,
    created_at   timestamptz NOT NULL DEFAULT clock_timestamp(),
    published_at timestamptz,
    PRIMARY KEY (id, occurred_at)
) PARTITION BY RANGE (occurred_at);
CREATE TABLE messaging.audit_outbox_2027_01 PARTITION OF messaging.audit_outbox
    FOR VALUES FROM ('2027-01-01 00:00:00+00') TO ('2027-02-01 00:00:00+00');
CREATE TABLE messaging.audit_outbox_default PARTITION OF messaging.audit_outbox DEFAULT;
CREATE INDEX audit_outbox_pending_idx ON messaging.audit_outbox (id) WHERE published_at IS NULL;
CREATE INDEX audit_outbox_day_idx     ON messaging.audit_outbox (occurred_at, event_id);

-- Solo se puede cambiar published_at (publicar o reenviar). Nada se borra desde la aplicación.
CREATE FUNCTION messaging.guard_audit_outbox() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP <> 'UPDATE' THEN
        RAISE EXCEPTION 'audit outbox rows cannot be removed' USING ERRCODE = 'insufficient_privilege';
    END IF;
    IF (NEW.id, NEW.event_id, NEW.occurred_at, NEW.payload, NEW.trace_parent, NEW.created_at)
       IS DISTINCT FROM (OLD.id, OLD.event_id, OLD.occurred_at, OLD.payload, OLD.trace_parent, OLD.created_at) THEN
        RAISE EXCEPTION 'audit outbox rows are immutable' USING ERRCODE = 'insufficient_privilege';
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER audit_outbox_guard BEFORE UPDATE OR DELETE ON messaging.audit_outbox
    FOR EACH ROW EXECUTE FUNCTION messaging.guard_audit_outbox();
CREATE TRIGGER audit_outbox_no_truncate BEFORE TRUNCATE ON messaging.audit_outbox
    FOR EACH STATEMENT EXECUTE FUNCTION messaging.guard_audit_outbox();

CREATE TABLE messaging.inbox_message (
    consumer     text        NOT NULL,
    event_id     uuid        NOT NULL,
    processed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (consumer, event_id)
);
CREATE INDEX inbox_message_processed_idx ON messaging.inbox_message (processed_at);

GRANT USAGE ON SCHEMA messaging TO ${app_role};
GRANT SELECT, INSERT, DELETE ON messaging.outbox_event, messaging.inbox_message TO ${app_role};
GRANT UPDATE (published_at, attempts, last_error) ON messaging.outbox_event TO ${app_role};
GRANT SELECT, INSERT ON messaging.audit_outbox TO ${app_role};
GRANT UPDATE (published_at) ON messaging.audit_outbox TO ${app_role};
```

### Común B: proyección de acceso (bases `scheduling`, `clinicalrecord` y `audit`)

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;
CREATE SCHEMA projection;
ALTER DEFAULT PRIVILEGES IN SCHEMA projection GRANT SELECT, INSERT, UPDATE ON TABLES TO ${app_role};
GRANT USAGE ON SCHEMA projection TO ${app_role};

CREATE TABLE projection.access_user_account (
    user_id         uuid        PRIMARY KEY,
    base_profile    text        NOT NULL
        CHECK (base_profile IN ('PATIENT','PHYSICIAN','ADMINISTRATIVE','ADMINISTRATOR')),
    status          text        NOT NULL CHECK (status IN ('ACTIVE','DISABLED')),
    patient_id      uuid,
    practitioner_id uuid,
    source_version  bigint      NOT NULL,
    updated_at      timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE projection.access_role_grant (
    grant_id       uuid        PRIMARY KEY,
    user_id        uuid        NOT NULL,   -- sin clave foránea: es una réplica
    role           text        NOT NULL
        CHECK (role IN ('PATIENT','PHYSICIAN','ADMINISTRATIVE','SITE_MANAGER','ADMINISTRATOR','AUDITOR')),
    origin         text        NOT NULL CHECK (origin IN ('BASE','ADDITIONAL')),
    scope_type     text        NOT NULL CHECK (scope_type IN ('GLOBAL','SITE')),
    site_id        uuid,
    validity       tstzrange   NOT NULL,
    revoked_at     timestamptz,
    source_version bigint      NOT NULL,
    updated_at     timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX access_role_grant_active_idx ON projection.access_role_grant USING gist (user_id, validity)
    WHERE revoked_at IS NULL;

CREATE TABLE projection.watermark (
    source_topic      text        PRIMARY KEY,
    last_heartbeat_at timestamptz,
    last_event_at     timestamptz,
    updated_at        timestamptz NOT NULL DEFAULT clock_timestamp()
);

-- Aplicar un evento solo si es más nuevo (idempotente ante duplicados y desorden):
--   INSERT INTO projection.access_role_grant AS g (...) VALUES (...)
--   ON CONFLICT (grant_id) DO UPDATE SET ... WHERE g.source_version < EXCLUDED.source_version;
```

### Común C: directorio y estado del paciente (bases `scheduling` y `clinicalrecord`)

```sql
CREATE TABLE projection.directory_site (
    site_id        uuid        PRIMARY KEY,
    code           text        NOT NULL,
    time_zone      text        NOT NULL,
    status         text        NOT NULL CHECK (status IN ('ACTIVE','INACTIVE')),
    source_version bigint      NOT NULL,
    updated_at     timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE projection.directory_specialty (
    specialty_id   uuid        PRIMARY KEY,
    code           text        NOT NULL,
    status         text        NOT NULL CHECK (status IN ('ACTIVE','INACTIVE')),
    source_version bigint      NOT NULL,
    updated_at     timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE projection.directory_practitioner (
    practitioner_id uuid        PRIMARY KEY,
    user_account_id uuid        NOT NULL,
    status          text        NOT NULL CHECK (status IN ('ACTIVE','INACTIVE')),
    source_version  bigint      NOT NULL,
    updated_at      timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE projection.directory_practitioner_role (
    practitioner_role_id uuid        PRIMARY KEY,
    practitioner_id      uuid        NOT NULL,
    site_id              uuid        NOT NULL,
    specialty_id         uuid        NOT NULL,
    active_period        tstzrange   NOT NULL,
    source_version       bigint      NOT NULL,
    updated_at           timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX directory_practitioner_role_idx ON projection.directory_practitioner_role
    USING gist (practitioner_id, site_id, active_period);

CREATE TABLE projection.patient_status (
    patient_id     uuid        PRIMARY KEY,
    active         boolean     NOT NULL,
    source_version bigint      NOT NULL,
    updated_at     timestamptz NOT NULL DEFAULT clock_timestamp()
);
```

### Común D: proyección de horas (bases `identity` y `clinicalrecord`)

```sql
-- clinicalrecord: relación tratante y vínculo atención–hora. identity: alcance LOOKUP (hora en una sede del usuario).
CREATE TABLE projection.appointment (
    appointment_id  uuid        PRIMARY KEY,
    patient_id      uuid        NOT NULL,
    practitioner_id uuid        NOT NULL,
    site_id         uuid        NOT NULL,
    period          tstzrange   NOT NULL,
    status          text        NOT NULL
        CHECK (status IN ('BOOKED','ARRIVED','FULFILLED','CANCELLED','NOSHOW','ENTERED_IN_ERROR')),
    source_version  bigint      NOT NULL,
    updated_at      timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX projection_appointment_relation_idx ON projection.appointment (practitioner_id, patient_id, lower(period))
    WHERE status IN ('BOOKED','ARRIVED','FULFILLED');
CREATE INDEX projection_appointment_patient_site_idx ON projection.appointment (patient_id, site_id);
GRANT SELECT, INSERT, UPDATE ON projection.appointment TO ${app_role};
```

### Base `identity`

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;  -- igualdad de uuid y text en EXCLUDE
CREATE SCHEMA identity;

CREATE TABLE identity.user_account (
    id               uuid        PRIMARY KEY,
    keycloak_subject text        NOT NULL UNIQUE,
    base_profile     text        NOT NULL
        CHECK (base_profile IN ('PATIENT','PHYSICIAN','ADMINISTRATIVE','ADMINISTRATOR')),
    status           text        NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','DISABLED')),
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now(),
    version          bigint      NOT NULL DEFAULT 0
);

CREATE TABLE identity.site (
    id        uuid   PRIMARY KEY,
    code      text   NOT NULL UNIQUE,
    name      text   NOT NULL,
    address   text   NOT NULL,
    time_zone text   NOT NULL DEFAULT 'America/Santiago',
    status    text   NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','INACTIVE')),
    version   bigint NOT NULL DEFAULT 0
);

CREATE TABLE identity.specialty (
    id      uuid   PRIMARY KEY,
    code    text   NOT NULL UNIQUE,
    name    text   NOT NULL,
    status  text   NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','INACTIVE')),
    version bigint NOT NULL DEFAULT 0
);

CREATE TABLE identity.patient (
    id                    uuid        PRIMARY KEY,
    user_account_id       uuid        UNIQUE REFERENCES identity.user_account (id),
    run_enc               bytea,                -- RUN (AES-256-GCM, juego identity-pii)
    run_bidx              bytea,                -- HMAC-SHA256 del RUN normalizado
    run_bidx_key_version  smallint,
    other_doc_enc         bytea,                -- tipo, país emisor y número de otro documento
    other_doc_bidx        bytea,
    other_doc_bidx_key_version smallint,
    names_enc             bytea       NOT NULL, -- nombres, primer y segundo apellido
    birth_date_enc        bytea       NOT NULL,
    gender_enc            bytea,                -- sexo registrado e identidad de género
    contact_enc           bytea,                -- correo, teléfono y domicilio
    social_enc            bytea,                -- ocupación, previsión y representante legal
    status                text        NOT NULL DEFAULT 'ACTIVE'
        CHECK (status IN ('ACTIVE','INACTIVE','DECEASED')),
    created_at            timestamptz NOT NULL DEFAULT now(),
    updated_at            timestamptz NOT NULL DEFAULT now(),
    version               bigint      NOT NULL DEFAULT 0,
    CONSTRAINT patient_has_document CHECK (run_bidx IS NOT NULL OR other_doc_bidx IS NOT NULL),
    CONSTRAINT patient_run_pair     CHECK ((run_enc IS NULL) = (run_bidx IS NULL)),
    CONSTRAINT patient_other_doc_pair CHECK ((other_doc_bidx IS NULL) = (other_doc_bidx_key_version IS NULL))
);
CREATE UNIQUE INDEX patient_run_bidx_uq       ON identity.patient (run_bidx)       WHERE run_bidx IS NOT NULL;
CREATE UNIQUE INDEX patient_other_doc_bidx_uq ON identity.patient (other_doc_bidx) WHERE other_doc_bidx IS NOT NULL;

CREATE TABLE identity.practitioner (
    id                   uuid     PRIMARY KEY,
    user_account_id      uuid     NOT NULL UNIQUE REFERENCES identity.user_account (id),
    run_enc              bytea    NOT NULL,
    run_bidx             bytea    NOT NULL UNIQUE,
    run_bidx_key_version smallint NOT NULL,
    display_name         text     NOT NULL,
    registration_number  text     UNIQUE,      -- registro profesional (dato del trabajador)
    status               text     NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','INACTIVE')),
    version              bigint   NOT NULL DEFAULT 0
);

CREATE TABLE identity.practitioner_role (
    id              uuid      PRIMARY KEY,
    practitioner_id uuid      NOT NULL REFERENCES identity.practitioner (id),
    site_id         uuid      NOT NULL REFERENCES identity.site (id),
    specialty_id    uuid      NOT NULL REFERENCES identity.specialty (id),
    active_period   tstzrange NOT NULL CHECK (NOT isempty(active_period) AND NOT lower_inf(active_period)),
    version         bigint    NOT NULL DEFAULT 0,
    EXCLUDE USING gist (practitioner_id WITH =, site_id WITH =, specialty_id WITH =, active_period WITH &&)
);

CREATE TABLE identity.role_grant (
    id                uuid        PRIMARY KEY,
    user_account_id   uuid        NOT NULL REFERENCES identity.user_account (id),
    role              text        NOT NULL
        CHECK (role IN ('PATIENT','PHYSICIAN','ADMINISTRATIVE','SITE_MANAGER','ADMINISTRATOR','AUDITOR')),
    origin            text        NOT NULL CHECK (origin IN ('BASE','ADDITIONAL')),
    scope_type        text        NOT NULL CHECK (scope_type IN ('GLOBAL','SITE')),
    site_id           uuid        REFERENCES identity.site (id),
    validity          tstzrange   NOT NULL,
    granted_by        uuid        REFERENCES identity.user_account (id), -- NULL solo en la carga inicial
    grant_reason_enc  bytea       NOT NULL,
    granted_at        timestamptz NOT NULL DEFAULT now(),
    revoked_at        timestamptz,
    revoked_by        uuid        REFERENCES identity.user_account (id),
    revoke_reason_enc bytea,
    version           bigint      NOT NULL DEFAULT 0,  -- 0 al otorgar, 1 al revocar; viaja en el evento
    CONSTRAINT role_grant_scope    CHECK ((scope_type = 'SITE') = (site_id IS NOT NULL)),
    CONSTRAINT role_grant_validity CHECK (NOT isempty(validity) AND NOT lower_inf(validity)),
    CONSTRAINT role_grant_no_self  CHECK (granted_by IS DISTINCT FROM user_account_id
                                          AND revoked_by IS DISTINCT FROM user_account_id),
    CONSTRAINT role_grant_revoke   CHECK ((revoked_at IS NULL) = (revoked_by IS NULL)),
    CONSTRAINT role_grant_revoke_reason CHECK ((revoked_at IS NULL) = (revoke_reason_enc IS NULL)),
    CONSTRAINT role_grant_no_overlap EXCLUDE USING gist (
        user_account_id WITH =,
        role WITH =,
        (coalesce(site_id, '00000000-0000-0000-0000-000000000000'::uuid)) WITH =,
        validity WITH &&
    ) WHERE (revoked_at IS NULL)
);
CREATE INDEX role_grant_active_idx ON identity.role_grant USING gist (user_account_id, validity)
    WHERE revoked_at IS NULL;
-- Un trigger (no mostrado) solo admite UPDATE de las columnas de revocación y de version, y una sola vez.

-- Réplica de la relación tratante que calcula clinicalrecord (alcance TREATING al leer pacientes).
CREATE SCHEMA projection;
CREATE TABLE projection.care_relationship (
    practitioner_id uuid           NOT NULL,
    patient_id      uuid           NOT NULL,
    active_periods  tstzmultirange NOT NULL,
    source_version  bigint         NOT NULL,
    updated_at      timestamptz    NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (practitioner_id, patient_id)
);

GRANT USAGE ON SCHEMA identity, projection TO identity_app;
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA identity, projection TO identity_app;
GRANT USAGE ON SCHEMA identity TO identity_rekey;
GRANT SELECT, UPDATE ON identity.patient, identity.practitioner, identity.role_grant TO identity_rekey;
-- identity_app no tiene DELETE ni TRUNCATE en ninguna tabla de dominio, ni es dueño de ningún objeto.
```

### Base `scheduling`

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;
CREATE SCHEMA scheduling;

CREATE TABLE scheduling.availability (
    id              uuid        PRIMARY KEY,
    practitioner_id uuid        NOT NULL,   -- identity (proyección de directorio, sin clave foránea)
    site_id         uuid        NOT NULL,
    specialty_id    uuid        NOT NULL,
    period          tstzrange   NOT NULL,
    slot_minutes    smallint    NOT NULL CHECK (slot_minutes BETWEEN 5 AND 240),
    status          text        NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN','CLOSED')),
    created_by      uuid        NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now(),
    version         bigint      NOT NULL DEFAULT 0,
    CONSTRAINT availability_period CHECK (NOT isempty(period) AND lower_inc(period) AND NOT upper_inc(period)
                                          AND NOT lower_inf(period) AND NOT upper_inf(period)),
    CONSTRAINT availability_no_overlap EXCLUDE USING gist (practitioner_id WITH =, period WITH &&)
        WHERE (status = 'OPEN')
);

CREATE TABLE scheduling.appointment (
    id                  uuid        PRIMARY KEY,
    patient_id          uuid        NOT NULL,   -- identity (proyección del estado del paciente)
    practitioner_id     uuid        NOT NULL,
    site_id             uuid        NOT NULL,
    specialty_id        uuid        NOT NULL,
    availability_id     uuid        NOT NULL REFERENCES scheduling.availability (id),
    period              tstzrange   NOT NULL,
    status              text        NOT NULL
        CHECK (status IN ('BOOKED','ARRIVED','FULFILLED','CANCELLED','NOSHOW','ENTERED_IN_ERROR')),
    cancellation_reason text
        CHECK (cancellation_reason IN ('PATIENT_REQUEST','PRACTITIONER_UNAVAILABLE','SITE_CLOSED','DUPLICATE','OTHER')),
    patient_note_enc    bytea,                  -- motivo opcional (juego appointment-note, pendiente de requisitos)
    booked_by           uuid        NOT NULL,
    booked_at           timestamptz NOT NULL DEFAULT now(),
    reschedule_count    smallint    NOT NULL DEFAULT 0,
    fulfilled_by_encounter_id uuid,              -- clinicalrecord (lo fija la saga)
    version             bigint      NOT NULL DEFAULT 0,
    CONSTRAINT appointment_period CHECK (NOT isempty(period) AND lower_inc(period) AND NOT upper_inc(period)
                                         AND NOT lower_inf(period) AND NOT upper_inf(period)),
    CONSTRAINT appointment_cancel_reason CHECK ((status = 'CANCELLED') = (cancellation_reason IS NOT NULL)),
    CONSTRAINT appointment_fulfilled CHECK ((status = 'FULFILLED') = (fulfilled_by_encounter_id IS NOT NULL)),
    CONSTRAINT appointment_no_practitioner_overlap EXCLUDE USING gist (practitioner_id WITH =, period WITH &&)
        WHERE (status IN ('BOOKED','ARRIVED','FULFILLED'))
    -- Pendiente de requisitos (choque del paciente):
    -- , CONSTRAINT appointment_no_patient_overlap EXCLUDE USING gist (patient_id WITH =, period WITH &&)
    --     WHERE (status IN ('BOOKED','ARRIVED'))
);
CREATE INDEX appointment_patient_idx  ON scheduling.appointment (patient_id, lower(period));
CREATE INDEX appointment_site_day_idx ON scheduling.appointment (site_id, lower(period));
CREATE INDEX appointment_practitioner_day_idx ON scheduling.appointment (practitioner_id, lower(period));

CREATE TABLE scheduling.appointment_change (
    id             bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    appointment_id uuid        NOT NULL REFERENCES scheduling.appointment (id),
    change_type    text        NOT NULL
        CHECK (change_type IN ('BOOKED','RESCHEDULED','CANCELLED','ARRIVED','FULFILLED','NOSHOW','ENTERED_IN_ERROR')),
    from_status    text,
    to_status      text        NOT NULL,
    from_period    tstzrange,
    to_period      tstzrange,
    reason_code    text,
    changed_by     uuid        NOT NULL,       -- usuario, o el id fijo del sistema cuando lo hace la saga
    changed_at     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX appointment_change_appointment_idx ON scheduling.appointment_change (appointment_id, changed_at);
-- Fase 4: scheduling.reminder (hora, fecha de envío y estado), sin datos de contacto.

GRANT USAGE ON SCHEMA scheduling TO scheduling_app;
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA scheduling TO scheduling_app;
-- scheduling_app no tiene DELETE ni TRUNCATE en ninguna tabla de dominio.
```

### Base `clinicalrecord`

```sql
CREATE SCHEMA clinicalrecord;

CREATE TABLE clinicalrecord.clinical_record (
    id            uuid        PRIMARY KEY,
    patient_id    uuid        NOT NULL UNIQUE,   -- identity (proyección del estado del paciente)
    created_at    timestamptz NOT NULL DEFAULT now(),
    last_entry_at timestamptz,
    retain_until  timestamptz                    -- last_entry_at + 15 años (lo mantiene el servicio)
);

CREATE TABLE clinicalrecord.encounter (
    id                     uuid        PRIMARY KEY,
    clinical_record_id     uuid        NOT NULL REFERENCES clinicalrecord.clinical_record (id),
    patient_id             uuid        NOT NULL,  -- desnormalizado para la relación tratante
    appointment_id         uuid        UNIQUE,    -- scheduling (confirmada por llamada síncrona)
    practitioner_id        uuid        NOT NULL,
    site_id                uuid        NOT NULL,
    period                 tstzrange   NOT NULL,
    status                 text        NOT NULL CHECK (status IN ('IN_PROGRESS','COMPLETED','ENTERED_IN_ERROR')),
    payload_enc            bytea       NOT NULL,  -- anamnesis, motivo, evolución y notas (juego clinical)
    payload_schema_version smallint    NOT NULL,
    created_at             timestamptz NOT NULL DEFAULT now(),
    completed_at           timestamptz,
    version                bigint      NOT NULL DEFAULT 0
);
CREATE INDEX encounter_record_idx   ON clinicalrecord.encounter (clinical_record_id, lower(period) DESC);
CREATE INDEX encounter_relation_idx ON clinicalrecord.encounter (practitioner_id, patient_id, created_at DESC);

CREATE TABLE clinicalrecord.clinical_entry (
    id                      uuid        PRIMARY KEY,
    clinical_record_id      uuid        NOT NULL REFERENCES clinicalrecord.clinical_record (id),
    encounter_id            uuid        REFERENCES clinicalrecord.encounter (id),
    entry_type              text        NOT NULL
        CHECK (entry_type IN ('DIAGNOSIS','INSTRUCTION','PRESCRIPTION','HISTORY_ITEM','OBSERVATION')),
    status                  text        NOT NULL DEFAULT 'FINAL'
        CHECK (status IN ('FINAL','AMENDED','ENTERED_IN_ERROR')),
    supersedes_id           uuid        REFERENCES clinicalrecord.clinical_entry (id),
    author_practitioner_id  uuid        NOT NULL,
    recorded_at             timestamptz NOT NULL DEFAULT now(),
    restricted_from_patient boolean     NOT NULL DEFAULT false, -- art. 23 Ley 20.584 (pendiente)
    payload_enc             bytea       NOT NULL,               -- códigos, texto, valores y dosis
    payload_schema_version  smallint    NOT NULL,
    CONSTRAINT clinical_entry_encounter CHECK (entry_type = 'HISTORY_ITEM' OR encounter_id IS NOT NULL)
);
CREATE UNIQUE INDEX clinical_entry_supersedes_uq ON clinicalrecord.clinical_entry (supersedes_id)
    WHERE supersedes_id IS NOT NULL;
CREATE INDEX clinical_entry_record_idx ON clinicalrecord.clinical_entry (clinical_record_id, entry_type, recorded_at DESC);

CREATE TABLE clinicalrecord.consent (
    id                     uuid        PRIMARY KEY,
    clinical_record_id     uuid        NOT NULL REFERENCES clinicalrecord.clinical_record (id),
    encounter_id           uuid        REFERENCES clinicalrecord.encounter (id),
    consent_type           text        NOT NULL CHECK (consent_type IN ('INFORMED_PROCEDURE','TREATMENT_REFUSAL','OTHER')),
    recorded_by            uuid        NOT NULL,
    recorded_at            timestamptz NOT NULL DEFAULT now(),
    payload_enc            bytea       NOT NULL,  -- decisión y detalle o documento
    payload_schema_version smallint    NOT NULL
);

-- Relación tratante: dato propio de clinicalrecord (se publica en vitacore.clinicalrecord.care-relationship.v1).
CREATE TABLE clinicalrecord.care_relationship (
    practitioner_id uuid           NOT NULL,
    patient_id      uuid           NOT NULL,
    active_periods  tstzmultirange NOT NULL,
    version         bigint         NOT NULL DEFAULT 0,
    updated_at      timestamptz    NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (practitioner_id, patient_id)
);
CREATE INDEX care_relationship_patient_idx ON clinicalrecord.care_relationship (patient_id);

CREATE FUNCTION clinicalrecord.guard_clinical_entry() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF current_user = 'clinicalrecord_retention' AND EXISTS (
               SELECT 1 FROM clinicalrecord.clinical_record r
               WHERE r.id = OLD.clinical_record_id AND r.retain_until < now()) THEN
            RETURN OLD;
        END IF;
        RAISE EXCEPTION 'clinical entries cannot be deleted' USING ERRCODE = 'insufficient_privilege';
    END IF;
    IF NEW.clinical_record_id        IS DISTINCT FROM OLD.clinical_record_id
       OR NEW.encounter_id           IS DISTINCT FROM OLD.encounter_id
       OR NEW.entry_type             IS DISTINCT FROM OLD.entry_type
       OR NEW.author_practitioner_id IS DISTINCT FROM OLD.author_practitioner_id
       OR NEW.recorded_at            IS DISTINCT FROM OLD.recorded_at
       OR NEW.supersedes_id          IS DISTINCT FROM OLD.supersedes_id THEN
        RAISE EXCEPTION 'clinical entry is immutable' USING ERRCODE = 'insufficient_privilege';
    END IF;
    IF NEW.payload_enc IS DISTINCT FROM OLD.payload_enc
       AND NOT (current_user = 'clinicalrecord_rekey' AND NEW.status = OLD.status) THEN
        RAISE EXCEPTION 'clinical entry content is immutable' USING ERRCODE = 'insufficient_privilege';
    END IF;
    IF NEW.status IS DISTINCT FROM OLD.status
       AND NOT (OLD.status = 'FINAL' AND NEW.status IN ('AMENDED','ENTERED_IN_ERROR')) THEN
        RAISE EXCEPTION 'invalid clinical entry status transition' USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER clinical_entry_guard BEFORE UPDATE OR DELETE ON clinicalrecord.clinical_entry
    FOR EACH ROW EXECUTE FUNCTION clinicalrecord.guard_clinical_entry();
-- encounter y consent llevan un trigger análogo (encounter: payload editable solo en IN_PROGRESS).

GRANT USAGE ON SCHEMA clinicalrecord TO clinicalrecord_app;
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA clinicalrecord TO clinicalrecord_app;
GRANT USAGE ON SCHEMA clinicalrecord TO clinicalrecord_rekey, clinicalrecord_retention;
GRANT SELECT, UPDATE ON clinicalrecord.encounter, clinicalrecord.clinical_entry, clinicalrecord.consent
    TO clinicalrecord_rekey;
GRANT SELECT, DELETE ON ALL TABLES IN SCHEMA clinicalrecord TO clinicalrecord_retention;
-- clinicalrecord_app no tiene DELETE ni TRUNCATE en ninguna tabla de dominio.
```

### Base `audit`

```sql
CREATE SCHEMA audit;

CREATE TABLE audit.audit_event (
    id             bigint      GENERATED ALWAYS AS IDENTITY,
    event_id       uuid        NOT NULL,
    source_service text        NOT NULL CHECK (source_service IN ('identity','scheduling','clinicalrecord','audit')),
    occurred_at    timestamptz NOT NULL,           -- instante de la decisión en el servicio de origen
    recorded_at    timestamptz NOT NULL DEFAULT clock_timestamp(),
    action         text        NOT NULL CHECK (action IN ('CREATE','READ','UPDATE','SEARCH','EXECUTE','EXPORT')),
    outcome        text        NOT NULL CHECK (outcome IN ('PERMIT','DENY','ERROR')),
    reason_code    text        NOT NULL,
    purpose_of_use text        NOT NULL CHECK (purpose_of_use IN ('TREAT','ETREAT','PATRQT','HOPERAT','HSYSADMIN','HCOMPL')),
    actor_user_id  uuid,                           -- NULL si no hubo autenticación válida
    actor_roles    text[]      NOT NULL,
    client_id      text,
    source_ip      inet,
    resource_type  text        NOT NULL,
    resource_id    uuid,
    patient_id     uuid,
    site_id        uuid,
    query_params   text[],                         -- solo nombres de parámetros, nunca valores
    request_id     uuid        NOT NULL,
    hmac_key_id    integer     NOT NULL,
    row_hmac       bytea       NOT NULL,
    PRIMARY KEY (id, occurred_at),
    UNIQUE (event_id, occurred_at)                 -- un reenvío no crea otra fila
) PARTITION BY RANGE (occurred_at);

CREATE TABLE audit.audit_event_2027_01 PARTITION OF audit.audit_event
    FOR VALUES FROM ('2027-01-01 00:00:00+00') TO ('2027-02-01 00:00:00+00');
-- ... la migración inicial crea 24 particiones mensuales
CREATE TABLE audit.audit_event_default PARTITION OF audit.audit_event DEFAULT;  -- alerta si recibe filas

CREATE INDEX audit_event_patient_idx  ON audit.audit_event (patient_id, occurred_at DESC) WHERE patient_id IS NOT NULL;
CREATE INDEX audit_event_actor_idx    ON audit.audit_event (actor_user_id, occurred_at DESC);
CREATE INDEX audit_event_request_idx  ON audit.audit_event (request_id);
CREATE INDEX audit_event_denied_idx   ON audit.audit_event (occurred_at DESC) WHERE outcome = 'DENY';
CREATE INDEX audit_event_source_idx   ON audit.audit_event (source_service, occurred_at, event_id);
CREATE INDEX audit_event_recorded_idx ON audit.audit_event (recorded_at, id);

CREATE TABLE audit.audit_checkpoint (
    day             date        PRIMARY KEY,   -- por recorded_at
    event_count     bigint      NOT NULL,
    events_digest   bytea       NOT NULL,      -- SHA-256 de los row_hmac del día, ordenados por id
    previous_digest bytea,                     -- checkpoint_hmac del día anterior
    hmac_key_id     integer     NOT NULL,
    checkpoint_hmac bytea       NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE audit.source_checkpoint (
    source_service  text        NOT NULL CHECK (source_service IN ('identity','scheduling','clinicalrecord')),
    day             date        NOT NULL,      -- por occurred_at, en UTC
    expected_count  bigint      NOT NULL,
    expected_digest bytea       NOT NULL,      -- SHA-256 de los event_id del día, ordenados
    received_at     timestamptz NOT NULL DEFAULT clock_timestamp(),
    status          text        NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING','MATCHED','MISMATCH')),
    ingested_count  bigint,
    ingested_digest bytea,
    checked_at      timestamptz,
    PRIMARY KEY (source_service, day)
);

CREATE FUNCTION audit.reject_mutation() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'audit records are append-only' USING ERRCODE = 'insufficient_privilege';
END;
$$;
CREATE TRIGGER audit_event_no_update   BEFORE UPDATE OR DELETE ON audit.audit_event
    FOR EACH ROW EXECUTE FUNCTION audit.reject_mutation();
CREATE TRIGGER audit_event_no_truncate BEFORE TRUNCATE ON audit.audit_event
    FOR EACH STATEMENT EXECUTE FUNCTION audit.reject_mutation();
CREATE TRIGGER audit_checkpoint_no_update BEFORE UPDATE OR DELETE ON audit.audit_checkpoint
    FOR EACH ROW EXECUTE FUNCTION audit.reject_mutation();

GRANT USAGE ON SCHEMA audit TO audit_app;
GRANT SELECT, INSERT ON audit.audit_event, audit.audit_checkpoint TO audit_app;
GRANT SELECT, INSERT, UPDATE ON audit.source_checkpoint TO audit_app;
-- audit_app no tiene DELETE ni TRUNCATE en ninguna tabla, ni es dueño de ningún objeto.
```

Orden de aplicación por base: `identity` = común A + bloque `identity` + D; `scheduling` = A + B + C + bloque `scheduling`; `clinicalrecord` = A + B + C + D + bloque `clinicalrecord`; `audit` = B + bloque `audit`.

## Fuera del modelo de la fase 1

- Solicitudes de derechos de los titulares (`data_subject_request`: tipo, recepción, vencimiento a 30 días corridos, prórroga, respuesta y evidencia) según la Ley 21.719, art. 11. Se diseña con los requisitos de privacidad ([cumplimiento legal](legal-cumplimiento.md)); probablemente en `identity`.
- Recordatorios (fase 4): tabla `scheduling.reminder`.
- Seguridad a nivel de fila (RLS) de PostgreSQL como defensa adicional: no se adopta en el MVP por su costo con el pool de conexiones. Se reconsidera si hay accesos a la base fuera de los servicios.
