# Diagramas UML y C4

> Estado: **borrador técnico**, pendiente de ✅arquitectura. Los diagramas están en Mermaid y se ven directamente en GitHub. Los nombres de clase son propuestas en inglés y siguen el [glosario](../../GLOSSARY.md). Los servicios están en el [catálogo de servicios](servicios.md), los eventos en el [catálogo de eventos](eventos.md) y el esquema físico en el [modelo de datos](modelo-datos.md).

## Contexto (C4 nivel 1)

```mermaid
flowchart LR
    pat(["Paciente"])
    staff(["Personal: médico, administrativo,<br/>jefe de sede y administrador"])
    aud(["Auditor"])
    ext["Cliente FHIR o SMART<br/>(colección de pruebas o app)"]
    vc["VitaCore<br/>agenda, ficha clínica, FHIR R5<br/>y auditoría"]
    kc["Keycloak<br/>identidad, MFA y tokens"]
    kms["KMS<br/>claves maestras"]

    pat -->|"reserva y consulta sus horas y su ficha"| vc
    staff -->|"agenda, atenciones y roles"| vc
    aud -->|"consulta la auditoría"| vc
    ext -->|"API FHIR R5"| vc
    pat -->|"inicia sesión"| kc
    staff -->|"inicia sesión con MFA"| kc
    aud -->|"inicia sesión con MFA"| kc
    vc -->|"valida tokens (JWKS)"| kc
    vc -->|"descifra juegos de claves al arrancar"| kms
```

## Contenedores (C4 nivel 2)

```mermaid
flowchart LR
    clients["Clientes<br/>(web de demo, FHIR, colección de pruebas)"]

    subgraph vc["VitaCore"]
        direction LR
        gw["gateway<br/>Spring Cloud Gateway MVC<br/>JWT, rutas, X-Request-Id"]
        subgraph svcs["Servicios (Spring Boot 4.2, Java 21)"]
            direction TB
            idn["identity<br/>usuarios, roles, pacientes,<br/>directorio, FHIR Patient"]
            sch["scheduling<br/>disponibilidad, horas,<br/>recordatorios, FHIR Appointment"]
            clr["clinicalrecord<br/>ficha, atenciones, relación<br/>tratante, FHIR Encounter"]
            adt["audit<br/>auditoría consolidada,<br/>integridad, FHIR AuditEvent"]
        end
        db_idn[("PostgreSQL<br/>base identity")]
        db_sch[("PostgreSQL<br/>base scheduling")]
        db_clr[("PostgreSQL<br/>base clinicalrecord")]
        db_adt[("PostgreSQL<br/>base audit")]
        kafka[["Kafka 4.4 (KRaft)<br/>topics vitacore.*"]]
        sr["Schema Registry<br/>esquemas Avro"]
    end

    kc["Keycloak 26.8"]
    kms["KMS"]
    otel["OpenTelemetry Collector<br/>→ Tempo, Prometheus, Grafana"]

    clients -->|"HTTPS + Bearer JWT"| gw
    clients -->|"OIDC + PKCE"| kc
    gw -->|"/api/v1 y /fhir/r5 por recurso"| idn
    gw --> sch
    gw --> clr
    gw --> adt
    clr -->|"GET hora (token propagado)"| sch
    idn --> db_idn
    sch --> db_sch
    clr --> db_clr
    adt --> db_adt
    idn <-->|"outbox → eventos"| kafka
    sch <--> kafka
    clr <--> kafka
    adt <-->|"consume auditoría y acceso"| kafka
    svcs -.->|"ids de esquema al arrancar"| sr
    gw -.->|"JWKS"| kc
    svcs -.->|"JWKS"| kc
    svcs -.->|"Decrypt al arrancar"| kms
    svcs -.->|"OTLP"| otel
    gw -.->|"OTLP"| otel
```

Cada servicio solo se conecta a su base. Las flechas de Kafka indican que el servicio publica (desde su outbox) y consume.

## Despliegue

