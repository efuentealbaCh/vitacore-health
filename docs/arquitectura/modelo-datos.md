# Modelo de base de datos (ejemplo ilustrativo)

> Estado: **borrador técnico**, pendiente de ✅arquitectura. Es un **ejemplo para fijar las decisiones** (esquemas, claves, restricciones, cifrado e inmutabilidad). Las migraciones Flyway reales las escribe `dba` (tarea F1-05 del [plan](fase-1-plan.md)), que puede ajustar nombres y tipos sin cambiar estas reglas. El cifrado se explica en [datos sensibles](datos-sensibles.md).

## Reglas del modelo

- PostgreSQL 18. Un esquema por módulo: `identity`, `scheduling`, `clinicalrecord` y `audit`.
- Claves primarias UUID generadas en la aplicación (v7, ordenables por tiempo). La auditoría usa `bigint` de identidad.
- **No hay claves foráneas entre esquemas**: se referencia por id y el módulo dueño valida la existencia con su API ([ADR-0008](../adr/0008-estrategia-de-modulos.md)). Dentro de un esquema sí hay claves foráneas.
- Tiempos en `timestamptz`. Los intervalos son `tstzrange` semiabiertos `[inicio, fin)`. La zona de cada sede se guarda aparte (`America/Santiago` por defecto) para mostrar las horas locales.
- Columnas cifradas: `bytea` con sufijo `_enc`. Índices ciegos: `bytea` con sufijo `_bidx`.
- Bloqueo optimista con la columna `version` en los agregados que se editan.
- Roles de base de datos: `vitacore_migrator` (dueño de los esquemas; lo usa solo Flyway), `vitacore_app` (ejecución, **sin `DELETE` en ninguna tabla**), `vitacore_rekey` (proceso de recifrado) y `vitacore_retention` (eliminación cuando vence el plazo de conservación). Los dos últimos solo actúan en procesos aprobados.

## Diagrama entidad-relación

Las líneas punteadas son referencias por id entre esquemas, sin clave foránea.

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
        bytea birth_date_enc
        bytea contact_enc
        text status
    }
    identity_practitioner {
        uuid id PK
        uuid user_account_id FK
        bytea run_bidx UK
        text display_name
        text registration_number UK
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
        text origin
        text scope_type
        uuid site_id FK
        tstzrange validity
        uuid granted_by FK
        timestamptz revoked_at
    }
    scheduling_availability {
        uuid id PK
        uuid practitioner_id
        uuid site_id
        uuid specialty_id
        tstzrange period
        smallint slot_minutes
        text status
    }
    scheduling_appointment {
        uuid id PK
        uuid patient_id
        uuid practitioner_id
        uuid site_id
        uuid availability_id FK
        tstzrange period "EXCLUDE por profesional"
        text status
        bytea patient_note_enc
        bigint version
    }
    scheduling_appointment_change {
        bigint id PK
        uuid appointment_id FK
        text change_type
        tstzrange from_period
        tstzrange to_period
        uuid changed_by
    }
    clinicalrecord_clinical_record {
        uuid id PK
        uuid patient_id UK
        timestamptz last_entry_at
        timestamptz retain_until
    }
    clinicalrecord_encounter {
        uuid id PK
        uuid clinical_record_id FK
        uuid patient_id
        uuid appointment_id UK
        uuid practitioner_id
        text status
        bytea payload_enc
    }
    clinicalrecord_clinical_entry {
        uuid id PK
        uuid clinical_record_id FK
        uuid encounter_id FK
        text entry_type
        text status
        uuid supersedes_id FK
        uuid author_practitioner_id
        bytea payload_enc
    }
    clinicalrecord_consent {
        uuid id PK
        uuid clinical_record_id FK
        text consent_type
        bytea payload_enc
    }
    audit_audit_event {
        bigint id PK
        timestamptz recorded_at PK "particion"
        uuid actor_user_id
        uuid patient_id
        text action
        text outcome
        text reason_code
        bytea row_hmac
    }
