# Diagramas UML

> Estado: **borrador técnico**, pendiente de ✅arquitectura. Los diagramas están en Mermaid y se ven directamente en GitHub. Los nombres de clase son propuestas en inglés y siguen el [glosario](../../GLOSSARY.md). El esquema físico está en el [modelo de datos](modelo-datos.md).

## Componentes

```mermaid
flowchart LR
    subgraph clients["Clientes"]
        web["Cliente web de demo (opcional)"]
        fhirc["Cliente FHIR o SMART"]
        coll["Colección de pruebas de la API"]
    end

    subgraph app["Aplicación vitacore-health (Spring Boot 4.2, Java 21)"]
        direction TB
        subgraph platform["platform"]
            sec["Cadena de Spring Security<br/>(resource server JWT, acr, scopes)"]
            rest["API REST /api/v1"]
            fhir["HAPI RestfulServer /fhir/r5<br/>(validación, CapabilityStatement)"]
            crypto["FieldCipher y BlindIndexer (Tink)"]
            obs["Actuator y Micrometer<br/>(puerto de gestión)"]
        end
        identity["identity"]
        scheduling["scheduling"]
        clinical["clinicalrecord"]
        audit["audit"]
    end

    pg[("PostgreSQL 18<br/>esquemas identity, scheduling,<br/>clinicalrecord, audit")]
    kc["Keycloak 26.8<br/>realm vitacore"]
    kms["KMS<br/>(KEK de los juegos de claves)"]
    prom["Prometheus"]
    graf["Grafana"]

    clients -->|"HTTPS + Bearer JWT"| sec
    sec --> rest
    sec --> fhir
    rest --> identity
    rest --> scheduling
    rest --> clinical
    fhir --> identity
    fhir --> scheduling
    fhir --> clinical
    fhir --> audit
    scheduling --> identity
    clinical --> identity
    clinical --> scheduling
    identity --> audit
    scheduling --> audit
    clinical --> audit
    identity --> crypto
    scheduling --> crypto
    clinical --> crypto
    audit --> crypto
    app -->|"JDBC TLS"| pg
    sec -->|"JWKS"| kc
    crypto -->|"Decrypt al arrancar"| kms
    clients -->|"OIDC + PKCE"| kc
    prom -->|"scrape"| obs
    graf --> prom
```

## Despliegue

```mermaid
flowchart TB
    subgraph local["Local: docker compose up (solo datos ficticios)"]
        direction LR
        l_app["app<br/>perfil local"]
        l_kc["keycloak<br/>start-dev + import del realm"]
        l_pg[("postgres 18<br/>bases vitacore y keycloak")]
        l_prom["prometheus"]
        l_graf["grafana"]
        l_app --> l_pg
        l_kc --> l_pg
        l_app --> l_kc
        l_prom --> l_app
        l_graf --> l_prom
    end

    subgraph prod["Producción (proveedor y región pendientes)"]
        direction LR
        ing["Ingress / balanceador<br/>TLS y WAF"]
        p_app["app x2 o más<br/>perfil prod, sin estado"]
        p_kc["Keycloak en clúster<br/>MFA para personal"]
        p_kcdb[("PostgreSQL de Keycloak")]
        p_pg[("PostgreSQL gestionado<br/>primario + réplica, PITR")]
        bkp[("Respaldos cifrados<br/>segunda ubicación")]
        worm[("Almacenamiento WORM<br/>puntos de control de auditoría")]
        p_kms["KMS"]
        p_sm["Gestor de secretos"]
        p_obs["Prometheus, Grafana<br/>y logs centralizados"]
        ing --> p_app
        ing --> p_kc
        p_app --> p_pg
        p_kc --> p_kcdb
        p_app --> p_kms
        p_sm -.->|"variables de entorno al arrancar"| p_app
        p_pg --> bkp
        p_app --> worm
        p_obs --> p_app
    end
```

## Clases por módulo

### `identity`

