# Realm `vitacore` de Keycloak

Realm como código para Keycloak `26.8.4`, según el [plan de la fase 1](../../docs/arquitectura/fase-1-plan.md#keycloak-realm-vitacore). Está dividido en dos partes para que lo que sirve en cualquier entorno no arrastre valores de desarrollo:

| Archivo | Qué es | Dónde se usa |
| --- | --- | --- |
| `vitacore-realm.json` | **Base**: flujos, scopes, roles, grupos, clientes y User Profile. Sin usuarios, sin contraseñas, sin secretos, sin `http://` ni `localhost`, `sslRequired: all`. Sin redirect URIs (Keycloak rechaza toda autorización hasta que el entorno aporte las suyas) | Todos los entornos |
| `local/vitacore-realm.local.json` | **Complemento local**: usuarios ficticios y su contraseña semilla, redirect URI y origen `http://localhost:5173`, `sslRequired: external` | Solo desarrollo y pruebas locales |
| `merge-realm.py` | Fusiona el base con un complemento y escribe `build/vitacore-realm.json` (ignorado por git) | Local y CI |
| `check-realm.py` | Falla si el base contiene valores locales (ver abajo) | CI |

> **El complemento local no es apto para producción**: sus usuarios y su contraseña por defecto son públicos porque están en el repositorio. Un entorno compartido usa el base más **su propio** complemento (redirect URIs `https://…`, sin usuarios semilla), nunca el local.

Los dos archivos JSON los genera un script (`gen.py`) que hoy **no está en el repositorio**: cualquier cambio manual se pierde al regenerar. Ver [Pendientes](#pendientes).

## Levantar en local

Requiere Python 3 (solo biblioteca estándar). Desde la raíz de `vitacore-health`, en Git Bash:

```bash
python infra/keycloak/check-realm.py
mkdir -p infra/keycloak/build
python infra/keycloak/merge-realm.py infra/keycloak/vitacore-realm.json \
  infra/keycloak/local/vitacore-realm.local.json infra/keycloak/build/vitacore-realm.json

MSYS_NO_PATHCONV=1 docker run --rm -p 127.0.0.1:8180:8080 \
  -e KC_BOOTSTRAP_ADMIN_USERNAME=admin -e KC_BOOTSTRAP_ADMIN_PASSWORD=admin \
  -e KC_HOSTNAME=http://localhost:8180 \
  -v "$(pwd -W)/infra/keycloak/build:/opt/keycloak/data/import:ro" \
  quay.io/keycloak/keycloak:26.8.4-2 start-dev --import-realm
```

Se monta **solo `build/`**: Keycloak importa todos los `.json` de la carpeta, y con el base y el complemento a la vez importaría dos veces el mismo realm. `--import-realm` **no actualiza un realm que ya existe**: tras cambiar el JSON hay que recrear la base de Keycloak.

## Cómo se usa en CI

1. `python infra/keycloak/check-realm.py` en cada cambio de `infra/keycloak/`. Sale con código 1 y lista los problemas si el base contiene: usuarios, credenciales o secretos, `localhost`, `127.0.0.1`, `http://`, la contraseña semilla o variables `${VITACORE_…}`, `sslRequired` distinto de `all`, redirect URIs sin HTTPS, el listener `jboss-logging`, los scopes `profile`/`email`, `vitacore-provisioner` habilitado, o direct grant/implicit habilitados. También comprueba que el complemento se fusiona y aporta usuarios y la redirect URI local.
2. Los jobs que necesitan un Keycloak real (Testcontainers de `platform-test`, pruebas de integración) fusionan base + complemento local como arriba y montan `build/`.
3. Un entorno compartido importa el base fusionado con su propio complemento: `python merge-realm.py vitacore-realm.json <su-complemento>.json build/vitacore-realm.json`. La fusión es recursiva en objetos, hace corresponder `clients` por `clientId`, **agrega** `users` y reemplaza cualquier otra lista.

## Variables de entorno (solo complemento local)

Keycloak las sustituye al importar; sin definirlas se usa el valor por defecto. El base no usa ninguna.

| Variable | Qué es | Por defecto (ficticio) |
| --- | --- | --- |
| `VITACORE_SEED_PASSWORD` | Contraseña de los usuarios ficticios (mínimo 12 caracteres) | `Local-only-not-for-production-1` |
| `VITACORE_WEB_REDIRECT_URI` | Redirect URI exacta de `vitacore-web` | `http://localhost:5173/callback` |
| `VITACORE_WEB_ORIGIN` | Origen web (CORS y retorno tras cerrar sesión) de `vitacore-web` | `http://localhost:5173` |

`VITACORE_PROVISIONER_SECRET` ya no existe: el aprovisionador está deshabilitado y sin secreto.

## Usuarios ficticios (solo complemento local)

El `id` es el `sub` del token. Las semillas de `identity` usan ese UUID en `user_account.id` y en `keycloak_subject`. El nombre de usuario es el correo.

| Usuario | `id` (UUID) | Realm role | Grupo | `fhirUser` |
| --- | --- | --- | --- | --- |
| `admin@vitacore.example` | `0190a5b2-7c1e-7000-8000-000000000101` | `administrator` | `/staff/administrators` | — |
| `medico@vitacore.example` | `0190a5b2-7c1e-7000-8000-000000000102` | `physician` | `/staff/physicians` | `Practitioner/0190a5b2-7c1e-7000-8000-000000000301` |
| `administrativa@vitacore.example` | `0190a5b2-7c1e-7000-8000-000000000103` | `administrative` | `/staff/administrative` | — |
| `auditor@vitacore.example` | `0190a5b2-7c1e-7000-8000-000000000104` | `administrative` | `/staff/administrative` | — |
| `paciente@vitacore.example` | `0190a5b2-7c1e-7000-8000-000000000105` | `patient` | `/patients` | `Patient/0190a5b2-7c1e-7000-8000-000000000201` |

- `AUDITOR` y `SITE_MANAGER` no existen en Keycloak: son roles adicionales de `identity` ([ADR-0005](../../docs/adr/0005-perfiles-y-roles-adicionales.md)). `auditor@` está pensado para que la semilla de `identity` le otorgue `AUDITOR`.
- Los UUID `…201` (paciente) y `…301` (profesional) son los `id` que deben usar las semillas de `identity.patient` e `identity.practitioner`.
- El personal configura OTP en su primer ingreso. WebAuthn se agrega desde la consola de cuenta (`/realms/vitacore/account/`).

## Cómo se decide el MFA

Keycloak guarda el nivel alcanzado como `acr` (`1` contraseña, `2` MFA).

1. Usuario y contraseña.
2. Solo si el usuario tiene el rol `patient` **y no** `staff`, se registra el nivel 1. Cualquier otro usuario (personal, o alguien sin rol de perfil) queda sin nivel: falla cerrado.
3. Subflujo de nivel 2: se ejecuta si todavía no hay ningún nivel (personal) o si el cliente pide un nivel mayor al alcanzado (pacientes con `acr_values=2`). Usa el OTP o WebAuthn que el usuario tenga; si no tiene ninguno, lo obliga a configurar OTP.

Capas contra el personal con solo contraseña (S-01):

- **Flujo**: el personal nunca recibe el nivel 1, así que `acr_values=1` (o un `claims` con `acr` esencial `1`) no le evita el nivel 2.
- **Consola de cuenta**: `account` y `account-console` tienen `minimum.acr.value=2`, de modo que **todos** (también los pacientes, para cambiar credenciales) pasan por MFA y, si no tienen factor, lo configuran. Ambos exigen PKCE `S256`.
- **Servicios**: los servicios dueños deben rechazar un token de personal con `acr` menor que `2` (defensa en profundidad; queda como requisito para F1-08).

**Qué trae `acr` (comprobado en 26.8.3).** Si el cliente pide un nivel menor que el alcanzado (`acr_values=1`, `0` o un `claims` esencial), el token trae el nivel **pedido**, aunque el usuario haya hecho MFA. Nunca trae un nivel mayor que el alcanzado, así que un servicio que exija `2` falla cerrado. Para recuperarlo basta pedir `acr_values=2`: la sesión sube sin volver a preguntar. `vitacore-web` no debe enviar `acr_values=1` con el personal. El refresh refleja el nivel actual de la sesión.

Dos restricciones de Keycloak que hay que respetar al editar el flujo:

- Solo puede haber **una** condición *Level of Authentication* por nivel en un flujo. Con dos, el inicio de sesión con sesión activa (SSO) falla.
- Si OTP y WebAuthn son ambos `ALTERNATIVE` y el usuario no tiene ninguno, el inicio de sesión falla en vez de enrolar. Por eso existe el subflujo `vitacore mfa enrol`.

## Nombres y correo: viven en Keycloak, no en los tokens

Decisión del 2026-12-22: los nombres de las personas se gestionan en Keycloak (IAM de código abierto).

- El User Profile define `firstName` y `lastName` (máximo 100 caracteres, sin caracteres prohibidos de nombres), `email` (máximo 254) y `username` (el correo), todos visibles y editables solo por el rol `admin` y por el propio usuario. `fhir_user` (máximo 60, formato `Patient|Practitioner/<uuid>`) lo ve y escribe solo un administrador. No hay atributos no gestionados.
- **Los tokens no llevan nombre ni correo**: el realm no tiene los scopes `profile` ni `email` (tampoco el mapper `full name` ni `preferred_username`), y ningún cliente los usa. `userinfo` devuelve solo `sub`. Los claims son `sub`, `acr`, `auth_time`, roles, `aud`, `fhirUser` y los scopes SMART.
- Para que esto sea aceptable, el entorno que lo despliegue debe cumplir:
  1. **Cifrado en reposo** del disco y de la base de datos de Keycloak (y de sus copias de seguridad). Keycloak guarda nombre y correo en claro en su base.
  2. **Admin API solo para `identity` y para el administrador**: sin roles `realm-management` repartidos a otros clientes ni usuarios; la consola de administración (realm `master`) fuera de internet. Los nombres solo salen por la Admin API y la cuenta del propio usuario.
  3. **Retención de eventos**: ver más abajo; los eventos de inicio de sesión y de credenciales guardan el correo.
  4. Los servicios no copian nombres ni correos a sus bases, logs, métricas, trazas ni eventos de Kafka (AGENTS.md); cuando una pantalla necesite mostrar un nombre, lo pide a Keycloak por la Admin API desde `identity`.
- La clasificación, el acceso y la retención de estos datos están en [datos sensibles](../../docs/arquitectura/datos-sensibles.md#keycloak).

## Eventos

- Sin *event listeners* (`eventsListeners: []`): se quitó `jboss-logging`, que escribe usuario y correo en el log del contenedor y choca con AGENTS.md.
- Se almacenan solo eventos de seguridad (inicio y cierre de sesión, errores de inicio de sesión y de token, cambios de contraseña y de credenciales, bloqueos). Se excluyen `UPDATE_PROFILE` y `UPDATE_EMAIL`, cuyos detalles guardan el nombre o correo anterior y nuevo.
- **Qué guardan igual**: `userId` (UUID), IP y, en `LOGIN`, `LOGIN_ERROR`, `UPDATE_CREDENTIAL` y `UPDATE_TOTP`, el nombre de usuario, que es el correo. No hay forma de quitar los detalles de los eventos de usuario sin un listener propio; por eso se tratan como dato personal con el mismo nivel de protección que los nombres.
- **Retención provisional: 90 días** (`eventsExpiration: 7776000`). El plazo definitivo lo decide `legal`; **necesita aprobación**.
- Los eventos de administración se guardan sin representación (`adminEventsDetailsEnabled: false`).

## Diferencias con lo que se lee en el plan

- `physician`, `administrative` y `administrator` son compuestos que **incluyen** `staff`. Al revés (`staff` compuesto por los tres), ningún médico tendría `staff` y quien lo recibiera obtendría los tres perfiles. El token del personal trae por eso también `staff` en `realm_access.roles`. No asignes `staff` directamente.
- Un paciente con OTP configurado no recibe el desafío al entrar en `vitacore-web`, salvo que el cliente pida `acr` 2. En la consola de cuenta sí lo recibe siempre.
- El archivo redeclara los client scopes y algunos clientes de fábrica: al declarar scopes propios, Keycloak deja de crear los suyos. `account` y `account-console` se declaran para que la consola de cuenta funcione, y `admin-cli` queda deshabilitado porque permite entrar solo con contraseña. Para administrar, usa el realm `master`.
- El scope `kc-admin-api` es necesario para un cliente que use la Admin API: sin él la Admin API de 26.8 responde 401.
- **`offline_access`**: ningún cliente lo tiene como scope, así que no deben emitirse refresh tokens sin caducidad. Verificar en ejecución (ver pruebas).

## Límites y decisiones que el plan no precisa

- Las sesiones (inactiva 30 min, máxima 10 h) y el token de 5 min son del realm completo: el plan habla de 10 h «para el personal», pero Keycloak no permite otro valor por rol, así que los pacientes tienen el mismo.
- Los scopes SMART son opcionales de `vitacore-web` y no dependen del rol: cualquier usuario puede pedir cualquiera. Según [FHIR](../../docs/arquitectura/fhir.md#smart-on-fhir-y-scopes) el scope solo restringe; el permiso lo decide el servicio dueño del recurso con la matriz.
- `verifyEmail` está activo pero el realm no configura SMTP: los usuarios ficticios ya traen el correo verificado y un usuario creado sin `emailVerified: true` no podrá entrar hasta que se configure el envío de correo.
- Un usuario sin rol de perfil recibe MFA (falla cerrado), pero no tendrá permisos útiles: `identity` debe asignar el grupo al crearlo.
- Política de contraseñas: mínimo 12 caracteres, historial de 5, distinta del usuario y del correo (`notUsername and notEmail`). Fuerza bruta: bloqueo temporal tras 5 fallos, de 60 s hasta 15 min.

## Aprovisionador (`vitacore-provisioner`)

En la fase 1 está **deshabilitado (`enabled: false`), sin secreto, sin cuenta de servicio y sin scopes**; el realm no tiene ningún cliente que pueda llamar a la Admin API. Se habilita en la **fase 2** y solo así:

- Autenticación `client-jwt` (JWT firmado con la clave de `identity`, registrada como JWKS del cliente): sin secreto compartido que filtrar.
- Permisos finos (*fine-grained admin permissions*) en vez de `manage-users` global: solo crear y leer usuarios, y asignarlos a los grupos de perfil. `manage-users` permite modificar la contraseña, los grupos y los roles de cualquier usuario del realm. Hay que comprobar el alcance exacto de los permisos finos de Keycloak 26.8 antes de habilitarlo.
- Solo `identity` alcanza la Admin API (red interna o allow-list) y se alerta ante el uso de la cuenta de servicio fuera de `identity`.
- Se le asigna entonces `service_account` y `kc-admin-api` y se vuelve a añadir su usuario de cuenta de servicio.

## Pendientes

- `gen.py` (el generador de ambos JSON) vive fuera del repositorio. Hay que decidir si se versiona (p. ej. `infra/keycloak/tools/`) o si los JSON pasan a ser la fuente y se editan a mano.
- Retención definitiva de eventos (`legal`).
- Probar el registro y el uso de WebAuthn, y revisar en el navegador cómo se ve la consola de cuenta sin `profile` ni `email` (su API responde bien).

## Comprobado en ejecución

El 2026-12-22, contra Keycloak 26.8.3 en local: MFA del personal con y sin `acr_values`; claims de los cinco usuarios; paciente con nivel 1 y 2; consola de cuenta; PKCE obligatorio; rechazo de `offline_access`, password grant y aprovisionador; rotación de refresh; política de contraseñas; bloqueo tras 5 fallos; eventos guardados y variables de entorno del complemento. El 2026-12-23 se repitieron las 61 comprobaciones contra 26.8.4-1 y 26.8.4-2, sin fallos. La prueba es un script temporal que no está en el repositorio; F1-03 debe cubrir estos casos como pruebas de integración.