```

## Agenda: choque de horario y disponibilidad

- **Choque del profesional**: `EXCLUDE USING gist (practitioner_id WITH =, period WITH &&)` sobre las horas en estado activo (`BOOKED`, `ARRIVED`, `FULFILLED`). Si dos reservas o reprogramaciones simultáneas se superponen, una falla con `SQLSTATE 23P01`, que se traduce a 409 `APPOINTMENT_SLOT_TAKEN`. La comprobación previa del servicio es solo para dar un buen mensaje; la garantía la da la restricción ([estándares](../../CODING_STANDARDS.md)).
- **Dentro de la disponibilidad**: el servicio bloquea la disponibilidad con `SELECT … FOR SHARE` y comprueba que esté `OPEN`, que `period @> hora.period` y que el inicio esté alineado con `slot_minutes`, en la misma transacción que el `INSERT` o el `UPDATE` de la hora. El bloqueo impide cerrar la disponibilidad a la vez.
- **Disponibilidades del mismo profesional**: tampoco se superponen, aunque sean en sedes distintas (`EXCLUDE` análogo).
- **Choque del paciente** (dos horas suyas superpuestas con profesionales distintos): está pendiente de ✅requisitos. Si se aprueba, se añade la restricción comentada en el DDL.
- **Reprogramar** cambia el `period` de la misma hora (mismo id y `version + 1`) y deja una fila en `appointment_change`. La restricción `EXCLUDE` se vuelve a evaluar.
- Los bloques libres (`Slot` en FHIR) no se guardan: se calculan como la disponibilidad menos las horas activas.

## Ficha clínica: autenticidad y conservación

- Las entradas no se borran ni se sobrescriben. Para corregir una entrada, se crea otra con `supersedes_id` y la original pasa a `AMENDED`, o la entrada se marca `ENTERED_IN_ERROR`. Un trigger impide cambiar el contenido, el autor y las fechas. Así se cumple el requisito de «autenticidad de su contenido y de los cambios efectuados» (Ley 20.584, art. 12).
- Una atención es editable por su autor mientras está `IN_PROGRESS`. Al completarla queda inmutable, salvo marcarla como `ENTERED_IN_ERROR`.
- El recifrado por rotación de claves es la única excepción al trigger: lo ejecuta el rol `vitacore_rekey` y no puede cambiar el estado.
- `retain_until` = última entrada + 15 años (Decreto 41, art. 11). La eliminación al vencer el plazo la hace un proceso con el rol `vitacore_retention`, que requiere aprobación y no se implementa en el MVP.

## Auditoría

- `audit.audit_event` está particionada por mes en `recorded_at`. Las particiones se crean por adelantado: la migración inicial crea 24 meses y un proceso programado mantiene el horizonte.
- Solo admite `INSERT` y `SELECT` para `vitacore_app`. Además, los triggers rechazan `UPDATE`, `DELETE` y `TRUNCATE`. **`dba` debe verificar** cómo se propagan los triggers a cada partición; la barrera principal son los privilegios.
- `row_hmac` = HMAC-SHA256 de la serialización canónica de la fila. `audit_checkpoint` guarda un resumen diario encadenado al del día anterior ([ADR-0007](../adr/0007-auditoria-fail-closed.md)).

## DDL de ejemplo

```sql
-- EJEMPLO ILUSTRATIVO. No es una migración: dba la reescribe como V<n>__*.sql.
-- Requiere PostgreSQL 18 y la extensión btree_gist (igualdad de uuid y text en EXCLUDE).
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE SCHEMA identity       AUTHORIZATION vitacore_migrator;
CREATE SCHEMA scheduling     AUTHORIZATION vitacore_migrator;
CREATE SCHEMA clinicalrecord AUTHORIZATION vitacore_migrator;
CREATE SCHEMA audit          AUTHORIZATION vitacore_migrator;

-- =========================== identity ===========================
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
    id        uuid PRIMARY KEY,
    code      text NOT NULL UNIQUE,
    name      text NOT NULL,
    address   text NOT NULL,
    time_zone text NOT NULL DEFAULT 'America/Santiago',
    status    text NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','INACTIVE'))
);

CREATE TABLE identity.specialty (
    id     uuid PRIMARY KEY,
    code   text NOT NULL UNIQUE,
    name   text NOT NULL,
    status text NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','INACTIVE'))
);

