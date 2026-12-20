# Campos sensibles, cifrado y gestión de claves

> Estado: **borrador técnico**, pendiente de ✅arquitectura y de revisión de `legal`. Decisión: [ADR-0006](../adr/0006-cifrado-de-campos-y-gestion-de-claves.md). Base legal resumida en [cumplimiento legal](legal-cumplimiento.md).

## Clasificación

| Código | Clase | Ejemplos | Regla general |
| --- | --- | --- | --- |
| `ID` | Identificación directa | RUN, pasaporte, nombres y apellidos | Cifrado (`identity-pii`). Búsqueda solo por índice ciego |
| `CONTACT` | Contacto | Correo, teléfono, domicilio | Cifrado (`identity-pii`) |
| `PERS` | Personal no sensible y cuasi identificador | Fecha de nacimiento, nacionalidad, ocupación, previsión | Cifrado (`identity-pii`) |
| `SENS_HEALTH` | Dato sensible de salud | Todo el contenido de la ficha, el motivo de la hora | Cifrado (`clinical`) |
| `SENS_OTHER` | Otro dato sensible (Ley 21.719, art. 2 g) | Identidad de género, origen étnico, situación socioeconómica | Cifrado (`identity-pii`) o no se recoge |
| `INFER` | Sensible por inferencia | Especialidad de una hora (por ejemplo, oncología) | En claro porque se necesita para consultar. Lo protegen la autorización y la auditoría |
| `PSEUDO` | Identificador sustituto | UUID de paciente, de hora o de usuario | En claro en la base; **nunca en logs, métricas ni trazas** |
| `OPER` | Operacional | Estados, fechas de registro, códigos de catálogo | En claro |
| `SECRET` | Secreto | Contraseñas, semillas OTP, credenciales WebAuthn, claves | Solo en Keycloak o en el KMS; nunca en la base de VitaCore |

Minimización (Ley 21.719, art. 3 c, proporcionalidad): no se recogen en el MVP el tramo de FONASA, el pueblo originario ni otros datos que ninguna funcionalidad usa. Añadir un campo sensible requiere ✅requisitos y actualizar esta tabla.

## Campos por entidad

### `identity`

| Entidad | Campo | Clase | Tratamiento | Por qué |
| --- | --- | --- | --- | --- |
| Paciente | `id` | PSEUDO | Claro | Clave para referenciar desde otros módulos |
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

### `scheduling`

| Entidad | Campo | Clase | Tratamiento | Por qué |
| --- | --- | --- | --- | --- |
| Disponibilidad | profesional, sede, especialidad, periodo | OPER | Claro | Sin datos de pacientes |
| Hora | `patient_id`, `practitioner_id`, `site_id` | PSEUDO | Claro | Consultas de agenda y restricción de choque |
| Hora | `specialty_id` | INFER | Claro | Se necesita para la agenda. Se compensa con autorización y auditoría |
| Hora | periodo, estado, código de cancelación | OPER | Claro | La cancelación solo admite códigos de catálogo, sin texto libre |
| Hora | nota del paciente (motivo) | SENS_HEALTH | Cifrado (`clinical`) | Revela salud. Opcional (pendiente de ✅requisitos) |

### `clinicalrecord`

| Entidad | Campo | Clase | Tratamiento | Por qué |
| --- | --- | --- | --- | --- |
| Ficha clínica | `id`, `patient_id`, fecha de creación, última entrada, conservar hasta | PSEUDO / OPER | Claro | Acceso y cálculo del plazo de conservación |
| Atención | hora, profesional, sede, periodo, estado | PSEUDO / OPER | Claro | Relación tratante y orden cronológico (Decreto 41, art. 6 c) |
| Atención | anamnesis, motivo, evolución, notas (`payload_enc`) | SENS_HEALTH | Cifrado (`clinical`) | Ley 20.584, art. 12 |
| Entrada clínica (diagnóstico, indicación, receta, antecedente, observación) | tipo, estado, autor, fecha, `supersedes_id` | OPER | Claro | Versionado y corrección sin borrar |
| Entrada clínica | contenido: códigos CIE-10 o LOINC, texto, valores y dosis (`payload_enc`) | SENS_HEALTH | Cifrado (`clinical`) | Incluso un código revela el diagnóstico |
| Consentimiento | tipo, fecha, profesional | OPER | Claro | |
| Consentimiento | decisión, documento o detalle (`payload_enc`) | SENS_HEALTH | Cifrado (`clinical`) | Un rechazo de tratamiento es dato de salud |