```mermaid
flowchart TB
    subgraph local["Local: docker compose up (solo datos ficticios)"]
        direction LR
        l_gw["gateway<br/>único puerto publicado: 8080"]
        l_svcs["identity, scheduling,<br/>clinicalrecord, audit<br/>(un contenedor cada uno)"]
        l_pg[("postgres 18<br/>bases identity, scheduling,<br/>clinicalrecord, audit y keycloak")]
        l_kc["keycloak<br/>start-dev + import del realm"]
        l_k[["kafka<br/>un nodo KRaft"]]
        l_sr["schema-registry"]
        l_init["kafka-init<br/>crea los topics y termina"]
        l_obs["perfil observability:<br/>otel-collector, tempo,<br/>prometheus, grafana"]
        l_gw --> l_svcs
        l_svcs --> l_pg
        l_svcs --> l_k
        l_svcs --> l_sr
        l_sr --> l_k
        l_init --> l_k
        l_kc --> l_pg
        l_svcs -.-> l_obs
    end

    subgraph prod["Producción (proveedor, región y orquestador pendientes)"]
        direction LR
        ing["Ingress / balanceador<br/>TLS y WAF"]
        p_gw["gateway x2"]
        p_svcs["servicios x2 cada uno<br/>mTLS entre servicios<br/>(malla o certificados de la plataforma)"]
        p_pg1[("PostgreSQL gestionado A<br/>bases identity y scheduling")]
        p_pg2[("PostgreSQL gestionado B<br/>base clinicalrecord")]
        p_pg3[("PostgreSQL gestionado C<br/>base audit")]
        p_k[["Kafka: 3 brokers o servicio gestionado<br/>TLS, SASL o mTLS, ACL"]]
        p_sr["Schema Registry x2<br/>con autenticación"]
        p_kc["Keycloak en clúster<br/>con su base"]
        p_kms["KMS<br/>una identidad IAM por servicio"]
        p_sm["Gestor de secretos"]
        worm[("Almacenamiento WORM<br/>puntos de control de auditoría")]
        bkp[("Respaldos cifrados<br/>segunda ubicación")]
        p_obs["Colector, Tempo,<br/>Prometheus, Grafana y logs"]
        ing --> p_gw
        ing --> p_kc
        p_gw --> p_svcs
        p_svcs --> p_pg1
        p_svcs --> p_pg2
        p_svcs --> p_pg3
        p_svcs --> p_k
        p_svcs --> p_sr
        p_svcs --> p_kms
        p_sm -.->|"variables de entorno al arrancar"| p_svcs
        p_pg1 --> bkp
        p_pg2 --> bkp
        p_pg3 --> bkp
        p_svcs -->|"audit"| worm
        p_svcs -.-> p_obs
    end
```

## Clases

### `identity`

```mermaid
classDiagram
    direction LR
    class UserAccount {
        +UUID id
        +String keycloakSubject
        +BaseProfile baseProfile
        +AccountStatus status
        +long version
        +changeBaseProfile(BaseProfile profile, UUID changedBy) void
        +disable(UUID by) void
    }
    class BaseProfile {
        <<enumeration>>
        PATIENT
        PHYSICIAN
        ADMINISTRATIVE
        ADMINISTRATOR
    }
    class RoleGrant {
        +UUID id
        +Role role
        +GrantOrigin origin
        +GrantScope scope
        +Validity validity
        +UUID grantedBy
        +String reason
        +Revocation revocation
        +long version
        +isActiveAt(Instant at) boolean
        +revoke(UUID by, String reason, Instant at) void
    }
    class GrantScope {
        <<value>>
        +ScopeType type
        +UUID siteId
    }
    class RoleGrantService {
        <<service>>
        +grant(ActorContext actor, UUID userId, GrantRoleCommand cmd) RoleGrantView
        +revoke(ActorContext actor, UUID grantId, String reason) RoleGrantView
    }
    class RoleCompatibility {
        <<policy>>
        +isAllowed(BaseProfile base, Role additional) boolean
    }
    class Patient {
        +UUID id
        +Run run
        +PersonName name
        +LocalDate birthDate
        +ContactInfo contact
        +PatientStatus status
    }
    class Run {
        <<value>>
        +String normalized
        +of(String raw) Run
    }
    class Practitioner {
        +UUID id
        +Run run
        +String displayName
        +String registrationNumber
    }
    class PractitionerRole {
        +UUID id
        +UUID siteId
        +UUID specialtyId
        +Validity activePeriod
    }
    class Site {
        +UUID id
        +String code
        +ZoneId timeZone
    }
    class Specialty {
        +UUID id
        +String code
    }
    class IdentityEvents {
        <<component>>
        +userAccountChanged(UserAccount account) void
        +roleGrantChanged(RoleGrant grant) void
        +patientChanged(Patient patient) void
    }
    class CareRelationshipProjection {
        <<projection>>
        +isTreating(UUID practitionerId, UUID patientId, Instant at) boolean
    }
    class AppointmentProjection {
        <<projection>>
        +hasAppointmentAtSites(UUID patientId, Set~UUID~ siteIds) boolean
    }
    UserAccount --> BaseProfile
    UserAccount "1" --> "1..*" RoleGrant : tiene
    UserAccount "1" --> "0..1" Patient : es
    UserAccount "1" --> "0..1" Practitioner : es
    RoleGrant --> GrantScope
    RoleGrantService ..> RoleCompatibility
    RoleGrantService ..> RoleGrant
    RoleGrantService ..> IdentityEvents : escribe en el outbox
    Practitioner "1" --> "1..*" PractitionerRole
    PractitionerRole --> Site
    PractitionerRole --> Specialty
    Patient --> Run
    Practitioner --> Run
```

