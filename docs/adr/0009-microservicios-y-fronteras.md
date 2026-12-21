# ADR-0009: Microservicios, fronteras y datos por servicio

- Estado: Aceptado (aprobado por el usuario el 2026-12-21)
- Fecha: 2026-12-20
- Decisión del usuario: pasar del monolito modular a microservicios para demostrar conocimientos y buenas prácticas, con el mínimo de servicios defendible. Acepta el mayor costo y plazo.
- Reemplaza: el estilo «monolito modular» de [ADR-0001](0001-monolito-modular-y-stack-base.md) y la estrategia de módulos de [ADR-0008](0008-estrategia-de-modulos.md).
- Detalle: [catálogo de servicios](../arquitectura/servicios.md), [catálogo de eventos](../arquitectura/eventos.md) y [modelo de datos](../arquitectura/modelo-datos.md)

## Contexto
El diseño anterior era un solo desplegable con cuatro módulos (`identity`, `scheduling`, `clinicalrecord` y `audit`) y una base con un esquema por módulo. Ya prohibía las claves foráneas entre esquemas y el acceso a las tablas de otro módulo, así que las fronteras existen. Separarlas en servicios trae costos reales: consistencia eventual, mensajería, más infraestructura, pruebas distribuidas y operación de varios desplegables. Para una sola persona con agentes, eso multiplica el plazo ([plan de la fase 1](../arquitectura/fase-1-plan.md#estimación)).

Hay beneficios que no dependen de la demostración y que justifican cada frontera:
- **Aislamiento de los datos más sensibles.** La Ley 20.584 (art. 13) excluye de la ficha al personal no vinculado a la atención. Si la ficha vive en un servicio con base, credenciales y clave de cifrado propias, una falla de seguridad en la agenda (que usa todo el personal administrativo) no da acceso al contenido clínico ni a la identificación de los pacientes.
- **Auditoría independiente.** El registro de accesos tiene otra retención (15 años, propuesta), otro lector (`AUDITOR`) y reglas de inmutabilidad propias.
- **Ritmos de cambio distintos.** La agenda concentra las escrituras concurrentes; la identidad cambia poco.

## Decisión
1. **Cinco desplegables: cuatro servicios de negocio y un borde técnico.**

   | Servicio | Contexto del [glosario](../../GLOSSARY.md) | Dueño de | Base de datos | Juegos de claves |
   | --- | --- | --- | --- | --- |
   | `gateway` | Borde técnico | Nada (sin estado) | Ninguna | Ninguno |
   | `identity` | Identidad y organización; usuarios, perfiles y permisos | Usuarios, perfil base, otorgamientos de rol, pacientes (identificación y contacto), profesionales, roles del profesional, sedes, especialidades y prestador | `identity` | `identity-pii`, `blind-index` |
   | `scheduling` | Agenda | Disponibilidad, horas, historial de cambios de la hora y recordatorios | `scheduling` | `appointment-note` (solo si se aprueba el motivo de la hora) |
   | `clinicalrecord` | Ficha clínica | Ficha, atenciones, entradas clínicas, consentimientos y **relación tratante** | `clinicalrecord` | `clinical` |
   | `audit` | Seguridad y auditoría | Registro consolidado de eventos de auditoría, su integridad y la conciliación con cada fuente | `audit` | `audit-integrity` |

2. **Por qué cada frontera:**
   - `identity` reúne los datos maestros de personas y organización. Las restricciones entre ellos son locales (un otorgamiento exige una sede activa, un médico exige un profesional registrado, una cuenta enlaza con un paciente) y comparten el juego de claves de identificación y el índice ciego. Es el único servicio que puede descifrar un RUN.
   - `scheduling` concentra la concurrencia (reservas y choques de horario) y lo usa sobre todo el personal administrativo. No guarda identificación ni contenido clínico: solo identificadores sustitutos.
   - `clinicalrecord` guarda el contenido más sensible, con la regla de acceso más estricta. Calcula la relación tratante porque es la regla que gobierna el acceso a la ficha y necesita sus atenciones.
   - `audit` es un almacén de cumplimiento: solo agrega, tiene otra retención, otro lector y la única clave de integridad.
   - `gateway` es la única entrada externa: TLS, enrutamiento y validación del token. No tiene dominio ni decide permisos ([ADR-0013](0013-gateway-y-seguridad-entre-servicios.md)).
3. **Una base por servicio.** Cada servicio tiene su propia base PostgreSQL (no solo un esquema) y sus propios roles. Ningún servicio se conecta a la base de otro, no hay tablas compartidas ni claves foráneas entre servicios, y las referencias entre servicios son UUID. En producción, `clinicalrecord` y `audit` van además en instancias separadas de las demás.
4. **Cómo se comunican** ([ADR-0010](0010-mensajeria-con-kafka-y-eventos.md), [ADR-0011](0011-consistencia-outbox-y-proyecciones.md)):
   - Los cambios de estado se publican como eventos en Kafka mediante un **outbox transaccional**. Los servicios que necesitan datos de otro mantienen una **proyección local** de solo lectura (por ejemplo, los otorgamientos de rol vigentes para autorizar).
   - HTTP síncrono entre servicios solo para comandos que necesitan el estado actual del dueño. En el MVP hay uno: `clinicalrecord` consulta la hora a `scheduling` al registrar una atención.
   - Cada comando cambia los datos de un solo servicio. No hay transacciones distribuidas; la única coordinación (atención registrada → hora `FULFILLED`) es una saga por coreografía.
5. **Un repositorio por servicio** ([ADR-0002](0002-gradle-como-herramienta-de-build.md)): `vitacore-<servicio>`, más `vitacore-platform` para lo compartido. Cada servicio es una imagen y un despliegue independientes. Las librerías compartidas son solo técnicas (seguridad, cifrado, mensajería, auditoría local, FHIR, errores y observabilidad) y los esquemas de eventos, que son contratos. **Ninguna librería contiene tipos ni reglas de dominio.**
6. **Estructura interna de cada servicio** (reemplaza a Spring Modulith): paquete raíz `cl.vitacore.<servicio>` con `domain`, `application`, `web`, `fhir`, `messaging`, `persistence` y `config`. Reglas de ArchUnit comunes (en `libs/platform-test`), ejecutadas en `./gradlew test` de cada servicio:
   - `domain` no depende de Spring Web, JPA, Kafka, HAPI ni de los demás paquetes del servicio;
   - los controladores (`web`) y los proveedores FHIR (`fhir`) no usan `persistence`; llaman a `application`;
   - `@Transactional` solo en `application`; inyección por constructor; nada de `java.util.Date` ni `LocalDateTime` sin zona en la agenda;
   - las entidades JPA no salen de `persistence`;
   - ningún paquete de un servicio importa clases de otro servicio (el build ya lo impide, porque un servicio no depende de otro).
7. **Lo que no se separa (y por qué):**

   | Candidato | Decisión | Razón |
   | --- | --- | --- |
   | Notificaciones y recordatorios | Dentro de `scheduling` | El canal (correo, SMS) está pendiente; sin canal no hay lógica que separar. Con los eventos `ReminderDue`, un servicio `notification` se añade después sin tocar `scheduling` |
   | Pacientes y directorio aparte de cuentas y roles | Juntos en `identity` | Separarlos convertiría restricciones locales (claves foráneas, `EXCLUDE`) en validaciones distribuidas y repartiría el juego de claves de identificación |
   | Servicio central de autorización | No | Sería una llamada síncrona en cada petición, y el permiso depende de datos del recurso que solo conoce su dueño. Cada servicio decide con `platform-security` y su proyección local |
   | Fachada FHIR | No | Cada servicio expone sus recursos y el gateway enruta por tipo de recurso ([ADR-0004](0004-fhir-r5-con-hapi-fhir.md)) |
   | Descubrimiento de servicios y servidor de configuración | No | El DNS de Compose o del orquestador y las variables de entorno bastan |
   | BFF para clientes | No en el MVP | No hay frontend |

## Alternativas consideradas
- **Monolito modular** ([ADR-0001](0001-monolito-modular-y-stack-base.md), [ADR-0008](0008-estrategia-de-modulos.md)): un despliegue, transacciones locales y auditoría síncrona en la misma base. Es más simple y más rápido de construir. Se descarta por decisión del usuario; queda como referencia del costo que se acepta.
- **Más servicios** (directorio separado de identidad, `notification` y un servicio de autorización desde el inicio): más fronteras sin datos ni reglas que las justifiquen hoy, más dependencias síncronas y más infraestructura. Descartada.

## Consecuencias
- El plazo y el costo crecen; la estimación honesta y el recorte para una primera entrega demostrable están en el [plan de la fase 1](../arquitectura/fase-1-plan.md#estimación).
- Infraestructura nueva: Kafka, Schema Registry, gateway, colector de trazas y un backend de trazas. Cada pieza se justifica en su ADR.
- La autorización depende de proyecciones con consistencia eventual. La revocación de un rol deja de ser «en la petición siguiente» y pasa a «en segundos, con un límite fail-closed» ([ADR-0005](0005-perfiles-y-roles-adicionales.md)); cambia una regla del producto y requiere ✅requisitos.
- Se retira Spring Modulith; ArchUnit sigue como regla de estructura interna.
- Se pierden las consultas que cruzaban módulos en una transacción. Las búsquedas FHIR con `_include` o encadenadas entre recursos de servicios distintos no se soportan ([FHIR](../arquitectura/fhir.md)).