### `audit`

| Campo | Clase | Tratamiento | Por qué |
| --- | --- | --- | --- |
| `actor_user_id`, `patient_id`, `resource_id`, `site_id` | PSEUDO | Claro | Responder quién accedió a qué. El acceso a la tabla está restringido |
| `source_ip` | PERS (del actor) | Claro | Investigación de incidentes. Lo ve solo `AUDITOR` |
| acción, resultado, motivo, propósito y tipo de recurso | OPER | Claro | Códigos de catálogo |
| `row_hmac` | Integridad | HMAC (`audit-integrity`) | Deja evidencia de una manipulación |
| Datos clínicos y valores de búsqueda | — | **No se guardan** | Minimización |

### Keycloak

Keycloak guarda el usuario, el correo, el hash de la contraseña, las semillas OTP, las credenciales WebAuthn y los eventos de inicio de sesión, en su propia base de datos (separada de la de VitaCore). **El RUN no se guarda en Keycloak** (el nombre de usuario es el correo): sus eventos y logs incluyen el nombre de usuario. Si después se integra ClaveÚnica, que identifica por RUN, se rediseña.

## Cifrado

- Algoritmo: AEAD AES-256-GCM (plantilla `AES256_GCM` de Tink). Cada columna cifrada es `bytea` y contiene el prefijo de 5 bytes de Tink (versión e id de la clave) más el nonce, el texto cifrado y la etiqueta.
- AAD: `"<esquema>.<tabla>.<columna>:" + id_fila` (UTF-8).
- Lugar: un componente `FieldCipher` en `platform.crypto`, invocado por los adaptadores de persistencia de cada módulo (por ejemplo, un `AttributeConverter` de JPA que recibe el contexto de la fila, o un mapeo explícito en el repositorio). El dominio trabaja con valores en claro y la entidad JPA guarda los cifrados.
- Contenido clínico: un JSON propio y versionado (`payload_schema_version`) por tipo de entrada, cifrado completo. No se guarda el JSON FHIR, para que el almacenamiento no dependa de la versión FHIR.

## Índice ciego (búsqueda sobre campos cifrados)

- `bidx = HMAC-SHA256(K_bidx[v], normaliza(valor))`, con los 32 bytes completos y una columna `*_bidx_key_version`.
- Normalización del RUN: quitar puntos, guion y espacios, pasar el dígito verificador a mayúscula y validar el módulo 11 antes de calcular. Un RUN inválido se rechaza en el borde con `PATIENT_RUN_INVALID`.
- Usos: búsqueda exacta de paciente por RUN o documento y unicidad (`UNIQUE (run_bidx)`).
- Límites: revela si dos filas tienen el mismo valor. Además, el RUN tiene poca entropía (unas pocas decenas de millones de valores), así que **quien obtenga `K_bidx` puede recuperar los RUN por fuerza bruta**: esa clave se protege igual que las de cifrado y vive en un juego de claves separado.
- Sin truncar el HMAC (evita colisiones en el índice único). Sin búsqueda por prefijo ni por similitud.
- La búsqueda por RUN en la API va siempre en el cuerpo (`POST /fhir/r5/Patient/_search` o `POST /api/v1/patients/search`), nunca en la URL, para que no quede en los logs de acceso de proxies ni de balanceadores.

## Gestión de claves

| Juego de claves | Uso | Rotación |
| --- | --- | --- |
| `identity-pii` | Identificación, contacto y personal | DEK anual o ante incidente; recifrado en segundo plano |
| `clinical` | Contenido de la ficha y motivo de la hora | Igual |
| `blind-index` | HMAC de búsqueda | Solo ante incidente: recálculo controlado con versión de clave y ventana de doble lectura |
| `audit-integrity` | HMAC de filas de auditoría y puntos de control | Anual. Las claves anteriores se conservan durante toda la retención para poder verificar |