`IdentityEvents` escribe en el outbox, en la misma transacción, el estado completo de lo que cambió. `CareRelationshipProjection` es la réplica local de `vitacore.clinicalrecord.care-relationship.v1` que usa la política de acceso de `identity` para el alcance `TREATING`. `AppointmentProjection` (réplica mínima de `vitacore.scheduling.appointment.v1`) le permite evaluar el alcance `LOOKUP`: el paciente tiene una hora en una sede del usuario.

### Contexto del actor, decisión de acceso y cifrado (`platform-security` y `platform-crypto`)

```mermaid
classDiagram
    direction LR
    class ActorContext {
        <<record>>
        +UUID userId
        +BaseProfile baseProfile
        +List~ActiveGrant~ grants
        +Optional~UUID~ patientId
        +Optional~UUID~ practitionerId
        +int acr
        +String clientId
        +Set~String~ tokenScopes
        +UUID requestId
        +hasStaffRole() boolean
    }
    class ActiveGrant {
        <<record>>
        +UUID grantId
        +Role role
        +ScopeType scopeType
        +UUID siteId
    }
    class ActorContextLoader {
        <<component>>
        +load(Jwt token) ActorContext
    }
    class AccessProjection {
        <<projection>>
        +findAccount(UUID userId) Optional~AccountRow~
        +activeGrants(UUID userId, Instant at) List~ActiveGrant~
    }
    class ProjectionFreshness {
        <<component>>
        +lastHeartbeatAt() Instant
        +isStale(Instant now) boolean
    }
    class AccessPolicy {
        <<interface>>
        +decide(ActorContext actor, Action action, ResourceRef ref) AccessDecision
    }
    class ResourceRef {
        <<record>>
        +String resourceType
        +UUID resourceId
        +UUID patientId
        +UUID siteId
        +UUID practitionerId
        +UUID authorId
    }
    class AccessDecision {
        <<record>>
        +boolean permitted
        +String reasonCode
        +PurposeOfUse purposeOfUse
        +UUID matchedGrantId
    }
    class FieldCipher {
        <<interface>>
        +encrypt(KeyPurpose purpose, byte[] plaintext, String aad) byte[]
        +decrypt(KeyPurpose purpose, byte[] ciphertext, String aad) byte[]
    }
    class BlindIndexer {
        <<interface>>
        +index(String normalizedValue) BlindIndex
    }
    ActorContext "1" --> "*" ActiveGrant
    ActorContextLoader ..> AccessProjection
    ActorContextLoader ..> ProjectionFreshness
    ActorContextLoader ..> ActorContext
    AccessPolicy ..> ActorContext
    AccessPolicy ..> ResourceRef
    AccessPolicy ..> AccessDecision
```

En `identity`, `ActorContextLoader` lee sus propias tablas en vez de la proyección. Cada servicio implementa su `AccessPolicy` con su matriz ([permisos](permisos.md)).

### Mensajería y auditoría local (`platform-messaging` y `platform-audit`)

```mermaid
classDiagram
    direction LR
    class OutboxWriter {
        <<component>>
        +append(String topic, String key, SpecificRecord event) void
    }
    class OutboxRelay {
        <<scheduled>>
        +publishPending() int
    }
    class InboxGuard {
        <<component>>
        +firstTime(String consumer, UUID eventId) boolean
    }
    class ProjectionUpdater {
        <<component>>
        +applyIfNewer(String table, UUID id, long version, Map values) boolean
    }
    class AuditRecorder {
        <<interface>>
        +record(AuditEntry entry) void
        +recordInNewTransaction(AuditEntry entry) void
    }
    class AuditEntry {
        <<record>>
        +AuditAction action
        +AuditOutcome outcome
        +String reasonCode
        +PurposeOfUse purposeOfUse
        +UUID actorUserId
        +List~Role~ actorRoles
        +String resourceType
        +UUID resourceId
        +UUID patientId
        +UUID siteId
        +List~String~ queryParamNames
        +UUID requestId
        +Instant occurredAt
    }
    class SourceCheckpointJob {
        <<scheduled>>
        +publishFor(LocalDate day) void
    }
    AuditRecorder ..> AuditEntry
    AuditRecorder ..> OutboxWriter : audit_outbox
    SourceCheckpointJob ..> OutboxWriter
    OutboxRelay ..> OutboxWriter : lee lo que escribe
```

`OutboxRelay` corre en una sola réplica por servicio (*advisory lock*) y publica en orden de `id` ([ADR-0011](../adr/0011-consistencia-outbox-y-proyecciones.md)).

### `scheduling`