```mermaid
classDiagram
    direction LR
    class UserAccount {
        +UUID id
        +String keycloakSubject
        +BaseProfile baseProfile
        +AccountStatus status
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
    class Role {
        <<enumeration>>
        PATIENT
        PHYSICIAN
        ADMINISTRATIVE
        SITE_MANAGER
        ADMINISTRATOR
        AUDITOR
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
        +grant(ActorContext actor, GrantRoleCommand cmd) RoleGrant
        +revoke(ActorContext actor, UUID grantId, String reason) void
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
        +String name
        +ZoneId timeZone
    }
    class Specialty {
        +UUID id
        +String code
        +String name
    }
    class IdentityApi {
        <<interface>>
        +loadActor(String keycloakSubject, TokenFacts token) ActorContext
        +findPatientByRun(ActorContext actor, String run) Optional~PatientSummary~
        +isPractitionerActiveAt(UUID practitionerId, UUID siteId, Instant at) boolean
    }
    UserAccount --> BaseProfile
    UserAccount "1" --> "1..*" RoleGrant : tiene
    UserAccount "1" --> "0..1" Patient : es
    UserAccount "1" --> "0..1" Practitioner : es
    RoleGrant --> Role
    RoleGrant --> GrantScope
    RoleGrantService ..> RoleCompatibility
    RoleGrantService ..> RoleGrant
    Practitioner "1" --> "1..*" PractitionerRole
    PractitionerRole --> Site
    PractitionerRole --> Specialty
    Patient --> Run
    Practitioner --> Run
```

### Contexto del actor y decisión de acceso (`platform`, usados por todos los módulos)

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
    AccessPolicy ..> ActorContext
    AccessPolicy ..> ResourceRef
    AccessPolicy ..> AccessDecision
```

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
        +markFulfilled() AppointmentChange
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
    }
    class SlotCalculator {
        <<service>>
        +freeSlots(UUID practitionerId, TimeRange window) List~Slot~
    }
    class SchedulingAccessPolicy {
        <<policy>>
    }
    class CareRelationshipQuery {
        <<interface>>
        +hasCareRelationship(UUID practitionerId, UUID patientId, Instant at) boolean
    }
    class SchedulingApi {
        <<interface>>
        +findAppointment(UUID id) Optional~AppointmentSummary~
        +markFulfilled(UUID appointmentId) void
    }
    Availability "1" --> "*" Appointment : contiene
    Appointment --> AppointmentStatus
    Appointment "1" --> "*" AppointmentChange : historial
    Appointment --> TimeRange
    Availability --> TimeRange
    AppointmentService ..> SchedulingAccessPolicy
    AppointmentService ..> Appointment
    SlotCalculator ..> Availability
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
    class Diagnosis {
        +Coding code
        +String text
    }
    class Instruction {
        +String text
    }
    class Prescription {
        +Coding medication
        +Dosage dosage
    }
    class MedicalHistoryItem {
        +HistoryCategory category
        +Coding code
    }
    class Observation {
        +Coding code
        +Quantity value
        +Instant effectiveAt
    }
    class Consent {
        +ConsentType type
        +ConsentDecision decision
        +UUID recordedBy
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
    ClinicalAccessPolicy ..> CareRelationshipQuery
    ClinicalAccessPolicy ..|> AccessPolicy
```

### `audit`

```mermaid
classDiagram
    direction LR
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
        +String clientId
        +String resourceType
        +UUID resourceId
        +UUID patientId
        +UUID siteId
        +List~String~ queryParamNames
        +UUID requestId
        +Instant occurredAt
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
    class AuditEvent {
        +long id
        +UUID eventId
        +Instant recordedAt
        +byte[] rowHmac
        +int hmacKeyId
    }
    class AuditIntegrityService {
        <<service>>
        +hmacOf(AuditEvent event) byte[]
        +buildDailyCheckpoint(LocalDate day) AuditCheckpoint
        +verify(LocalDate day) VerificationResult
    }
    class AuditQuery {
        <<interface>>
        +search(ActorContext actor, AuditSearch criteria) Page~AuditEventView~
    }
    class AuditCheckpoint {
        +LocalDate day
        +long eventCount
        +byte[] eventsDigest
        +byte[] previousDigest
        +byte[] checkpointHmac
    }
    AuditRecorder ..> AuditEntry
    AuditRecorder ..> AuditEvent : persiste
    AuditEntry --> AuditAction
    AuditEntry --> AuditOutcome
    AuditIntegrityService ..> AuditEvent
    AuditIntegrityService ..> AuditCheckpoint
    AuditQuery ..> AuditEvent
```

## Máquina de estados de la Hora