CREATE TABLE identity.patient (
    id                    uuid        PRIMARY KEY,
    user_account_id       uuid        UNIQUE REFERENCES identity.user_account (id),
    run_enc               bytea,                -- RUN (AES-256-GCM, juego identity-pii)
    run_bidx              bytea,                -- HMAC-SHA256 del RUN normalizado
    run_bidx_key_version  smallint,
    other_doc_enc         bytea,                -- tipo, país emisor y número de otro documento
    other_doc_bidx        bytea,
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
    CONSTRAINT patient_run_pair     CHECK ((run_enc IS NULL) = (run_bidx IS NULL))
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
    CONSTRAINT role_grant_scope    CHECK ((scope_type = 'SITE') = (site_id IS NOT NULL)),
    CONSTRAINT role_grant_validity CHECK (NOT isempty(validity) AND NOT lower_inf(validity)),
    CONSTRAINT role_grant_no_self  CHECK (granted_by IS DISTINCT FROM user_account_id
                                          AND revoked_by IS DISTINCT FROM user_account_id),
    CONSTRAINT role_grant_revoke   CHECK ((revoked_at IS NULL) = (revoked_by IS NULL)),
    CONSTRAINT role_grant_no_overlap EXCLUDE USING gist (
        user_account_id WITH =,
        role WITH =,
        (coalesce(site_id, '00000000-0000-0000-0000-000000000000'::uuid)) WITH =,
        validity WITH &&
    ) WHERE (revoked_at IS NULL)
);
CREATE INDEX role_grant_active_idx ON identity.role_grant USING gist (user_account_id, validity)
    WHERE revoked_at IS NULL;
-- Un trigger (no mostrado) solo admite UPDATE de las columnas de revocación, y una sola vez.

-- =========================== scheduling ===========================
CREATE TABLE scheduling.availability (
    id              uuid        PRIMARY KEY,
    practitioner_id uuid        NOT NULL,   -- identity.practitioner (sin FK entre esquemas)
    site_id         uuid        NOT NULL,   -- identity.site
    specialty_id    uuid        NOT NULL,   -- identity.specialty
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
    patient_id          uuid        NOT NULL,   -- identity.patient
    practitioner_id     uuid        NOT NULL,
    site_id             uuid        NOT NULL,
    specialty_id        uuid        NOT NULL,
    availability_id     uuid        NOT NULL REFERENCES scheduling.availability (id),
    period              tstzrange   NOT NULL,
    status              text        NOT NULL
        CHECK (status IN ('BOOKED','ARRIVED','FULFILLED','CANCELLED','NOSHOW','ENTERED_IN_ERROR')),
    cancellation_reason text
        CHECK (cancellation_reason IN ('PATIENT_REQUEST','PRACTITIONER_UNAVAILABLE','SITE_CLOSED','DUPLICATE','OTHER')),
    patient_note_enc    bytea,                  -- motivo opcional (juego clinical)
    booked_by           uuid        NOT NULL,   -- identity.user_account
    booked_at           timestamptz NOT NULL DEFAULT now(),
    reschedule_count    smallint    NOT NULL DEFAULT 0,
    version             bigint      NOT NULL DEFAULT 0,
    CONSTRAINT appointment_period CHECK (NOT isempty(period) AND lower_inc(period) AND NOT upper_inc(period)
                                         AND NOT lower_inf(period) AND NOT upper_inf(period)),
    CONSTRAINT appointment_cancel_reason CHECK ((status = 'CANCELLED') = (cancellation_reason IS NOT NULL)),
    CONSTRAINT appointment_no_practitioner_overlap EXCLUDE USING gist (practitioner_id WITH =, period WITH &&)
        WHERE (status IN ('BOOKED','ARRIVED','FULFILLED'))
    -- Pendiente de requisitos (choque del paciente):
    -- , CONSTRAINT appointment_no_patient_overlap EXCLUDE USING gist (patient_id WITH =, period WITH &&)
    --     WHERE (status IN ('BOOKED','ARRIVED'))
);
CREATE INDEX appointment_patient_idx      ON scheduling.appointment (patient_id, lower(period));
CREATE INDEX appointment_site_day_idx     ON scheduling.appointment (site_id, lower(period));
CREATE INDEX appointment_care_relation_idx ON scheduling.appointment (practitioner_id, patient_id, lower(period))
    WHERE status IN ('BOOKED','ARRIVED','FULFILLED');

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
    changed_by     uuid        NOT NULL,
    changed_at     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX appointment_change_appointment_idx ON scheduling.appointment_change (appointment_id, changed_at);

-- ========================= clinicalrecord =========================
CREATE TABLE clinicalrecord.clinical_record (
    id            uuid        PRIMARY KEY,
    patient_id    uuid        NOT NULL UNIQUE,   -- identity.patient
    created_at    timestamptz NOT NULL DEFAULT now(),
    last_entry_at timestamptz,
    retain_until  timestamptz                    -- last_entry_at + 15 años (lo mantiene el servicio)
);

