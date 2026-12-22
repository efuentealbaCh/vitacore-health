# Campos sensibles, cifrado y gestión de claves

> Estado: **borrador técnico**, aprobado en lo arquitectónico el 2026-12-21 y pendiente de revisión de `legal`. Decisión: [ADR-0006](../adr/0006-cifrado-de-campos-y-gestion-de-claves.md); contenido de los eventos: [ADR-0010](../adr/0010-mensajeria-con-kafka-y-eventos.md). Base legal resumida en [cumplimiento legal](legal-cumplimiento.md).

## Clasificación

| Código | Clase | Ejemplos | Regla general |
| --- | --- | --- | --- |
| `ID` | Identificación directa | RUN, pasaporte, nombres y apellidos | Cifrado (`identity-pii`). Búsqueda solo por índice ciego |
| `CONTACT` | Contacto | Correo, teléfono, domicilio | Cifrado (`identity-pii`) |
| `PERS` | Personal no sensible y cuasi identificador | Fecha de nacimiento, nacionalidad, ocupación, previsión | Cifrado (`identity-pii`) |
| `SENS_HEALTH` | Dato sensible de salud | Todo el contenido de la ficha, el motivo de la hora | Cifrado (`clinical` en `clinicalrecord`; `appointment-note` en `scheduling`). Nunca en eventos |
| `SENS_OTHER` | Otro dato sensible (Ley 21.719, art. 2 g) | Identidad de género, origen étnico, situación socioeconómica | Cifrado (`identity-pii`) o no se recoge |
| `INFER` | Sensible por inferencia | Especialidad de una hora (por ejemplo, oncología) | En claro porque se necesita para consultar. Lo protegen la autorización y la auditoría. No viaja en los eventos de horas; el directorio publica las especialidades de cada profesional, que no son datos de pacientes |
| `PSEUDO` | Identificador sustituto | UUID de paciente, de hora o de usuario | En claro en la base y en los eventos de Kafka; **nunca en logs, métricas ni trazas** |
| `OPER` | Operacional | Estados, fechas de registro, códigos de catálogo | En claro |
| `SECRET` | Secreto | Contraseñas, semillas OTP, credenciales WebAuthn, claves | Solo en Keycloak o en el KMS; nunca en las bases de los servicios ni en Kafka |

Minimización (Ley 21.719, art. 3 c, proporcionalidad): no se recogen en el MVP el tramo de FONASA, el pueblo originario ni otros datos que ninguna funcionalidad usa. Añadir un campo sensible requiere ✅requisitos y actualizar esta tabla.

## Campos por entidad

Cada tabla pertenece a la base de un solo servicio ([modelo de datos](modelo-datos.md)).

### Servicio `identity`

| Entidad | Campo | Clase | Tratamiento | Por qué |
| --- | --- | --- | --- | --- |
| Paciente | `id` | PSEUDO | Claro | Clave para referenciar desde otros servicios |
| Paciente | `run` | ID | Cifrado + índice ciego `run_bidx` (único) | Identificador nacional; se busca por igualdad exacta |
| Paciente | otro documento (tipo, país, número) | ID | Cifrado + índice ciego | Pacientes sin RUN (alineado con CL Core) |
| Paciente | nombres, primer y segundo apellido | ID | Cifrado | Identifica directamente; no se busca por nombre en el MVP |
| Paciente | fecha de nacimiento | PERS | Cifrado | Cuasi identificador |
| Paciente | sexo registrado, identidad de género | SENS_OTHER | Cifrado | Ley 21.719, art. 2 g, menciona la identidad de género |
| Paciente | correo, teléfono, domicilio | CONTACT | Cifrado | Contacto para recordatorios |
| Paciente | ocupación, previsión | PERS | Cifrado | El reglamento de fichas (Decreto 41, art. 6 a) los exige |
| Paciente | representante legal (nombre y documento) | ID (de un tercero) | Cifrado | Datos de otra persona |
| Paciente | `user_account_id`, estado, fechas | PSEUDO / OPER | Claro | |
| Profesional | `run` | ID | Cifrado + índice ciego | |
| Profesional | nombres, número de registro profesional | ID (personal) | Claro | Se muestran a los pacientes al reservar. Es un dato del trabajador, no del paciente |
| Usuario | `keycloak_subject`, perfil base, estado | PSEUDO / OPER | Claro | |
| Otorgamiento de rol | rol, alcance, vigencia, otorgante | OPER | Claro | Sin datos de salud |
| Otorgamiento de rol | motivo de otorgamiento o revocación | Texto libre | Cifrado | Un texto libre puede contener cualquier cosa |