```mermaid
stateDiagram-v2
    [*] --> BOOKED : reservar
    BOOKED --> BOOKED : reprogramar (mismo id, version + 1)
    BOOKED --> CANCELLED : cancelar (código de motivo)
    BOOKED --> ARRIVED : registrar llegada
    BOOKED --> NOSHOW : registrar inasistencia
    ARRIVED --> FULFILLED : completar la atención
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
| `FULFILLED` | `fulfilled` | Sí | El sistema, al completar la atención |
| `CANCELLED` | `cancelled` | No (libera el bloque) | Igual que `BOOKED` |
| `NOSHOW` | `noshow` | No | Administrativo, jefe de sede o médico |
| `ENTERED_IN_ERROR` | `entered-in-error` | No | Jefe de sede (propuesta) |

Plazos mínimos para reprogramar o cancelar y si un paciente puede hacerlo a menos de N horas del inicio: pendiente de ✅requisitos.

## Secuencias

### Reservar una hora

```mermaid
sequenceDiagram
    autonumber
    actor P as Paciente
    participant SEC as Spring Security
    participant API as AppointmentController
    participant SVC as AppointmentService
    participant ID as IdentityApi
    participant POL as SchedulingAccessPolicy
    participant AUD as AuditRecorder
    participant DB as PostgreSQL

    P->>SEC: POST /api/v1/appointments (Bearer JWT, availabilityId, inicio)
    SEC->>SEC: valida firma, iss, aud y exp
    SEC->>API: petición autenticada
    API->>SVC: book(actor, BookCommand)
    SVC->>ID: loadActor(sub)
    ID-->>SVC: ActorContext (perfil PATIENT, patientId)
    SVC->>POL: decide(actor, CREATE, Appointment del propio paciente)
    POL-->>SVC: PERMIT (OWN)
    Note over SVC,DB: una transacción
    SVC->>DB: SELECT availability FOR SHARE (OPEN y contiene el periodo)
    SVC->>ID: isPractitionerActiveAt(profesional, sede, inicio)
    SVC->>AUD: record(CREATE, PERMIT)
    AUD->>DB: INSERT audit_event
    SVC->>DB: INSERT appointment (EXCLUDE por profesional)
    alt choque de horario (SQLSTATE 23P01)
        DB-->>SVC: exclusion_violation
        SVC->>SVC: rollback
        SVC->>AUD: recordInNewTransaction(CREATE, ERROR, APPOINTMENT_SLOT_TAKEN)
        SVC-->>API: SlotTakenException
        API-->>P: 409 APPOINTMENT_SLOT_TAKEN
    else reserva aceptada
        SVC->>DB: INSERT appointment_change (BOOKED)
        SVC->>DB: COMMIT
        SVC-->>API: AppointmentView
        API-->>P: 201 Created
    end
```

### Reprogramar una hora

```mermaid
sequenceDiagram
    autonumber
    actor A as Administrativo
    participant API as AppointmentController
    participant SVC as AppointmentService
    participant POL as SchedulingAccessPolicy
    participant AUD as AuditRecorder
    participant DB as PostgreSQL

    A->>API: POST /api/v1/appointments/{id}/reschedule (nuevo inicio, If-Match version)
    API->>SVC: reschedule(actor, id, cmd)
    Note over SVC,DB: una transacción
    SVC->>DB: SELECT appointment FOR UPDATE
    SVC->>POL: decide(actor, UPDATE, hora de su sede)
    alt fuera de su sede
        POL-->>SVC: DENY (DENY_OUT_OF_SCOPE)
        SVC->>AUD: recordInNewTransaction(UPDATE, DENY)
        API-->>A: 403 ACCESS_DENIED
    else permitido
        POL-->>SVC: PERMIT (SITE)
        SVC->>SVC: valida estado BOOKED, version y plazo
        SVC->>DB: SELECT availability FOR SHARE (contiene el nuevo periodo)
        SVC->>AUD: record(UPDATE, PERMIT)
        SVC->>DB: UPDATE appointment SET period, version = version + 1
        alt choque de horario
            DB-->>SVC: 23P01
            API-->>A: 409 APPOINTMENT_SLOT_TAKEN
        else sin choque
            SVC->>DB: INSERT appointment_change (RESCHEDULED, periodo anterior y nuevo)
            SVC->>DB: COMMIT
            API-->>A: 200 OK
        end
    end
```

### Cancelar una hora

```mermaid
sequenceDiagram
    autonumber
    actor P as Paciente
    participant API as AppointmentController
    participant SVC as AppointmentService
    participant POL as SchedulingAccessPolicy
    participant AUD as AuditRecorder
    participant DB as PostgreSQL

    P->>API: POST /api/v1/appointments/{id}/cancel (reasonCode PATIENT_REQUEST)
    API->>SVC: cancel(actor, id, cmd)
    Note over SVC,DB: una transacción
    SVC->>DB: SELECT appointment FOR UPDATE
    SVC->>POL: decide(actor, UPDATE, hora)
    POL-->>SVC: PERMIT (OWN)
    SVC->>SVC: valida estado BOOKED y plazo mínimo
    SVC->>AUD: record(UPDATE, PERMIT)
    SVC->>DB: UPDATE appointment SET status CANCELLED, cancellation_reason
    SVC->>DB: INSERT appointment_change (CANCELLED)
    SVC->>DB: COMMIT
    Note over DB: el bloque queda libre porque EXCLUDE solo considera estados activos
    API-->>P: 200 OK
