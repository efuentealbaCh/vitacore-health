# Perfiles, roles y matriz de permisos

> Estado: **borrador técnico**, con el mecanismo, la compatibilidad de roles y los permisos de identidad y auditoría aprobados el 2026-12-21; los de agenda y ficha clínica se confirman en sus fases. La decisión está en [ADR-0005](../adr/0005-perfiles-y-roles-adicionales.md); dónde se aplica cada control entre el gateway y los servicios, en [ADR-0013](../adr/0013-gateway-y-seguridad-entre-servicios.md). El vocabulario está en el [glosario](../../GLOSSARY.md).

## Modelo

- Los usuarios, perfiles y otorgamientos son datos del servicio `identity`. Los demás servicios los leen de su **proyección de acceso**, que se alimenta de `vitacore.identity.access.v1` ([ADR-0011](../adr/0011-consistencia-outbox-y-proyecciones.md)).
- **Usuario** (`UserAccount`): una cuenta por persona que inicia sesión, enlazada con Keycloak por el `sub` del token. Un paciente puede existir sin cuenta (por ejemplo, si lo registra un administrativo).
- **Perfil base** (`BaseProfile`): uno por usuario. Puede ser `PATIENT` (paciente), `PHYSICIAN` (médico), `ADMINISTRATIVE` (administrativo) o `ADMINISTRATOR` (administrador). Define qué es la persona en el sistema y qué roles adicionales puede adquirir.
- **Otorgamiento de rol** (`RoleGrant`): concede un rol con alcance y vigencia. El rol del perfil base también se expresa como otorgamiento (`origin = BASE`); los demás son **roles adicionales** (`origin = ADDITIONAL`).
  - `role`: uno del catálogo de abajo.
  - `scope_type`: `GLOBAL` o `SITE` (con `site_id`).
  - `validity`: intervalo `[desde, hasta)`. Si `hasta` está vacío, la vigencia es indefinida (solo se permite para `PATIENT` y para los otorgamientos base).
  - `granted_by`, `grant_reason`, `granted_at`; y `revoked_by`, `revoke_reason` y `revoked_at` si se revoca. Los otorgamientos no se borran ni se editan.
- **Roles vigentes** de un usuario en un instante: los otorgamientos no revocados cuya vigencia contiene ese instante.

### Catálogo de roles

| Rol | Nombre | Cómo se obtiene | Alcance |
| --- | --- | --- | --- |
| `PATIENT` | Paciente | Perfil base o rol adicional (personal que también se atiende) | Siempre sobre sus propios datos (`OWN`) |
| `PHYSICIAN` | Médico | Solo como perfil base, con un profesional (`Practitioner`) registrado | `SITE` por cada sede donde atiende (`PractitionerRole`) más relación tratante |
| `ADMINISTRATIVE` | Administrativo | Perfil base o rol adicional | `SITE` |
| `SITE_MANAGER` | Jefe de sede | Solo como rol adicional | `SITE` |
| `ADMINISTRATOR` | Administrador | Solo como perfil base | `GLOBAL`, sin acceso al contenido clínico |
| `AUDITOR` | Auditor (encargado de cumplimiento o delegado de protección de datos) | Solo como rol adicional | `GLOBAL`, solo auditoría |

### Compatibilidad entre perfil base y roles adicionales

| Perfil base | + `PATIENT` | + `ADMINISTRATIVE` | + `SITE_MANAGER` | + `AUDITOR` |
| --- | --- | --- | --- | --- |
| `PATIENT` | — | No: si trabaja en la clínica, su perfil base debe ser de personal | No | No |
| `PHYSICIAN` | Sí | Sí (por sede) | Sí (por sede) | No |
| `ADMINISTRATIVE` | Sí | — | Sí (por sede) | Sí |
| `ADMINISTRATOR` | Sí | No | No | No (segregación: nadie audita su propia administración) |

Ejemplos: un médico que también es jefe de la sede Centro tiene `PHYSICIAN` (base) + `SITE_MANAGER@Centro`, vigente del 2027-01-01 al 2027-12-31, otorgado por un administrador con motivo. Un médico que se atiende en la clínica tiene además `PATIENT`, sin vencimiento.

### Reglas de otorgamiento