```mermaid
classDiagram
    direction LR
    class Availability {
        +UUID id
        +UUID practitionerId
        +UUID siteId
        +UUID specialtyId
        +TimeRange period
        +int slotMinutes
        +AvailabilityStatus status
        +contains(TimeRange range) boolean
        +isAligned(Instant start) boolean
        +close(UUID by) void
    }
    class Appointment {
        +UUID id
        +UUID patientId
        +UUID practitionerId
        +UUID siteId
        +UUID specialtyId
        +UUID availabilityId
        +TimeRange period
        +AppointmentStatus status
        +long version
        +reschedule(TimeRange newPeriod, UUID by) AppointmentChange
        +cancel(CancellationReason reason, UUID by) AppointmentChange
        +markArrived(UUID by) AppointmentChange
        +markNoShow(UUID by) AppointmentChange
        +markFulfilled(UUID encounterId) AppointmentChange
    }
    class AppointmentStatus {
        <<enumeration>>
        BOOKED
        ARRIVED
        FULFILLED
        CANCELLED
        NOSHOW
        ENTERED_IN_ERROR
    }
    class AppointmentChange {
        +ChangeType type
        +AppointmentStatus fromStatus
        +AppointmentStatus toStatus
        +TimeRange fromPeriod
        +TimeRange toPeriod
        +UUID changedBy
        +Instant changedAt
    }
    class TimeRange {
        <<value>>
        +Instant start
        +Instant end
        +overlaps(TimeRange other) boolean
    }
    class AppointmentService {
        <<service>>
        +book(ActorContext actor, BookCommand cmd) AppointmentView
        +reschedule(ActorContext actor, UUID id, RescheduleCommand cmd) AppointmentView
        +cancel(ActorContext actor, UUID id, CancelCommand cmd) AppointmentView
        +find(ActorContext actor, UUID id) AppointmentView
    }
    class SlotCalculator {
        <<service>>
        +freeSlots(UUID practitionerId, TimeRange window) List~Slot~
    }
    class SchedulingAccessPolicy {
        <<policy>>
    }
    class DirectoryProjection {
        <<projection>>
        +isPractitionerActiveAt(UUID practitionerId, UUID siteId, Instant at) boolean
        +siteZone(UUID siteId) ZoneId
    }
    class PatientStatusProjection {
        <<projection>>
        +isActive(UUID patientId) boolean
    }
    class EncounterRegisteredHandler {
        <<consumer>>
        +on(EncounterRegistered event) void
    }
    Availability "1" --> "*" Appointment : contiene
    Appointment --> AppointmentStatus
    Appointment "1" --> "*" AppointmentChange : historial
    Appointment --> TimeRange
    AppointmentService ..> SchedulingAccessPolicy
    AppointmentService ..> DirectoryProjection
    AppointmentService ..> PatientStatusProjection
    AppointmentService ..> Appointment
    SlotCalculator ..> Availability
    EncounterRegisteredHandler ..> Appointment : markFulfilled
    SchedulingAccessPolicy ..|> AccessPolicy
```

### `clinicalrecord`

```mermaid
classDiagram
    direction LR
    class ClinicalRecord {
        +UUID id
        +UUID patientId
        +Instant lastEntryAt
        +Instant retainUntil
        +openEncounter(UUID appointmentId, UUID practitionerId, UUID siteId) Encounter
    }
    class Encounter {
        +UUID id
        +UUID appointmentId
        +UUID practitionerId
        +UUID siteId
        +TimeRange period
        +EncounterStatus status
        +EncounterNote note
        +addEntry(ClinicalEntry entry) void
        +complete(Instant at) void
        +markEnteredInError(UUID by) void
    }
    class ClinicalEntry {
        <<abstract>>
        +UUID id
        +EntryStatus status
        +UUID authorPractitionerId
        +Instant recordedAt
        +UUID supersedesId
        +boolean restrictedFromPatient
        +amend(ClinicalEntry replacement) void
        +markEnteredInError(UUID by) void
    }
    class Diagnosis
    class Instruction
    class Prescription
    class MedicalHistoryItem
    class Observation
    class Consent {
        +ConsentType type
        +ConsentDecision decision
        +UUID recordedBy
    }
    class CareRelationship {
        +UUID practitionerId
        +UUID patientId
        +List~TimeRange~ activePeriods
        +long version
        +isActiveAt(Instant at) boolean
    }
    class CareRelationshipCalculator {
        <<service>>
        +recompute(UUID practitionerId, UUID patientId) CareRelationship
    }
    class AppointmentProjection {
        <<projection>>
        +relevantFor(UUID practitionerId, UUID patientId) List~AppointmentRow~
    }
    class SchedulingClient {
        <<http client>>
        +findAppointment(UUID appointmentId) AppointmentSnapshot
    }
    class ClinicalRecordService {
        <<service>>
        +registerEncounter(ActorContext actor, RegisterEncounterCommand cmd) EncounterView
        +readRecord(ActorContext actor, UUID patientId, RecordQuery query) RecordView
    }
    class ClinicalAccessPolicy {
        <<policy>>
    }
    ClinicalRecord "1" --> "*" Encounter
    ClinicalRecord "1" --> "*" ClinicalEntry
    ClinicalRecord "1" --> "*" Consent
    Encounter "1" --> "*" ClinicalEntry : origina
    ClinicalEntry <|-- Diagnosis
    ClinicalEntry <|-- Instruction
    ClinicalEntry <|-- Prescription
    ClinicalEntry <|-- MedicalHistoryItem
    ClinicalEntry <|-- Observation
    ClinicalRecordService ..> ClinicalAccessPolicy
    ClinicalRecordService ..> SchedulingClient : al registrar una atención
    ClinicalRecordService ..> CareRelationshipCalculator
    CareRelationshipCalculator ..> AppointmentProjection
    CareRelationshipCalculator ..> CareRelationship
    ClinicalAccessPolicy ..> CareRelationship
    ClinicalAccessPolicy ..|> AccessPolicy
```