```

### Registrar una atención en la ficha

```mermaid
sequenceDiagram
    autonumber
    actor M as Médico
    participant SEC as Spring Security
    participant SVC as ClinicalRecordService
    participant POL as ClinicalAccessPolicy
    participant SCH as SchedulingApi y CareRelationshipQuery
    participant CIP as FieldCipher
    participant AUD as AuditRecorder
    participant DB as PostgreSQL

    M->>SEC: POST /api/v1/patients/{patientId}/encounters (JWT con acr 2)
    SEC->>SVC: registerEncounter(actor, cmd con appointmentId y contenido)
    SVC->>SCH: findAppointment(appointmentId)
    SCH-->>SVC: hora ARRIVED, mismo profesional y sede
    SVC->>POL: decide(actor, CREATE, Encounter del paciente)
    POL->>POL: prohibiciones: ¿el paciente es el propio médico?
    POL->>SCH: hasCareRelationship(practitionerId, patientId, ahora)
    SCH-->>POL: true
    POL-->>SVC: PERMIT (TREATING, propósito TREAT)
    Note over SVC,DB: una transacción
    SVC->>AUD: record(CREATE, PERMIT, Encounter)
    AUD->>DB: INSERT audit_event
    SVC->>CIP: encrypt(clinical, contenido, aad)
    CIP-->>SVC: payload_enc
    SVC->>DB: INSERT encounter y clinical_entry (diagnóstico, indicaciones, receta)
    SVC->>DB: UPDATE clinical_record SET last_entry_at, retain_until
    SVC->>SCH: markFulfilled(appointmentId)
    SCH->>DB: UPDATE appointment SET status FULFILLED
    SVC->>DB: COMMIT
    alt falla la auditoría o el commit
        SVC-->>M: 503 AUDIT_UNAVAILABLE (no se guarda nada)
    else correcto
        SVC-->>M: 201 Created
    end
```

### Acceso denegado a una ficha ajena, con auditoría

```mermaid
sequenceDiagram
    autonumber
    actor U as Médico sin relación tratante
    participant SEC as Spring Security
    participant FHIR as HAPI RestfulServer
    participant PRV as EncounterResourceProvider
    participant SVC as ClinicalRecordService
    participant POL as ClinicalAccessPolicy
    participant AUD as AuditRecorder
    participant DB as PostgreSQL
    participant MET as Micrometer

    U->>SEC: GET /fhir/r5/Encounter?patient={id} (JWT)
    SEC->>SEC: scope user/Encounter.rs presente
    SEC->>FHIR: petición autenticada
    FHIR->>PRV: search(patient)
    PRV->>SVC: readRecord(actor, patientId, query)
    SVC->>POL: decide(actor, SEARCH, ficha del paciente)
    POL-->>SVC: DENY (DENY_NO_CARE_RELATIONSHIP)
    SVC->>AUD: recordInNewTransaction(SEARCH, DENY, parámetros sin valores)
    alt auditoría registrada
        AUD->>DB: INSERT audit_event y COMMIT
        SVC->>MET: vitacore.access.denied (motivo, tipo de recurso)
        SVC-->>FHIR: AccessDeniedException
        FHIR-->>U: 403 OperationOutcome ACCESS_DENIED
    else la auditoría falla
        AUD-->>SVC: excepción
        SVC->>MET: vitacore.audit.write.failures
        FHIR-->>U: 503 OperationOutcome AUDIT_UNAVAILABLE
    end
    Note over U,DB: en ningún caso se leen datos clínicos
```

### Asignar un rol adicional

```mermaid
sequenceDiagram
    autonumber
    actor AD as Administrador
    participant API as RoleGrantController
    participant SVC as RoleGrantService
    participant CMP as RoleCompatibility
    participant CIP as FieldCipher
    participant AUD as AuditRecorder
    participant DB as PostgreSQL
    actor MD as Médico que recibe el rol

    AD->>API: POST /api/v1/users/{userId}/role-grants (SITE_MANAGER, sede, desde, hasta, motivo)
    API->>SVC: grant(actor, cmd)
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
        API-->>AD: 409 ROLE_GRANT_OVERLAP
    else creado
        SVC->>DB: COMMIT
        API-->>AD: 201 Created
    end
    MD->>API: siguiente petición como jefe de sede (JWT con acr 2)
    Note over MD,API: sin caché de otorgamientos, el rol rige de inmediato
    Note over MD,API: y deja de regir en cuanto se revoca
```