### Servicio `scheduling`

| Entidad | Campo | Clase | Tratamiento | Por qué |
| --- | --- | --- | --- | --- |
| Disponibilidad | profesional, sede, especialidad, periodo | OPER | Claro | Sin datos de pacientes |
| Hora | `patient_id`, `practitioner_id`, `site_id` | PSEUDO | Claro | Consultas de agenda y restricción de choque |
| Hora | `specialty_id` | INFER | Claro | Se necesita para la agenda. Se compensa con autorización y auditoría |
| Hora | periodo, estado, código de cancelación | OPER | Claro | La cancelación solo admite códigos de catálogo, sin texto libre |
| Hora | nota del paciente (motivo) | SENS_HEALTH | Cifrado (`appointment-note`) | Revela salud. Opcional (pendiente de ✅requisitos). Juego propio de `scheduling`: ese servicio no tiene acceso a la clave `clinical` |

### Servicio `clinicalrecord`

| Entidad | Campo | Clase | Tratamiento | Por qué |
| --- | --- | --- | --- | --- |
| Ficha clínica | `id`, `patient_id`, fecha de creación, última entrada, conservar hasta | PSEUDO / OPER | Claro | Acceso y cálculo del plazo de conservación |
| Atención | hora, profesional, sede, periodo, estado | PSEUDO / OPER | Claro | Relación tratante y orden cronológico (Decreto 41, art. 6 c) |
| Atención | anamnesis, motivo, evolución, notas (`payload_enc`) | SENS_HEALTH | Cifrado (`clinical`) | Ley 20.584, art. 12 |
| Entrada clínica (diagnóstico, indicación, receta, antecedente, observación) | tipo, estado, autor, fecha, `supersedes_id` | OPER | Claro | Versionado y corrección sin borrar |
| Entrada clínica | contenido: códigos CIE-10 o LOINC, texto, valores y dosis (`payload_enc`) | SENS_HEALTH | Cifrado (`clinical`) | Incluso un código revela el diagnóstico |
| Consentimiento | tipo, fecha, profesional | OPER | Claro | |
| Consentimiento | decisión, documento o detalle (`payload_enc`) | SENS_HEALTH | Cifrado (`clinical`) | Un rechazo de tratamiento es dato de salud |
| Relación tratante | profesional, paciente, periodos | PSEUDO / OPER | Claro | Se publica para que `identity` evalúe el alcance `TREATING`; revela que hubo atención, no su contenido |

### Servicio `audit` y outbox de auditoría

Los mismos campos están en `messaging.audit_outbox` de cada servicio (dentro del evento `AccessAudited`) hasta que se publican y se purgan.

| Campo | Clase | Tratamiento | Por qué |
| --- | --- | --- | --- |
| `actor_user_id`, `patient_id`, `resource_id`, `site_id` | PSEUDO | Claro | Responder quién accedió a qué. El acceso a la tabla está restringido |
| `source_ip` | PERS (del actor) | Claro | Investigación de incidentes. Lo ve solo `AUDITOR` |
| acción, resultado, motivo, propósito y tipo de recurso | OPER | Claro | Códigos de catálogo |
| `row_hmac` | Integridad | HMAC (`audit-integrity`, solo en `audit`) | Deja evidencia de una manipulación |
| Datos clínicos y valores de búsqueda | — | **No se guardan** | Minimización |