CREATE TABLE clinicalrecord.encounter (
    id                     uuid        PRIMARY KEY,
    clinical_record_id     uuid        NOT NULL REFERENCES clinicalrecord.clinical_record (id),
    patient_id             uuid        NOT NULL,  -- desnormalizado para la relación tratante
    appointment_id         uuid        UNIQUE,    -- scheduling.appointment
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

CREATE FUNCTION clinicalrecord.guard_clinical_entry() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF current_user = 'vitacore_retention' AND EXISTS (
               SELECT 1 FROM clinicalrecord.clinical_record r
               WHERE r.id = OLD.clinical_record_id AND r.retain_until < now()) THEN
            RETURN OLD;
        END IF;
        RAISE EXCEPTION 'clinical entries cannot be deleted' USING ERRCODE = 'insufficient_privilege';
    END IF;
    IF NEW.clinical_record_id     IS DISTINCT FROM OLD.clinical_record_id
       OR NEW.encounter_id        IS DISTINCT FROM OLD.encounter_id
       OR NEW.entry_type          IS DISTINCT FROM OLD.entry_type
       OR NEW.author_practitioner_id IS DISTINCT FROM OLD.author_practitioner_id
       OR NEW.recorded_at         IS DISTINCT FROM OLD.recorded_at
       OR NEW.supersedes_id       IS DISTINCT FROM OLD.supersedes_id THEN
        RAISE EXCEPTION 'clinical entry is immutable' USING ERRCODE = 'insufficient_privilege';
    END IF;
    IF NEW.payload_enc IS DISTINCT FROM OLD.payload_enc
       AND NOT (current_user = 'vitacore_rekey' AND NEW.status = OLD.status) THEN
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

-- ============================== audit ==============================
CREATE TABLE audit.audit_event (
    id             bigint      GENERATED ALWAYS AS IDENTITY,
    event_id       uuid        NOT NULL,
    recorded_at    timestamptz NOT NULL DEFAULT clock_timestamp(),
    occurred_at    timestamptz NOT NULL,           -- instante de la decisión en la aplicación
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
    PRIMARY KEY (id, recorded_at),
    UNIQUE (event_id, recorded_at)
) PARTITION BY RANGE (recorded_at);

CREATE TABLE audit.audit_event_2027_01 PARTITION OF audit.audit_event
    FOR VALUES FROM ('2027-01-01 00:00:00+00') TO ('2027-02-01 00:00:00+00');
-- ... la migración inicial crea 24 particiones mensuales

CREATE INDEX audit_event_patient_idx ON audit.audit_event (patient_id, recorded_at DESC) WHERE patient_id IS NOT NULL;
CREATE INDEX audit_event_actor_idx   ON audit.audit_event (actor_user_id, recorded_at DESC);
CREATE INDEX audit_event_request_idx ON audit.audit_event (request_id);
CREATE INDEX audit_event_denied_idx  ON audit.audit_event (recorded_at DESC) WHERE outcome = 'DENY';

CREATE TABLE audit.audit_checkpoint (
    day             date        PRIMARY KEY,
    event_count     bigint      NOT NULL,
    events_digest   bytea       NOT NULL,   -- SHA-256 de los row_hmac del día, ordenados por id
    previous_digest bytea,                  -- checkpoint_hmac del día anterior
    hmac_key_id     integer     NOT NULL,
    checkpoint_hmac bytea       NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now()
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

-- ============================ privilegios ============================
GRANT USAGE ON SCHEMA identity, scheduling, clinicalrecord, audit TO vitacore_app;
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA identity, scheduling, clinicalrecord TO vitacore_app;
GRANT SELECT, INSERT ON audit.audit_event, audit.audit_checkpoint TO vitacore_app;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA scheduling, audit TO vitacore_app;
-- vitacore_app no tiene DELETE ni TRUNCATE en ninguna tabla, ni es dueño de ningún objeto.
GRANT USAGE ON SCHEMA clinicalrecord, identity, scheduling TO vitacore_rekey;
GRANT SELECT, UPDATE ON ALL TABLES IN SCHEMA clinicalrecord, identity, scheduling TO vitacore_rekey;
```

## Fuera del modelo de la fase 1

- Solicitudes de derechos de los titulares (`data_subject_request`: tipo, recepción, vencimiento a 30 días corridos, prórroga, respuesta y evidencia) según la Ley 21.719, art. 11. Se diseña con los requisitos de privacidad ([cumplimiento legal](legal-cumplimiento.md)).
- Recordatorios (fase 4) y el registro de publicaciones de eventos de Spring Modulith.
- Seguridad a nivel de fila (RLS) de PostgreSQL como defensa adicional: no se adopta en el MVP por su costo con el pool de conexiones. Se reconsidera si hay accesos a la base fuera de la aplicación.