1. Solo un `ADMINISTRATOR` otorga o revoca roles y cambia perfiles base. El jefe de sede no otorga roles y `AUDITOR` no requiere una segunda aprobación.
2. Nadie se otorga ni se revoca roles a sí mismo, ni cambia su propio perfil.
3. El motivo es obligatorio y nunca contiene datos de salud (se valida el largo y se advierte en la interfaz).
4. Vigencia máxima de un rol adicional de personal: 12 meses, renovable con un otorgamiento nuevo. `PATIENT` no vence.
5. Un otorgamiento `SITE` exige que la sede exista y esté activa; `SITE_MANAGER` y `ADMINISTRATIVE` exigen alcance `SITE`.
6. No puede haber dos otorgamientos vigentes del mismo rol, sede y usuario que se superpongan (restricción `EXCLUDE` en la base `identity`, ver [modelo de datos](modelo-datos.md)).
7. Al cambiar el perfil base se revocan automáticamente los roles que dejan de ser compatibles, en la misma transacción y con su evento de auditoría.
8. Otorgar, revocar, cambiar un perfil y cada intento denegado de hacerlo generan un evento de auditoría (fail-closed, [ADR-0012](../adr/0012-auditoria-fail-closed-distribuida.md)).
9. **Propagación:** un otorgamiento o una revocación se aplica en `identity` al confirmar la transacción y en los demás servicios cuando su proyección recibe el evento (objetivo p99 < 5 s). Si la proyección de un servicio lleva más de 60 s sin latido de `identity`, ese servicio deniega todos los permisos de personal (`DENY_AUTHZ_STALE`). El vencimiento de la vigencia no depende de eventos: cada servicio lo evalúa en cada petición con su reloj. Esto reemplaza la regla anterior de «efecto en la petición siguiente», que solo era posible con una base compartida.

## Condiciones de alcance

| Alcance | Se cumple cuando |
| --- | --- |
| `OWN` | El recurso pertenece al paciente enlazado con el usuario (`patient.user_account_id = actor`) |
| `SELF` | El recurso es del profesional del usuario: su agenda, su disponibilidad o las entradas de la ficha de las que es autor |
| `SITE` | La sede del recurso está entre las sedes de un otorgamiento vigente de ese rol |
| `TREATING` | Hay **relación tratante** entre el profesional del usuario y el paciente del recurso (ver abajo) |
| `LOOKUP` | Acceso a un paciente concreto encontrado por RUN exacto o que tiene una hora en una sede del usuario (`identity` lo comprueba con su proyección de horas); nunca listados abiertos |
| `GLOBAL` | Sin restricción de sede ni de paciente, dentro de las acciones de la matriz |

**Relación tratante (propuesta, requiere ✅requisitos y revisión legal):** el profesional P tiene relación tratante con el paciente X si se cumple al menos una de estas condiciones:
- P registró una atención de X en los últimos 12 meses;
- P tiene con X una hora en estado `BOOKED`, `ARRIVED` o `FULFILLED` que empieza entre hoy menos 12 meses y hoy más 7 días.

La relación tratante es un dato de `clinicalrecord`: la calcula con sus atenciones y su proyección de horas, la guarda en `clinicalrecord.care_relationship` y la publica en `vitacore.clinicalrecord.care-relationship.v1`. `identity` la replica para el alcance `TREATING` al leer datos del paciente. Se basa en la Ley 20.584, art. 13: «Los terceros que no estén directamente relacionados con la atención de salud de la persona no tendrán acceso a la información contenida en la respectiva ficha clínica». Las ventanas de 12 meses y 7 días son una propuesta técnica.

## Matriz rol × recurso × acción (propuesta)

Cada celda indica el alcance con el que el rol puede ejecutar la acción. «—» significa denegado. «Todos» significa cualquier usuario autenticado, con el alcance indicado.

### Identidad y organización (servicio `identity`)

| Recurso | Acción | PATIENT | PHYSICIAN | ADMINISTRATIVE | SITE_MANAGER | ADMINISTRATOR | AUDITOR |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Paciente (identificación y contacto) | leer | OWN | TREATING | LOOKUP | LOOKUP | — | — |
| Paciente | buscar | — | TREATING | LOOKUP (solo RUN exacto) | LOOKUP (solo RUN exacto) | — | — |
| Paciente | registrar | — (sin autorregistro en el MVP) | — | GLOBAL | GLOBAL | — | — |
| Paciente | actualizar contacto | OWN | — | LOOKUP | LOOKUP | — | — |
| Paciente | corregir identificación (RUN, nombres) | — | — | LOOKUP, con motivo | LOOKUP, con motivo | — | — |
| Profesional, sede, especialidad | leer y buscar | Todos | Todos | Todos | Todos | Todos | Todos |
| Profesional, sede, especialidad | crear y actualizar | — | — | — | — | GLOBAL | — |
| Rol del profesional en una sede (`PractitionerRole`) | crear y actualizar | — | — | — | SITE | GLOBAL | — |
| Usuario y perfil base | crear y cambiar | — | — | — | — | GLOBAL (no a sí mismo) | — |
| Otorgamiento de rol | otorgar y revocar | — | — | — | — | GLOBAL (no a sí mismo) | — |
| Otorgamiento de rol | leer | OWN | OWN | OWN | SITE | GLOBAL | GLOBAL |

