# FHIR en VitaCore

> Estado: **borrador técnico**, pendiente de ✅arquitectura. Decisión: [ADR-0004](../adr/0004-fhir-r5-con-hapi-fhir.md) (R5 con el servidor REST de HAPI FHIR 9.0). La autorización es la misma que en la API REST ([permisos](permisos.md)) y la auditoría también ([ADR-0012](../adr/0012-auditoria-fail-closed-distribuida.md)). Qué servicio expone cada recurso está en [Servidores y enrutamiento](#servidores-y-enrutamiento).

## Servidores y enrutamiento

- Versión FHIR **5.0.0 (R5)**. URL base pública **`/fhir/r5`**, en el gateway. La versión va en la ruta para poder añadir `/fhir/r4` (CL Core) sin romper clientes.
- Para el cliente hay **un solo servidor FHIR**. Por dentro, cada servicio de dominio tiene su propio `RestfulServer` de HAPI, registrado como servlet de Spring Boot (`ServletRegistrationBean`) con la librería `libs/platform-fhir` y `FhirContext.forR5Cached()`. Delante va la cadena de Spring Security del servicio: el servlet nunca recibe peticiones sin autenticar.
- El gateway enruta por el tipo de recurso, que es el primer segmento después de `/fhir/r5/`:

  | Servicio | Recursos |
  | --- | --- |
  | `identity` | `Patient`, `Practitioner`, `PractitionerRole`, `Location`, `Organization` |
  | `scheduling` | `Schedule`, `Slot`, `Appointment` |
  | `clinicalrecord` | `Encounter`, `Condition`, `Observation`, `MedicationRequest`, `AllergyIntolerance`, `CarePlan`, `Consent`, `Provenance` |
  | `audit` | `AuditEvent` |
  | `gateway` (estático) | `GET /fhir/r5/metadata` y `GET /fhir/r5/.well-known/smart-configuration` |

  Un tipo de recurso que no está en la tabla se responde en el gateway con 404 y un `OperationOutcome` (`FHIR_RESOURCE_TYPE_UNSUPPORTED`).
- Proveedores de recursos (`IResourceProvider`): son beans del servicio (en `cl.vitacore.<servicio>.fhir`), traducen entre la API de dominio y el modelo R5 y llaman al servicio de aplicación, que autoriza y audita. `platform-fhir` los reúne sin conocerlos.
- **Referencias entre servicios:** un recurso puede referenciar otro de otro servicio (por ejemplo, `Appointment.subject` = `Patient/<uuid>`). La referencia es relativa y la resuelve el cliente con una lectura más, que pasa por la autorización del servicio dueño.
- **Limitaciones por la separación en servicios (MVP):** no se admiten `_include`, `_revinclude` ni búsquedas encadenadas que crucen servicios (por ejemplo, `Appointment?patient.identifier=…`), ni `Bundle` de tipo `transaction` o `batch` con recursos de servicios distintos. Se rechazan con 400 y un `OperationOutcome` con código estable. `Patient/$everything` (fase 3 o 4) necesita componer datos de `identity`, `scheduling` y `clinicalrecord`: su diseño queda pendiente ([pendientes](../pending.md)).
- Solo JSON (`application/fhir+json`): XML se rechaza con 406, para reducir la superficie.
- Paginación sin estado con `_count` y `_offset` (máximo de 100 por página), para que funcione con varias réplicas sin afinidad de sesión. **Verificar en el spike** que HAPI 9 la soporta en el servidor plano.
- Interceptores: validación de peticiones (abajo) y traducción de excepciones a `OperationOutcome` con códigos estables. No se registra el `LoggingInterceptor` con cuerpos ni el resaltado HTML de respuestas.
- Las búsquedas que llevan identificadores de persona (por ejemplo, `identifier` con un RUN) solo se aceptan por `POST [base]/[tipo]/_search` con el cuerpo `application/x-www-form-urlencoded`, nunca en la URL.

## Mapeo dominio → recursos R5

Un despliegue de VitaCore sirve a un solo prestador institucional (propuesta, [pendientes](../pending.md)).

| Concepto del glosario | Recurso R5 | Servicio | Fase | Notas |
| --- | --- | --- | --- | --- |
| Prestador (la clínica) | `Organization` | `identity` | 2 | Uno por despliegue. RUT como identificador |
| Sede | `Location` | `identity` | 2 | `managingOrganization` = el prestador. Zona horaria en una extensión propia |
| Paciente | `Patient` | `identity` | 2 | RUN en `identifier` con el tipo de documento de CL Core. Segundo apellido con la extensión `SegundoApellido` de CL Core |
| Profesional | `Practitioner` | `identity` | 2 | RUN y número de registro profesional en `identifier`. Datos públicos de directorio |
| Rol del profesional en una sede y especialidad | `PractitionerRole` | `identity` | 2 | `location`, `specialty`, `period` |
| Especialidad | `CodeableConcept` en `PractitionerRole.specialty`, `Schedule.specialty` y `Slot.specialty` | `identity` | 2 | Code system propio hasta definir uno nacional (pendiente) |
| Disponibilidad | `Schedule` (agenda de un profesional en una sede y especialidad) | `scheduling` | 2 | `actor` = `PractitionerRole` y `Location` |
| Bloque libre | `Slot` (calculado, no guardado) | `scheduling` | 2 | Solo `status = free`. El id deriva de la disponibilidad y el inicio |
| Hora | `Appointment` | `scheduling` | 2 | `subject` = `Patient` (en R5). Estados según la [máquina de estados](uml.md#máquina-de-estados-de-la-hora). `cancellationReason` con el catálogo propio |
| Atención | `Encounter` | `clinicalrecord` | 3 | `appointment`, `participant` (el médico), `actualPeriod`, `serviceProvider`, `location` |
| Diagnóstico | `Condition` (categoría `encounter-diagnosis`) y `Encounter.diagnosis` | `clinicalrecord` | 3 | CIE-10 (a confirmar) |
| Indicación | `CarePlan` (`intent = order`, ligado a la atención) | `clinicalrecord` | 3 | Mapeo a confirmar en el diseño de la fase 3 |
| Receta | `MedicationRequest` (`medication` como `CodeableReference`) | `clinicalrecord` | 3 | No equivale a una receta electrónica con validez legal (pendiente legal) |
| Antecedente: alergia | `AllergyIntolerance` | `clinicalrecord` | 3 | |
| Antecedente: enfermedad previa | `Condition` (categoría `problem-list-item`) | `clinicalrecord` | 3 | Otros antecedentes (familiares, quirúrgicos) fuera del MVP |
| Observación | `Observation` | `clinicalrecord` | 3 | Signos vitales con LOINC (perfiles de signos vitales de la base R5) |
| Consentimiento informado | `Consent` | `clinicalrecord` | 3 | Solo registro. No gobierna el acceso en el MVP |
| Autoría y corrección de entradas | `Provenance` (calculado) | `clinicalrecord` | 3 | `target`, `agent.who`, `recorded`, `activity` (create o amend). Se genera desde los metadatos de la entrada |
| Evento de auditoría | `AuditEvent` (solo lectura) | `audit` | 3 | Ver [más abajo](#auditoría-como-auditevent) |

### Perfiles e identificadores

- Perfiles propios R5 (`VitaCorePatient`, `VitaCoreAppointment`, `VitaCoreEncounter`, …) publicados como paquete NPM de conformidad del proyecto, con una URL canónica que está pendiente de definir.
- Se reutilizan de CL Core 1.9.3 el value set de tipos de documento (`VSTiposDocumentos`), los códigos de país (`CodPais`) y las extensiones `SegundoApellido`, `IdentidadDeGenero` y `CodigoPaises`. Son artefactos R4 usados en R5: el validador los acepta como extensiones con contexto propio, pero eso **no es conformidad con CL Core**.
- CL Core no fija el `system` del RUN. VitaCore define uno y lo documenta en su paquete; se cambia si el Ministerio de Salud o HL7 Chile publican uno oficial.
- Los ids lógicos de los recursos son los UUID sustitutos del dominio. Aparecen en las URL, por lo que logs, métricas y trazas usan la plantilla de ruta ([datos sensibles](datos-sensibles.md#qué-nunca-va-a-logs-métricas-trazas-ni-mensajes-de-error)).

## Interacciones y búsqueda (MVP)

| Recurso | Interacciones | Parámetros de búsqueda |
| --- | --- | --- |
| `Patient` | `read`, `search` (solo `POST _search`) | `_id`, `identifier` (exacto, por índice ciego) |
| `Practitioner`, `PractitionerRole`, `Location`, `Organization` | `read`, `search` | `_id`, `name` (Practitioner), `specialty`, `location` |
| `Schedule` | `read`, `search` | `actor`, `specialty`, `date` |
| `Slot` | `search` | `schedule`, `start` (rango, obligatorio, como mucho 31 días), `specialty`, `status=free` |
| `Appointment` | `read`, `search`, `create` (reservar), `update` (reprogramar o cancelar con `status=cancelled` y `cancellationReason`) | `patient`, `practitioner`, `location`, `date`, `status` |
| `Encounter`, `Condition`, `Observation`, `MedicationRequest`, `AllergyIntolerance`, `CarePlan`, `Consent`, `Provenance` | `read`, `search`. Escritura por `Bundle` de transacción en la fase 3, solo con recursos de `clinicalrecord` (a diseñar) | `patient` (**obligatorio**), `encounter`, `date`, `category`, `code`, `clinical-status` |
| `AuditEvent` | `read`, `search` | `patient`, `agent`, `date`, `outcome`, `entity-type` |
| `Patient/$everything` | Operación (copia íntegra o portabilidad, fase 3 o 4) | Solo `OWN` |

Las búsquedas clínicas sin `patient` se rechazan con 400 `FHIR_PATIENT_PARAM_REQUIRED`. Con el paciente, el servicio comprueba el permiso, lee la ficha descifrada y filtra en memoria por `code`, `category` y `date` ([ADR-0006](../adr/0006-cifrado-de-campos-y-gestion-de-claves.md)).

## Validación

- `RequestValidatingInterceptor` con `FhirInstanceValidator` y una cadena de soporte (`ValidationSupportChain`) formada por:
  - el soporte de perfiles por defecto de R5;
  - el soporte en memoria de terminología y de sistemas de códigos comunes (`InMemoryTerminologyServerValidationSupport` y `CommonCodeSystemsTerminologyService`);
  - un soporte precargado con los perfiles y value sets de VitaCore, más los artefactos reutilizados de CL Core;
  - una caché (`hapi-fhir-caching-caffeine`).
- Una entrada inválida se rechaza (`failOnSeverity = ERROR`) con 422 y un `OperationOutcome` que lleva el código estable `FHIR_RESOURCE_INVALID` y las rutas de los problemas, sin valores.
- Sin terminología remota en ejecución. Para CIE-10, LOINC y especialidades se cargan subconjuntos versionados en el paquete. Las licencias de SNOMED CT y de LOINC quedan pendientes de revisar.
- En las pruebas de integración también se valida cada respuesta (`ResponseValidatingInterceptor`), para detectar mapeos que generen recursos inválidos.

## CapabilityStatement

Cada servicio declara solo sus recursos (HAPI la genera a partir de sus proveedores). El cliente ve una sola `CapabilityStatement`: el archivo versionado `contracts/fhir/CapabilityStatement-vitacore.json`, que el gateway sirve de forma estática en `GET /fhir/r5/metadata`. Cada servicio tiene una prueba que compara los recursos, interacciones y parámetros que registra su `RestfulServer` con su parte de ese archivo, y falla si no coinciden ([ADR-0004](../adr/0004-fhir-r5-con-hapi-fhir.md), [documentación de código](documentacion-codigo.md)). Su contenido base:

```json
{
  "resourceType": "CapabilityStatement",
  "status": "active",
  "kind": "instance",
  "fhirVersion": "5.0.0",
  "format": ["application/fhir+json"],
  "software": { "name": "VitaCore", "version": "<versión de la aplicación>" },
  "implementation": { "description": "VitaCore FHIR R5 API", "url": "https://<host>/fhir/r5" },
  "rest": [{
    "mode": "server",
    "security": {
      "service": [{ "coding": [{
        "system": "http://terminology.hl7.org/CodeSystem/restful-security-service",
        "code": "SMART-on-FHIR" }] }],
      "description": "OAuth2/OIDC con Keycloak. Scopes SMART v2. Ver /.well-known/smart-configuration"
    },
    "resource": [
      { "type": "Appointment", "interaction": [{ "code": "read" }, { "code": "search-type" }, { "code": "create" }, { "code": "update" }] },
      { "type": "AuditEvent",  "interaction": [{ "code": "read" }, { "code": "search-type" }] }
    ]
  }]
}
```

Solo `GET /fhir/r5/metadata` y `GET /fhir/r5/.well-known/smart-configuration` son públicos, y los sirve el gateway.

## SMART on FHIR y scopes

- **Alcance en el MVP:** lanzamiento *standalone* con OIDC (Authorization Code + PKCE S256) contra Keycloak. **Sin** lanzamiento desde la ficha (EHR launch) y **sin** selector de paciente (`launch/patient`): Keycloak no los trae de forma nativa y el MVP no tiene apps de terceros.
- **Scopes SMART v2** como *client scopes* opcionales de Keycloak, con la sintaxis de SMART App Launch 2.2 (`<contexto>/<Recurso>.<cruds>`). SMART 2.2 se define sobre FHIR R4, pero sus scopes solo nombran tipos de recurso y se usan igual con R5:

  | Perfil o rol | Scopes que puede pedir su cliente |
  | --- | --- |
  | Paciente | `openid fhirUser patient/Patient.r patient/Appointment.cruds patient/Slot.s patient/Schedule.rs patient/Encounter.rs patient/Condition.rs patient/Observation.rs patient/MedicationRequest.rs patient/AllergyIntolerance.rs` |
  | Médico | `openid fhirUser user/Patient.rs user/Appointment.rus user/Encounter.crus user/Condition.crus user/Observation.crus user/MedicationRequest.crus user/AllergyIntolerance.crus user/Practitioner.rs` |
  | Administrativo y jefe de sede | `openid fhirUser user/Patient.crus user/Appointment.crus user/Schedule.rs user/Slot.s user/PractitionerRole.rs` |
  | Auditor | `openid fhirUser user/AuditEvent.rs` |

- `fhirUser`: un mapper de Keycloak emite la claim desde un atributo del usuario (`Practitioner/<uuid>` o `Patient/<uuid>`), que `identity` escribe al crear el usuario.
- **Permiso efectivo = scopes del token ∩ matriz de permisos ∩ alcance del recurso.** El scope solo puede restringir; nunca amplía lo que la [matriz](permisos.md) concede. Lo evalúa el servicio dueño del recurso, no el gateway.
- `GET /fhir/r5/.well-known/smart-configuration` (archivo estático `contracts/fhir/smart-configuration.json`, servido por el gateway) publica `issuer`, `authorization_endpoint`, `token_endpoint`, `jwks_uri` (de Keycloak), `grant_types_supported: ["authorization_code"]`, `code_challenge_methods_supported: ["S256"]`, `scopes_supported` y `capabilities: ["launch-standalone", "client-public", "sso-openid-connect", "permission-v2", "permission-patient", "permission-user"]`.

## Auditoría como AuditEvent

`audit.audit_event`, en el servicio `audit`, se expone en solo lectura como `AuditEvent` R5. Incluye los eventos de todos los servicios ya ingeridos; la respuesta de búsqueda indica, por servicio de origen, hasta qué instante está completa la auditoría (frescura, [ADR-0012](../adr/0012-auditoria-fail-closed-distribuida.md)). El mapeo se alinea con los patrones de IHE BALP (Basic Audit Log Patterns), cuya versión vigente no verifiqué:

| Columna | Elemento R5 | Valor |
| --- | --- | --- |
| `event_id` | `id` | UUID |
| tipo de interacción | `category` | `http://terminology.hl7.org/CodeSystem/audit-event-type#rest` |
| `action` + tipo | `code` | `http://hl7.org/fhir/restful-interaction`: `read`, `search-type`, `create`, `update` u `operation` |
| `action` | `action` | `C`, `R`, `U` o `E` (`SEARCH` se registra como `E`) |
| `occurred_at` / `recorded_at` | `occurredDateTime` / `recorded` | |
| `outcome` | `outcome.code` | `http://terminology.hl7.org/CodeSystem/audit-event-outcome`: `0` (PERMIT), `4` (DENY) u `8` (ERROR) |
| `reason_code` | `outcome.detail` | Code system propio con los [códigos de motivo](permisos.md#códigos-de-motivo-estables-para-auditoría) |
| `purpose_of_use` | `authorization` | `http://terminology.hl7.org/CodeSystem/v3-ActReason`: `TREAT`, `ETREAT`, `PATRQT`, `HOPERAT`, `HSYSADMIN` o `HCOMPL` |
| `patient_id` | `patient` | `Reference(Patient)` |
| `actor_user_id`, `actor_roles` | `agent[0].who` (Practitioner o Patient, o un `identifier` del usuario) y `agent[0].role` | `requestor = true` |
| `source_ip` | `agent[0].networkString` | Solo visible para `AUDITOR` |
| `client_id` | `agent[1]` | Aplicación cliente (`Device`), `requestor = false` |
| `source_service` | `source.observer` | `Reference(Device/vitacore-<servicio>)`: el servicio que tomó la decisión |
| `resource_type`, `resource_id` | `entity[0].what` | Referencia al recurso accedido |
| `query_params` | `entity[0].detail` (`type = query-param-names`) | Solo nombres. **No se usa `entity.query`**, porque contendría valores |
| `request_id` | `entity[1].what.identifier` | Correlación con logs y trazas |

- La interacción `create`, `update` o `delete` sobre `AuditEvent` no existe: la `CapabilityStatement` declara solo `read` y `search-type`.
- Consultar la auditoría también se audita (acción `SEARCH` sobre `AuditEvent`, propósito `HCOMPL`); `audit` lo escribe directamente en su base, en la misma transacción que la lectura.