`CareRelationship` es un dato propio de `clinicalrecord`: se recalcula cuando llega un evento de hora o cuando se registra una atención, y se publica en `vitacore.clinicalrecord.care-relationship.v1`.

### `audit`

```mermaid
classDiagram
    direction LR
    class AuditIngestor {
        <<consumer>>
        +on(AccessAudited event) void
    }
    class AuditEvent {
        +long id
        +UUID eventId
        +String sourceService
        +Instant occurredAt
        +Instant recordedAt
        +AuditAction action
        +AuditOutcome outcome
        +byte[] rowHmac
        +int hmacKeyId
    }
    class AuditAction {
        <<enumeration>>
        CREATE
        READ
        UPDATE
        SEARCH
        EXECUTE
        EXPORT
    }
    class AuditOutcome {
        <<enumeration>>
        PERMIT
        DENY
        ERROR
    }
    class AuditIntegrityService {
        <<service>>
        +hmacOf(AuditEvent event) byte[]
        +buildDailyCheckpoint(LocalDate day) AuditCheckpoint
        +verify(LocalDate day) VerificationResult
    }
    class AuditCheckpoint {
        +LocalDate day
        +long eventCount
        +byte[] eventsDigest
        +byte[] previousDigest
        +byte[] checkpointHmac
    }
    class SourceReconciler {
        <<service>>
        +onCheckpoint(AuditSourceCheckpoint checkpoint) void
        +reconcile(String source, LocalDate day) ReconciliationStatus
    }
    class AuditQueryService {
        <<service>>
        +search(ActorContext actor, AuditSearch criteria) AuditPage
        +freshnessBySource() Map~String, Instant~
    }
    AuditIngestor ..> AuditIntegrityService
    AuditIngestor ..> AuditEvent : INSERT ON CONFLICT DO NOTHING
    AuditEvent --> AuditAction
    AuditEvent --> AuditOutcome
    AuditIntegrityService ..> AuditCheckpoint
    SourceReconciler ..> AuditEvent
    AuditQueryService ..> AuditEvent
```

`AuditQueryService` registra cada consulta en `audit_event` en la misma transacción (sin Kafka) e informa la frescura por fuente.

## Máquina de estados de la Hora

```mermaid
stateDiagram-v2
    [*] --> BOOKED : reservar
    BOOKED --> BOOKED : reprogramar (mismo id, version + 1)
    BOOKED --> CANCELLED : cancelar (código de motivo)
    BOOKED --> ARRIVED : registrar llegada
    BOOKED --> NOSHOW : registrar inasistencia
    ARRIVED --> FULFILLED : atención registrada (evento EncounterRegistered)
    BOOKED --> ENTERED_IN_ERROR : anular por error
    ARRIVED --> ENTERED_IN_ERROR : anular por error
    CANCELLED --> [*]
    NOSHOW --> [*]
    FULFILLED --> [*]
    ENTERED_IN_ERROR --> [*]
```

| Estado | `Appointment.status` en FHIR R5 | Cuenta para el choque de horario | Quién lo provoca (según la [matriz](permisos.md)) |
| --- | --- | --- | --- |
| `BOOKED` | `booked` | Sí | Paciente (propia), médico (propia agenda), administrativo o jefe de sede (sede) |
| `ARRIVED` | `arrived` | Sí | Administrativo, jefe de sede o médico |
| `FULFILLED` | `fulfilled` | Sí | `scheduling`, al consumir `EncounterRegistered` (saga) |
| `CANCELLED` | `cancelled` | No (libera el bloque) | Igual que `BOOKED` |
| `NOSHOW` | `noshow` | No | Administrativo, jefe de sede o médico |
| `ENTERED_IN_ERROR` | `entered-in-error` | No | Jefe de sede (propuesta) |

Cada transición publica el estado completo de la hora en `vitacore.scheduling.appointment.v1`. Plazos mínimos para reprogramar o cancelar y si un paciente puede hacerlo a menos de N horas del inicio: pendiente de ✅requisitos.

## Secuencias

Las respuestas vuelven al cliente a través del gateway; para simplificar, los diagramas las dibujan directo. Cada servicio vuelve a validar el JWT que reenvía el gateway.

### Reservar una hora