### Agenda (servicio `scheduling`)

| Recurso | Acción | PATIENT | PHYSICIAN | ADMINISTRATIVE | SITE_MANAGER | ADMINISTRATOR | AUDITOR |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Disponibilidad y bloques libres (`Schedule`, `Slot`) | leer y buscar | Todos | Todos | Todos | Todos | Todos | — |
| Disponibilidad | crear, cambiar y cerrar | — | SELF (en sus sedes) | — (pendiente) | SITE | — | — |
| Hora | reservar | OWN | SELF | SITE | SITE | — | — |
| Hora | leer y buscar | OWN | SELF | SITE | SITE | — | — |
| Hora | reprogramar | OWN (con plazo pendiente) | SELF | SITE | SITE | — | — |
| Hora | cancelar | OWN (con plazo pendiente) | SELF | SITE | SITE | — | — |
| Hora | registrar llegada o inasistencia | — | SELF | SITE | SITE | — | — |

### Ficha clínica (servicio `clinicalrecord`)

Incluye atenciones, diagnósticos, indicaciones, recetas, antecedentes, observaciones y consentimientos.

| Recurso | Acción | PATIENT | PHYSICIAN | ADMINISTRATIVE | SITE_MANAGER | ADMINISTRATOR | AUDITOR |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Ficha clínica (todas sus entradas) | leer y buscar (siempre de un paciente) | OWN, salvo entradas reservadas (art. 23 Ley 20.584, pendiente) | TREATING | — | — | — | — |
| Atención | registrar | — | TREATING, en una sede de su `PractitionerRole` | — | — | — | — |
| Diagnóstico, indicación, receta, observación | registrar dentro de una atención | — | SELF (autor de la atención abierta) | — | — | — | — |
| Antecedente | registrar | — | TREATING | — | — | — | — |
| Entrada de la ficha | corregir (enmienda o «registrado por error») | — | SELF (solo el autor) | — | — | — | — |
| Entrada de la ficha | borrar | — | — | — | — | — | — |
| Consentimiento informado | registrar | — | TREATING | — | — | — | — |
| Copia íntegra o portabilidad | solicitar | OWN | — | — | — | — | — |
| Acceso de emergencia | leer con motivo | — | GLOBAL con propósito `ETREAT` (propuesta, pendiente) | — | — | — | — |

### Auditoría (servicio `audit`)

| Recurso | Acción | PATIENT | PHYSICIAN | ADMINISTRATIVE | SITE_MANAGER | ADMINISTRATOR | AUDITOR |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Evento de auditoría | leer y buscar | OWN: accesos a su ficha (pendiente) | — | — | — | — | GLOBAL |
| Evento de auditoría | crear | Solo el sistema | | | | | |
| Evento de auditoría | modificar o borrar | — | — | — | — | — | — |

## Prohibiciones explícitas (prevalecen sobre cualquier permiso)

| Código | Regla |
| --- | --- |
| `DENY_SELF_TREATMENT` | Un médico no registra ni corrige entradas en su propia ficha, aunque tenga relación tratante consigo mismo por una hora |
| `DENY_SELF_GRANT` | Nadie se otorga ni revoca roles, ni cambia su perfil base |
| `DENY_NON_CLINICAL_STAFF` | `ADMINISTRATIVE`, `SITE_MANAGER`, `ADMINISTRATOR` y `AUDITOR` no leen contenido clínico (art. 13 de la Ley 20.584). Si la persona además es `PHYSICIAN` con relación tratante, accede por ese rol |
| `DENY_AUDIT_MUTATION` | Nadie modifica ni borra eventos de auditoría |
| `DENY_CLINICAL_DELETE` | Nadie borra entradas de la ficha durante su plazo de conservación; solo se corrigen |
| `DENY_MFA_REQUIRED` | Un permiso de personal sin `acr` ≥ 2 en el token se deniega con `AUTH_STEP_UP_REQUIRED` |
| `DENY_ACCOUNT_DISABLED` | Un usuario desactivado no tiene ningún permiso |
| `DENY_PROFILE_MISMATCH` | El rol de perfil del token no coincide con el perfil base guardado |
| `DENY_AUTHZ_STALE` | La proyección de acceso del servicio lleva más de 60 s sin latido de `identity`: se deniegan los permisos de personal (respuesta 503 `AUTHZ_DATA_STALE` con `Retry-After`). Los permisos `OWN` del paciente siguen |

## Dónde se hace cumplir cada control