| Entorno | Dónde vive la KEK | Juegos de claves | Datos |
| --- | --- | --- | --- |
| Local (Compose) | Sin KEK: juego de claves de prueba en claro, en `.env` (valor de ejemplo en `.env.example`) | Generados para desarrollo | Solo ficticios |
| CI (Testcontainers) | Sin KEK: juego de claves de prueba en los recursos de prueba | Fijos de prueba | Solo ficticios |
| Staging o demo | KMS gestionado, clave de staging | Envueltos por la KEK de staging | Solo ficticios |
| Producción | KMS gestionado (HSM si el proveedor lo ofrece), clave de producción, rotación automática anual | Envueltos por la KEK de producción; se guardan como secreto | Reales |

- Con el perfil `prod`, la aplicación se niega a arrancar si recibe un juego de claves en claro o una clave de prueba conocida (hay una lista de huellas de las claves de prueba).
- Segregación: la identidad IAM de la aplicación solo puede usar `Decrypt` sobre su KEK. La administración de claves (crear, rotar, deshabilitar) la tiene un rol distinto del de DBA.
- Las claves solo están en memoria. En producción se deshabilitan los volcados de heap y los endpoints de Actuator `heapdump`, `threaddump`, `env` y `configprops`, porque expondrían claves y datos descifrados.
- Proveedor de KMS (AWS KMS, Google Cloud KMS, Azure Key Vault o HashiCorp Vault Transit): pendiente. Depende del hosting y de la región ([pendientes](../pending.md)). Tink trae integración nativa con AWS KMS y Google Cloud KMS; con los otros se necesita un adaptador.

## Otras protecciones

- TLS en todos los tramos. En producción, la aplicación conecta a PostgreSQL con `sslmode=verify-full`, y a Keycloak y al KMS por HTTPS.
- Cifrado en reposo del disco y de los respaldos (lo da el servicio gestionado o el almacenamiento), además del cifrado de campos.
- Respaldos en dos ubicaciones con control de acceso. El reglamento de fichas pide una copia en el lugar de operación y otra en un centro de datos con «estricto control de acceso» (Decreto 41, art. 8, I b).

## Qué nunca va a logs, métricas, trazas ni mensajes de error

1. Ningún campo de las clases `ID`, `CONTACT`, `PERS`, `SENS_HEALTH`, `SENS_OTHER` ni `SECRET`.
2. Ningún identificador de paciente, **incluido su UUID sustituto**, ni el id del actor (puede ser un paciente). Para correlacionar con la auditoría se usa el `request_id`.
3. Cuerpos de petición y respuesta (REST y FHIR), query strings de búsqueda y parámetros de operaciones FHIR.
4. Tokens (`Authorization`, JWT, refresh), cookies, secretos de cliente, juegos de claves y respuestas del KMS.
5. Parámetros SQL: el logger de parámetros de Hibernate está desactivado. El detalle de `PSQLException` tampoco se registra, porque una violación de unicidad o de `EXCLUDE` incluye los valores de la fila (por ejemplo, el profesional y el periodo). Cada `SQLState` se traduce a un código estable (`APPOINTMENT_SLOT_TAKEN`) sin el detalle.
6. Mensajes del validador FHIR con valores: se exponen como `OperationOutcome` con código y ruta (`Patient.identifier[0].value`), sin el valor.
7. En las métricas, solo etiquetas de baja cardinalidad: ruta como plantilla (`/fhir/r5/Patient/{id}`), método, estado, tipo de recurso, resultado y código de motivo.
8. En las trazas, `http.route` y nunca la URL completa. Sin atributos con ids.
9. PostgreSQL en producción: `log_statement = 'none'` y `log_parameter_max_length_on_error = 0` (a confirmar por `dba`).

**Cómo se hace cumplir:** una prueba de integración «canario» crea pacientes ficticios con valores reconocibles (un RUN y un nombre únicos), recorre los flujos principales, incluidos los errores, y comprueba que esos valores y los UUID de paciente no aparecen en la salida de logs capturada. Las reglas de ArchUnit prohíben pasar entidades y DTO de paciente a los métodos de logging, y la revisión aplica la lista anterior.