```mermaid
sequenceDiagram
    autonumber
    actor P as Paciente
    participant GW as gateway
    participant SVC as scheduling AppointmentService
    participant CTX as ActorContextLoader
    participant POL as SchedulingAccessPolicy
    participant AUD as AuditRecorder
    participant DB as PostgreSQL scheduling
    participant REL as Relay del outbox
    participant K as Kafka
    participant CR as clinicalrecord

    P->>GW: POST /api/v1/appointments (Bearer JWT, availabilityId, inicio)
    GW->>GW: valida firma, iss, aud y exp, y genera X-Request-Id
    GW->>SVC: reenvía con el mismo Authorization
    SVC->>CTX: contexto del actor (sub del token)
    CTX->>DB: proyección de acceso (cuenta y otorgamientos vigentes) y frescura
    CTX-->>SVC: ActorContext (PATIENT, patientId)
    SVC->>POL: decide(actor, CREATE, hora del propio paciente)
    POL-->>SVC: PERMIT (OWN)
    Note over SVC,DB: una transacción
    SVC->>DB: SELECT availability FOR SHARE y profesional activo en la proyección de directorio
    SVC->>AUD: record(CREATE, PERMIT)
    AUD->>DB: INSERT messaging.audit_outbox
    SVC->>DB: INSERT appointment (EXCLUDE por profesional)
    alt choque de horario (SQLSTATE 23P01)
        DB-->>SVC: exclusion_violation
        SVC->>SVC: rollback
        SVC->>AUD: recordInNewTransaction(CREATE, ERROR, APPOINTMENT_SLOT_TAKEN)
        SVC-->>P: 409 APPOINTMENT_SLOT_TAKEN
    else reserva aceptada
        SVC->>DB: INSERT appointment_change y outbox_event (AppointmentBooked)
        SVC->>DB: COMMIT
        SVC-->>P: 201 Created
    end
    Note over REL,CR: después del commit, asíncrono
    REL->>DB: filas sin publicar, en orden de id
    REL->>K: AppointmentBooked (clave appointmentId) y AccessAudited
    REL->>DB: UPDATE published_at
    K-->>CR: AppointmentBooked
    CR->>CR: proyección de horas si la versión es mayor y recálculo de la relación tratante
```

### Reprogramar una hora

```mermaid
sequenceDiagram
    autonumber
    actor A as Administrativo
    participant SVC as scheduling AppointmentService
    participant POL as SchedulingAccessPolicy
    participant AUD as AuditRecorder
    participant DB as PostgreSQL scheduling

    A->>SVC: POST /api/v1/appointments/{id}/reschedule (nuevo inicio, If-Match version)
    Note over SVC,DB: una transacción
    SVC->>DB: SELECT appointment FOR UPDATE
    SVC->>POL: decide(actor, UPDATE, hora de su sede)
    alt fuera de su sede
        POL-->>SVC: DENY (DENY_OUT_OF_SCOPE)
        SVC->>AUD: recordInNewTransaction(UPDATE, DENY)
        SVC-->>A: 403 ACCESS_DENIED
    else permitido
        POL-->>SVC: PERMIT (SITE)
        SVC->>SVC: valida estado BOOKED, version y plazo
        SVC->>DB: SELECT availability FOR SHARE (contiene el nuevo periodo)
        SVC->>AUD: record(UPDATE, PERMIT)
        SVC->>DB: UPDATE appointment SET period, version = version + 1
        alt choque de horario
            DB-->>SVC: 23P01
            SVC-->>A: 409 APPOINTMENT_SLOT_TAKEN
        else sin choque
            SVC->>DB: INSERT appointment_change y outbox_event (AppointmentRescheduled)
            SVC->>DB: COMMIT
            SVC-->>A: 200 OK
        end
    end
```

### Cancelar una hora

```mermaid
sequenceDiagram
    autonumber
    actor P as Paciente
    participant SVC as scheduling AppointmentService
    participant POL as SchedulingAccessPolicy
    participant AUD as AuditRecorder
    participant DB as PostgreSQL scheduling

    P->>SVC: POST /api/v1/appointments/{id}/cancel (reasonCode PATIENT_REQUEST)
    Note over SVC,DB: una transacción
    SVC->>DB: SELECT appointment FOR UPDATE
    SVC->>POL: decide(actor, UPDATE, hora)
    POL-->>SVC: PERMIT (OWN)
    SVC->>SVC: valida estado BOOKED y plazo mínimo
    SVC->>AUD: record(UPDATE, PERMIT)
    SVC->>DB: UPDATE appointment SET status CANCELLED, cancellation_reason
    SVC->>DB: INSERT appointment_change y outbox_event (AppointmentCancelled)
    SVC->>DB: COMMIT
    Note over DB: el bloque queda libre porque EXCLUDE solo considera estados activos
    SVC-->>P: 200 OK
```

### Registrar una atención (saga atención → hora)