Ningún control depende solo del gateway: cada servicio vuelve a validar el token y decide sobre sus datos (*zero trust*, [ADR-0013](../adr/0013-gateway-y-seguridad-entre-servicios.md)).

| Capa | Dónde | Qué hace | Qué no hace |
| --- | --- | --- | --- |
| 1. Borde | `gateway` | Valida el JWT de Keycloak (firma por JWKS, `iss`, `aud = vitacore-api`, `exp`) y responde 401 si falla. Solo enruta rutas declaradas; quita cabeceras `X-Forwarded-*`, `X-Request-Id` y `X-Vitacore-*` del cliente y genera su propio `X-Request-Id`. Limita tamaño y tiempo de las peticiones | No decide permisos ni lee datos de dominio. Un 401 del gateway no se audita (no hay actor válido); se cuenta en una métrica |
| 2. Autenticación en el servicio | Cada servicio (`platform-security`) | Vuelve a validar el JWT (mismas reglas). Rechaza cualquier ruta no declarada como pública | — |
| 3. Filtro grueso | Cada servicio | Realm role del perfil base y, en FHIR, los scopes SMART del token (por ejemplo, `user/Encounter.r`). Solo descarta pronto lo que nunca podría pasar | No basta para permitir nada |
| 4. Contexto del actor | Cada servicio | `identity` lo arma con sus tablas; los demás, con su proyección de acceso (usuario, perfil base, otorgamientos, `patientId`, `practitionerId`) más el `acr` del token. Antes de usar la proyección comprueba su frescura (latido de menos de 60 s) | Sin caché en el MVP: la proyección ya es local |
| 5. Decisión | Servicio dueño del recurso | `AccessPolicy.decide(actor, action, resourceRef)`, con la matriz de abajo y los datos propios o proyectados (sede, paciente, profesional, autor y relación tratante) | No llama a otro servicio para decidir; la única llamada síncrona del MVP (`clinicalrecord` → `scheduling`, al registrar una atención) obtiene datos de la hora, no permisos |
| 6. Auditoría | Servicio dueño del recurso | `AuditRecorder` escribe el evento en su `messaging.audit_outbox` antes de devolver datos, en la misma transacción si hay cambios; los `DENY` en una transacción propia ([ADR-0012](../adr/0012-auditoria-fail-closed-distribuida.md)) | — |
| 7. Base de datos | Base del servicio | Roles por servicio sin `DELETE` en datos de dominio ni de auditoría; triggers de inmutabilidad; cada rol solo se conecta a su base ([modelo de datos](modelo-datos.md)) | No reemplaza la decisión de la capa 5 |

### Cómo decide `AccessPolicy`

1. Aplica las prohibiciones explícitas; si alguna aplica, `DENY` con su código.
2. Por cada rol vigente en el instante de la petición, si la matriz concede `acción × tipo de recurso`, comprueba su condición de alcance con los datos del recurso.
3. Si algún rol concede, `PERMIT`, con el rol, el otorgamiento y el propósito de uso que lo justificaron (`TREAT`, `PATRQT`, `HOPERAT` o `ETREAT`); si ninguno concede, `DENY` con el motivo más específico.
4. **Búsquedas:** el alcance se traduce en predicados SQL. Por ejemplo, las horas para `ADMINISTRATIVE` se filtran con `site_id = ANY(:sedes)` y para `PATIENT` con `patient_id = :patientId`. Las búsquedas clínicas exigen siempre el parámetro `patient` y comprueban el permiso sobre ese paciente antes de leer.
5. **Respuesta al cliente:** 403 `ACCESS_DENIED` sin detalle del motivo. El motivo exacto solo queda en el evento de auditoría.

La matriz y las prohibiciones son una sola tabla de código en `libs/platform-security`, que comparten los servicios; las condiciones de alcance que necesitan datos (`OWN`, `SITE`, `TREATING`, `LOOKUP`) las resuelve cada servicio con sus tablas o proyecciones.

### Códigos de motivo (estables, para auditoría)

`PERMIT_ROLE_SCOPE`, `PERMIT_EMERGENCY`, `DENY_NO_GRANT`, `DENY_OUT_OF_SCOPE`, `DENY_NO_CARE_RELATIONSHIP`, `DENY_GRANT_EXPIRED`, `DENY_TOKEN_SCOPE`, más los de la tabla de prohibiciones (incluido `DENY_AUTHZ_STALE`). Cuando una dependencia síncrona falla, el resultado es `ERROR` con el código `DEPENDENCY_UNAVAILABLE`.

Los diagramas de secuencia de acceso denegado, de asignación de rol y de frescura de la proyección de acceso están en [UML](uml.md#secuencias).