### Keycloak

Keycloak guarda el usuario, el correo, el nombre y apellido de cada cuenta, el hash de la contraseña, las semillas OTP, las credenciales WebAuthn y los eventos de inicio de sesión, en su propia base de datos (separada de la de VitaCore). **El RUN no se guarda en Keycloak** (el nombre de usuario es el correo): sus eventos incluyen el nombre de usuario. Si después se integra ClaveÚnica, que identifica por RUN, se rediseña.

| Dato en Keycloak | Clase | Tratamiento | Acceso | Retención |
| --- | --- | --- | --- | --- |
| Nombre y apellido | ID | Sin cifrado de campo: en claro en la base de Keycloak, así que el disco y los respaldos van cifrados. No van en los tokens | El propio usuario y el administrador; por la Admin API, solo `identity` (desde la fase 2) | Mientras exista la cuenta; la supresión queda para la fase de derechos de los titulares |
| Correo (es el nombre de usuario) | CONTACT | Igual que el nombre. No va en los tokens | Igual | Igual |
| Eventos (`userId`, IP, correo) | PERS | Sin `jboss-logging`: no salen al log del contenedor | Administrador de Keycloak | 90 días, provisional hasta que decida `legal` |

Los nombres en Keycloak son los de la **cuenta**. Los datos del paciente en `identity` (tabla de arriba) siguen cifrados, porque hay pacientes sin cuenta.

## Eventos y Kafka