```mermaid
sequenceDiagram
    autonumber
    actor M as Médico
    participant SVC as clinicalrecord ClinicalRecordService
    participant SCH as scheduling (HTTP)
    participant POL as ClinicalAccessPolicy
    participant CIP as FieldCipher
    participant AUD as AuditRecorder
    participant DB as PostgreSQL clinicalrecord
    participant K as Kafka
    participant SS as scheduling (consumidor)

    M->>SVC: POST /api/v1/patients/{patientId}/encounters (JWT con acr 2)
    SVC->>SCH: GET /api/v1/appointments/{id} con el token del médico
    alt scheduling no responde o el circuito está abierto
        SCH--xSVC: error o tiempo agotado (2 s, 2 reintentos)
        SVC->>AUD: recordInNewTransaction(CREATE, ERROR, DEPENDENCY_UNAVAILABLE)
        SVC-->>M: 503 DEPENDENCY_UNAVAILABLE
    else hora ARRIVED del mismo profesional y sede
        SCH-->>SVC: hora (scheduling autorizó por SELF y auditó la lectura)
        SVC->>POL: decide(actor, CREATE, Encounter del paciente)
        POL->>POL: prohibiciones (el paciente no es el propio médico)
        POL->>DB: relación tratante vigente (tabla propia)
        POL-->>SVC: PERMIT (TREATING, propósito TREAT)
        Note over SVC,DB: una transacción
        SVC->>AUD: record(CREATE, PERMIT, Encounter)
        AUD->>DB: INSERT messaging.audit_outbox
        SVC->>CIP: encrypt(clinical, contenido, aad)
        CIP-->>SVC: payload_enc
        SVC->>DB: INSERT encounter y clinical_entry, UPDATE clinical_record y care_relationship
        SVC->>DB: INSERT outbox_event (EncounterRegistered y CareRelationshipChanged)
        SVC->>DB: COMMIT
        alt falla la auditoría o el commit
            SVC-->>M: 503 AUDIT_UNAVAILABLE (no se guarda nada)
        else correcto
            SVC-->>M: 201 Created
        end
    end
    Note over K,SS: después del commit, asíncrono
    K-->>SS: EncounterRegistered
    SS->>SS: inbox (eventId) y, en una transacción, hora ARRIVED a FULFILLED y outbox AppointmentStatusChanged
    alt la hora ya no está en ARRIVED
        SS->>SS: outbox AppointmentFulfillmentRejected y alerta (sin compensación: la atención es un hecho clínico)
    end
```

### Acceso denegado a una ficha ajena, con auditoría

```mermaid
sequenceDiagram
    autonumber
    actor U as Médico sin relación tratante
    participant GW as gateway
    participant FHIR as clinicalrecord RestfulServer
    participant SVC as ClinicalRecordService
    participant POL as ClinicalAccessPolicy
    participant AUD as AuditRecorder
    participant DB as PostgreSQL clinicalrecord
    participant MET as Micrometer
    participant K as Kafka
    participant AS as audit

    U->>GW: GET /fhir/r5/Encounter?patient={id} (JWT)
    GW->>FHIR: ruta Encounter hacia clinicalrecord
    FHIR->>SVC: readRecord(actor, patientId, query)
    SVC->>POL: decide(actor, SEARCH, ficha del paciente)
    POL-->>SVC: DENY (DENY_NO_CARE_RELATIONSHIP)
    SVC->>AUD: recordInNewTransaction(SEARCH, DENY, nombres de parámetros sin valores)
    alt auditoría registrada
        AUD->>DB: INSERT messaging.audit_outbox y COMMIT
        SVC->>MET: vitacore.access.decisions (DENY, motivo, tipo de recurso)
        SVC-->>FHIR: AccessDeniedException
        FHIR-->>U: 403 OperationOutcome ACCESS_DENIED
    else la auditoría falla
        AUD-->>SVC: excepción
        SVC->>MET: vitacore.audit.write.failures
        FHIR-->>U: 503 OperationOutcome AUDIT_UNAVAILABLE
    end
    Note over U,DB: en ningún caso se leen datos clínicos
    Note over K,AS: asíncrono, después del commit del evento
    K-->>AS: AccessAudited
    AS->>AS: INSERT audit_event ON CONFLICT DO NOTHING, con HMAC de la fila
```

### Asignar un rol adicional y propagarlo

