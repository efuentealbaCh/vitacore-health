# ADR-0005: Perfil base, roles adicionales y autorización por recurso

- Estado: Aceptado (aprobado por el usuario el 2026-12-21); aprobada la matriz de identidad y auditoría y la nueva regla de revocación; los permisos de agenda y ficha se confirman en sus fases
- Fecha: 2026-12-20 (revisado el mismo día para microservicios: puntos 1, 3 y 6 de la decisión y consecuencias)
- Decisión del usuario: cada usuario tiene un perfil base (paciente, médico, administrativo o administrador) y puede adquirir roles adicionales con vigencia, alcance y otorgante, todo auditado.
- Detalle: [matriz de permisos](../arquitectura/permisos.md)

## Contexto
Keycloak autentica y cada servicio decide el permiso fino por recurso ([arquitectura](../ARQUITECTURA.md#límites)). El nuevo requisito necesita cosas que los roles de Keycloak no dan de forma nativa: vigencia con inicio y fin, alcance por sede, quién otorgó el rol y por qué, revocación rápida y auditoría fail-closed en el propio sistema ([ADR-0012](0012-auditoria-fail-closed-distribuida.md)). La Ley 20.584 (art. 13) además excluye de la ficha a quien no esté directamente relacionado con la atención, incluido el personal administrativo del mismo prestador. Por eso el rol por sí solo no basta: hace falta saber la relación con el paciente.

## Decisión
1. **La fuente de verdad de perfiles y roles es el servicio `identity`**, en su base de datos ([ADR-0009](0009-microservicios-y-fronteras.md)):
   - `user_account.base_profile`: un perfil base por usuario (`PATIENT`, `PHYSICIAN`, `ADMINISTRATIVE`, `ADMINISTRATOR`). Solo un administrador lo cambia, y el cambio queda auditado.
   - `role_grant`: otorgamientos de rol con `role`, alcance (`GLOBAL` o `SITE` + `site_id`), vigencia (`tstzrange`), `granted_by`, motivo y revocación (quién, cuándo y por qué). Los otorgamientos no se borran ni se editan; revocar cambia su estado. El rol del perfil base también es un otorgamiento (`origin = BASE`), con lo que todo el alcance se expresa igual.
   - Catálogo de roles: `PATIENT`, `PHYSICIAN`, `ADMINISTRATIVE`, `SITE_MANAGER` (jefe de sede), `ADMINISTRATOR` y `AUDITOR`. `SITE_MANAGER` y `AUDITOR` solo existen como roles adicionales. `PHYSICIAN` solo se obtiene como perfil base, con un profesional registrado.
2. **Keycloak lleva solo el perfil base** como realm role (para filtros gruesos de ruta y para exigir MFA) y el `sub` que enlaza con `user_account`. Si el rol del token no coincide con el perfil base guardado, se deniega y se audita (`PROFILE_MISMATCH`).
3. **Decisión de acceso = RBAC + alcance + relación**, evaluada en el servicio dueño del recurso, con la librería común `platform-security`:
   - un rol vigente concede `acción × tipo de recurso` con una condición de alcance: `OWN` (datos propios), `SELF` (su propia agenda como profesional), `SITE` (recursos de las sedes del otorgamiento), `TREATING` (relación tratante con el paciente), `LOOKUP` (búsqueda exacta por RUN, sin listados) o `GLOBAL`;
   - los permisos de los roles vigentes se suman, y las **prohibiciones explícitas prevalecen** (por ejemplo, un médico no escribe en su propia ficha);
   - las búsquedas aplican el alcance como predicado de la consulta, nunca como filtro después de leer.
4. **Reglas de otorgamiento**: nadie se otorga roles a sí mismo; solo `ADMINISTRATOR` otorga y revoca; hay incompatibilidades (`AUDITOR` con `ADMINISTRATOR`); la vigencia máxima de un rol adicional es de 12 meses y se renueva, salvo `PATIENT`, que no vence. Todo otorgamiento, revocación y uso denegado genera un evento de auditoría.
5. **MFA por nivel de autenticación**: todo permiso de personal (cualquier rol distinto de `PATIENT`) exige `acr` ≥ 2 en el token (OTP o WebAuthn en Keycloak). Si falta, la API responde 401 con el código estable `AUTH_STEP_UP_REQUIRED` para que el cliente pida reautenticación con `acr_values=2`. Así, un paciente que adquiere un rol de personal no puede usarlo sin MFA, aunque Keycloak no conozca ese rol.
6. **Propagación a los demás servicios** ([ADR-0011](0011-consistencia-outbox-y-proyecciones.md)): `identity` publica el estado completo de cada cuenta y de cada otorgamiento en el topic compactado `vitacore.identity.access.v1` (eventos `UserAccountChanged`, `RoleGranted` y `RoleRevoked`, sin motivos ni otorgante). `scheduling`, `clinicalrecord` y `audit` mantienen una proyección local y cargan el contexto del actor desde ella, con una consulta indexada por petición y sin llamar a `identity`.
   - La **vigencia** se evalúa en cada petición contra el reloj: un otorgamiento vencido deja de regir de inmediato en todos los servicios, sin esperar un evento.
   - La **revocación** rige de inmediato en `identity` y en los demás servicios en cuanto llega el evento (objetivo p99 < 5 s).
   - **Límite fail-closed:** si la proyección de un servicio lleva más de 60 s sin recibir el latido de `identity` (`AccessHeartbeat`, cada 10 s), ese servicio deniega todos los permisos de personal con `DENY_AUTHZ_STALE` hasta ponerse al día. Los permisos `OWN` del paciente siguen.

## Alternativas consideradas
- **Todo en Keycloak** (realm roles, grupos por sede y atributos con la vigencia): la vigencia y el alcance tendrían que interpretarse en la aplicación a partir de atributos sin tipo, la revocación esperaría a que expire el token y la auditoría de otorgamientos quedaría en los eventos de administración de Keycloak, fuera de la auditoría fail-closed. Descartada.
- **Keycloak Authorization Services (UMA y políticas)**: añade un segundo motor de políticas y separa la relación tratante, que se conoce en la agenda y en la ficha, de los datos que la definen. Es demasiado costoso para el MVP.
- **Motor externo de políticas (OPA, Cedar)**: es tecnología nueva sin necesidad medida. Descartada.

## Consecuencias
- La autorización necesita una consulta indexada por petición a la proyección local para cargar los otorgamientos vigentes. No se cachea en memoria en el MVP; si se mide un problema de rendimiento, se cachea como máximo 5 s, para no alejar más la revocación.
- **Cambia la regla del producto «un rol revocado deja de regir en la petición siguiente»:** ahora rige en segundos en los demás servicios, con el límite fail-closed de 60 s. Aprobado el 2026-12-21 ([reglas del producto](../domain.md), [pendientes](../pending.md)). Como referencia, un token de acceso ya válido sigue sirviendo hasta 5 min aunque se desactive la cuenta en Keycloak; la revocación de roles sigue siendo bastante más rápida.
- Si `identity` o su camino de publicación se detienen más de 60 s, el personal queda bloqueado en los demás servicios. Es el costo de preferir la seguridad a la disponibilidad.
- Alta de usuarios: en la fase 1 los usuarios ficticios se importan en el realm. El aprovisionamiento desde la aplicación (Admin API de Keycloak con una cuenta de servicio) queda para la fase 2.
- La matriz de permisos es una propuesta técnica: los permisos exactos de administrativo, jefe de sede y administrador requieren ✅requisitos ([pendientes](../pending.md)).