Kafka es un almacenamiento más de datos personales (seudónimos): los topics guardan eventos durante su retención y los compactados, mientras exista la entidad. Por eso los eventos llevan el **contenido mínimo** ([ADR-0010](../adr/0010-mensajeria-con-kafka-y-eventos.md), [catálogo](eventos.md#campos-permitidos)):

- Solo UUID, códigos de catálogo, estados, fechas, versiones y los pocos campos de texto de la lista permitida (por ejemplo, `timeZone` o `reasonCode`). **Nunca** RUN, nombres, contacto, contenido clínico, motivos en texto libre, valores de búsqueda ni tokens.
- Por eso no hace falta cifrar el contenido de los eventos campo por campo: lo sensible no viaja. Si en el futuro un evento necesitara un dato de las clases `ID`, `CONTACT`, `PERS`, `SENS_HEALTH` o `SENS_OTHER` (por ejemplo, el contacto para un servicio de notificaciones), se cifra con un juego de claves propio del par productor–consumidor y requiere un ADR nuevo.
- La clave del mensaje es un UUID o un id compuesto de UUID (por ejemplo, `<practitionerId>:<patientId>`). Las claves también quedan en los logs del broker y del colector: por eso el colector de OpenTelemetry elimina el atributo de clave de mensaje ([ADR-0015](../adr/0015-observabilidad-distribuida.md)).
- Una prueba de contrato recorre los esquemas Avro de `contracts/avro` y falla si un campo de tipo `string` no está en la lista permitida.
- En tránsito: TLS en el broker en producción, autenticación de cada servicio (SASL SCRAM o mTLS) y ACL por topic: cada servicio solo escribe en sus topics y solo lee los que consume ([ADR-0013](../adr/0013-gateway-y-seguridad-entre-servicios.md)). En reposo: cifrado del disco del broker.
- Retención: la de cada topic está en el [catálogo de eventos](eventos.md#topics). Al borrar un paciente o una ficha al vencer su plazo de conservación, su último estado sigue en los topics compactados hasta que se publique una lápida (*tombstone*). El procedimiento queda pendiente para la fase de derechos de los titulares ([pendientes](../pending.md)).
- El Schema Registry solo guarda esquemas, nunca datos.

## Cifrado

- Algoritmo: AEAD AES-256-GCM (plantilla `AES256_GCM` de Tink). Cada columna cifrada es `bytea` y contiene el prefijo de 5 bytes de Tink (versión e id de la clave) más el nonce, el texto cifrado y la etiqueta.
- AAD: `"<esquema>.<tabla>.<columna>:" + id_fila` (UTF-8).
- Lugar: un componente `FieldCipher` en la librería `libs/platform-crypto`, invocado por los adaptadores de persistencia de cada servicio (por ejemplo, un `AttributeConverter` de JPA que recibe el contexto de la fila, o un mapeo explícito en el repositorio). El dominio trabaja con valores en claro y la entidad JPA guarda los cifrados.
- Contenido clínico: un JSON propio y versionado (`payload_schema_version`) por tipo de entrada, cifrado completo. No se guarda el JSON FHIR, para que el almacenamiento no dependa de la versión FHIR.

## Índice ciego (búsqueda sobre campos cifrados)

- `bidx = HMAC-SHA256(K_bidx[v], "<esquema>.<tabla>:<tipo>:" + normaliza(valor))`, con los 32 bytes completos y una columna `*_bidx_key_version`.
- Normalización del RUN: quitar puntos, guion y espacios, pasar el dígito verificador a mayúscula y validar el módulo 11 antes de calcular. Un RUN inválido se rechaza en el borde con `PATIENT_RUN_INVALID`.
- Usos: búsqueda exacta de paciente por RUN o documento y unicidad (`UNIQUE (run_bidx)`).
- Límites: revela si dos filas tienen el mismo valor. Además, el RUN tiene poca entropía (unas pocas decenas de millones de valores), así que **quien obtenga `K_bidx` puede recuperar los RUN por fuerza bruta**: esa clave se protege igual que las de cifrado y vive en un juego de claves separado.
- Sin truncar el HMAC (evita colisiones en el índice único). Sin búsqueda por prefijo ni por similitud.
- La búsqueda por RUN en la API va siempre en el cuerpo (`POST /fhir/r5/Patient/_search` o `POST /api/v1/patients/search`), nunca en la URL, para que no quede en los logs de acceso de proxies ni de balanceadores.

## Gestión de claves

| Juego de claves | Servicio | Uso | Rotación |
| --- | --- | --- | --- |
| `identity-pii` | `identity` | Identificación, contacto y personal | DEK anual o ante incidente; recifrado en segundo plano |
| `blind-index` | `identity` | HMAC de búsqueda | Solo ante incidente: recálculo controlado con versión de clave y ventana de doble lectura |
| `appointment-note` | `scheduling` | Motivo de la hora (si se aprueba) | DEK anual o ante incidente |
| `clinical` | `clinicalrecord` | Contenido de la ficha | DEK anual o ante incidente; recifrado en segundo plano |
| `audit-integrity` | `audit` | HMAC de filas de auditoría y puntos de control | Anual. Las claves anteriores se conservan durante toda la retención para poder verificar |

| Entorno | Dónde vive la KEK | Juegos de claves | Datos |
| --- | --- | --- | --- |
| Local (Compose) | Sin KEK: juego de claves de prueba en claro, en `.env` (valor de ejemplo en `.env.example`) | Generados para desarrollo | Solo ficticios |
| CI (Testcontainers) | Sin KEK: juego de claves de prueba en los recursos de prueba | Fijos de prueba | Solo ficticios |
| Staging o demo | KMS gestionado, clave de staging | Envueltos por la KEK de staging | Solo ficticios |
| Producción | KMS gestionado (HSM si el proveedor lo ofrece), clave de producción, rotación automática anual | Envueltos por la KEK de producción; se guardan como secreto | Reales |

- Salvo con el perfil `local` o `test` (y nunca junto a `prod` o `production`), cada servicio se niega a arrancar si recibe un juego de claves en claro o una clave de prueba conocida (hay una lista de huellas de las claves de prueba).
- Segregación: cada servicio tiene su propia identidad IAM y solo puede usar `Decrypt` sobre la KEK de sus juegos de claves; ningún servicio descifra los datos de otro. La administración de claves (crear, rotar, deshabilitar) la tiene un rol distinto del de DBA.
- Las claves solo están en memoria. En producción se deshabilitan los volcados de heap y los endpoints de Actuator `heapdump`, `threaddump`, `env` y `configprops`, porque expondrían claves y datos descifrados.
- Proveedor de KMS (AWS KMS, Google Cloud KMS, Azure Key Vault o HashiCorp Vault Transit): pendiente. Depende del hosting y de la región ([pendientes](../pending.md)). Tink trae integración nativa con AWS KMS y Google Cloud KMS; con los otros se necesita un adaptador.

## Otras protecciones

- TLS en todos los tramos. En producción, cada servicio conecta a su base con `sslmode=verify-full`, a Keycloak y al KMS por HTTPS, a Kafka con TLS, y a los demás servicios con mTLS que da la plataforma ([ADR-0013](../adr/0013-gateway-y-seguridad-entre-servicios.md)).
- Cifrado en reposo del disco y de los respaldos (lo da el servicio gestionado o el almacenamiento), además del cifrado de campos.
- Respaldos de cada base en dos ubicaciones con control de acceso. El reglamento de fichas pide una copia en el lugar de operación y otra en un centro de datos con «estricto control de acceso» (Decreto 41, art. 8, I b).

## Qué nunca va a logs, métricas, trazas ni mensajes de error

1. Ningún campo de las clases `ID`, `CONTACT`, `PERS`, `SENS_HEALTH`, `SENS_OTHER` ni `SECRET`.
2. Ningún identificador de paciente, **incluido su UUID sustituto**, ni el id del actor (puede ser un paciente). Para correlacionar con la auditoría se usa el `request_id`.
3. Cuerpos de petición y respuesta (REST y FHIR), query strings de búsqueda y parámetros de operaciones FHIR.
4. Tokens (`Authorization`, JWT, refresh), cookies, secretos de cliente, juegos de claves y respuestas del KMS.
5. Claves y contenido de los mensajes de Kafka. Los errores del consumidor registran topic, partición, offset y tipo de evento, nunca la clave ni el contenido; el mensaje fallido va al `.dlt`, que tiene la misma protección que el topic.
6. Parámetros SQL: el logger de parámetros de Hibernate está desactivado. El detalle de `PSQLException` tampoco se registra, porque una violación de unicidad o de `EXCLUDE` incluye los valores de la fila (por ejemplo, el profesional y el periodo). Cada `SQLState` se traduce a un código estable (`APPOINTMENT_SLOT_TAKEN`) sin el detalle.
7. Mensajes del validador FHIR con valores: se exponen como `OperationOutcome` con código y ruta (`Patient.identifier[0].value`), sin el valor.
8. En las métricas, solo etiquetas de baja cardinalidad: ruta como plantilla (`/fhir/r5/Patient/{id}`), método, estado, tipo de recurso, resultado y código de motivo.
9. En las trazas, `http.route` y nunca la URL completa; sin atributos con ids, sin texto SQL ni claves de mensajes. El colector de OpenTelemetry aplica una lista permitida de atributos como segunda barrera ([ADR-0015](../adr/0015-observabilidad-distribuida.md)).
10. PostgreSQL en producción: `log_statement = 'none'` y `log_parameter_max_length_on_error = 0` (a confirmar por `dba`).

**Cómo se hace cumplir:** una prueba «canario» de extremo a extremo (Compose con todos los servicios) crea pacientes ficticios con valores reconocibles (un RUN y un nombre únicos), recorre los flujos principales, incluidos los errores, y comprueba que esos valores y los UUID de paciente no aparecen en los logs de ningún servicio, en las trazas exportadas por el colector ni en el contenido de los topics de Kafka (salvo los UUID, permitidos en los eventos). Las reglas de ArchUnit prohíben pasar entidades y DTO de paciente a los métodos de logging, y la revisión aplica la lista anterior.