```mermaid
sequenceDiagram
    autonumber
    actor AD as Administrador
    participant SVC as identity RoleGrantService
    participant CMP as RoleCompatibility
    participant CIP as FieldCipher
    participant AUD as AuditRecorder
    participant DB as PostgreSQL identity
    participant K as Kafka
    participant SC as scheduling (proyección de acceso)
    actor MD as Médico que recibe el rol

    AD->>SVC: POST /api/v1/users/{userId}/role-grants (SITE_MANAGER, sede, desde, hasta, motivo)
    SVC->>SVC: exige acr 2, actor ADMINISTRATOR y que no sea a sí mismo
    SVC->>CMP: isAllowed(PHYSICIAN, SITE_MANAGER)
    CMP-->>SVC: true
    SVC->>SVC: sede activa y vigencia de 12 meses o menos
    Note over SVC,DB: una transacción
    SVC->>AUD: record(CREATE, PERMIT, RoleGrant, sede)
    SVC->>CIP: encrypt(identity-pii, motivo, aad)
    SVC->>DB: INSERT role_grant (EXCLUDE sin superposición)
    alt ya existe un otorgamiento vigente que se superpone
        DB-->>SVC: 23P01
        SVC->>AUD: recordInNewTransaction(CREATE, ERROR, ROLE_GRANT_OVERLAP)
        SVC-->>AD: 409 ROLE_GRANT_OVERLAP
    else creado
        SVC->>DB: INSERT outbox_event (RoleGranted, estado completo y sin motivo)
        SVC->>DB: COMMIT
        SVC-->>AD: 201 Created
    end
    Note over K,SC: el relay publica en vitacore.identity.access.v1 (una partición)
    K-->>SC: RoleGranted (clave grant:id)
    SC->>SC: upsert en projection.access_role_grant si la versión es mayor
    MD->>SC: siguiente petición como jefe de sede (JWT con acr 2)
    SC->>SC: proyección fresca (último latido hace menos de 60 s) y otorgamiento vigente
    SC-->>MD: permitido por SITE
    Note over MD,SC: una revocación sigue el mismo camino (objetivo p99 menor a 5 s)
```

### Frescura de la proyección de acceso

```mermaid
sequenceDiagram
    autonumber
    participant HB as identity (latido cada 10 s)
    participant K as Kafka
    participant C as consumidor de scheduling
    participant DB as PostgreSQL scheduling
    actor U as Personal (administrativo)
    participant SVC as scheduling

    loop cada 10 s
        HB->>K: AccessHeartbeat (vía outbox y relay, mismo topic que los otorgamientos)
        K-->>C: AccessHeartbeat
        C->>DB: UPDATE projection.watermark SET last_heartbeat_at
    end
    U->>SVC: petición con permiso de personal
    SVC->>DB: último latido
    alt último latido hace 60 s o menos
        SVC->>SVC: decide con la proyección
    else proyección atrasada (identity, relay, Kafka o consumidor detenidos)
        SVC->>SVC: DENY_AUTHZ_STALE, auditado en audit_outbox
        SVC-->>U: 503 AUTHZ_DATA_STALE (con Retry-After)
    end
    Note over U,SVC: los permisos OWN del paciente no dependen del latido
```

### Auditoría con Kafka caído

```mermaid
sequenceDiagram
    autonumber
    actor U as Médico con relación tratante
    participant SVC as clinicalrecord
    participant DB as PostgreSQL clinicalrecord
    participant REL as Relay del outbox
    participant K as Kafka
    participant AS as audit
    participant AL as Alertas

    U->>SVC: lee la ficha de su paciente
    Note over SVC,DB: una transacción
    SVC->>DB: INSERT messaging.audit_outbox (READ, PERMIT)
    SVC->>DB: lectura de la ficha y COMMIT
    SVC-->>U: 200 OK (el acceso no depende de Kafka)
    REL->>K: publica AccessAudited
    K--xREL: broker no disponible
    REL->>REL: reintenta con espera exponencial, la fila sigue sin published_at
    AL->>AL: alerta si la fila sin publicar más antigua supera 5 min
    Note over REL,K: Kafka vuelve
    REL->>K: publica el backlog en orden de id
    REL->>DB: UPDATE published_at
    K-->>AS: AccessAudited
    AS->>AS: INSERT audit_event ON CONFLICT DO NOTHING
    Note over AS: mientras tanto, las consultas del auditor informan la frescura por fuente
```

### Conciliación diaria de la auditoría

```mermaid
sequenceDiagram
    autonumber
    participant SRC as servicio fuente (00:10 UTC)
    participant SDB as su base
    participant K as Kafka
    participant AS as audit
    participant ADB as base audit
    participant OP as Operación

    SRC->>SDB: cantidad y SHA-256 de los eventId del día anterior en audit_outbox
    SRC->>SDB: INSERT outbox_event (AuditSourceCheckpoint)
    SDB-->>K: el relay lo publica en vitacore.audit.source-checkpoint.v1
    K-->>AS: AuditSourceCheckpoint
    AS->>ADB: guarda el punto de control como PENDING
    Note over AS: espera 15 min para que terminen de llegar los eventos del día
    AS->>ADB: cantidad y resumen de lo ingerido de esa fuente y ese día
    alt coinciden
        AS->>ADB: MATCHED
    else no coinciden
        AS->>ADB: MISMATCH y alerta
        OP->>SDB: procedimiento aprobado que reinicia published_at de ese día
        SDB-->>K: el relay reenvía los eventos
        K-->>AS: duplicados descartados y faltantes insertados
        AS->>ADB: nueva comparación
    end
```
