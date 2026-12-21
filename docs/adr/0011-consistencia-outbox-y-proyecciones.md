# ADR-0011: Consistencia entre servicios: outbox, inbox, proyecciones y fallos

- Estado: Aceptado (aprobado por el usuario el 2026-12-21)
- Fecha: 2026-12-20
- Detalle: [catálogo de servicios](../arquitectura/servicios.md#contratos-entre-servicios), [catálogo de eventos](../arquitectura/eventos.md) y [modelo de datos](../arquitectura/modelo-datos.md#tablas-comunes-de-mensajería-y-proyecciones)

## Contexto
Cada servicio tiene su base ([ADR-0009](0009-microservicios-y-fronteras.md)) y publica en Kafka ([ADR-0010](0010-mensajeria-con-kafka-y-eventos.md)). Escribir en la base y publicar en Kafka son dos sistemas sin transacción común: si se publica y la transacción se revierte, se anuncia algo que no ocurrió; si se hace commit y la publicación falla, el cambio no llega nunca. Además, los servicios necesitan datos de otros en cada petición (los otorgamientos de rol para autorizar), y una llamada síncrona por petición acopla su disponibilidad.

## Decisión
1. **Outbox transaccional en cada servicio.** El caso de uso inserta el evento en `messaging.outbox_event` en la **misma transacción** que el cambio de dominio. Nada se publica directamente en Kafka desde un caso de uso.
   - El evento se serializa al escribirlo, en el formato del registro (byte mágico, id del esquema y Avro binario), con los id de esquema que el servicio resolvió y guardó en caché al arrancar. Así la transacción no depende del registro ni de Kafka.
   - Cada fila guarda el topic, la clave, el tipo de evento, el `eventId` (UUIDv7), la cabecera `traceparent` de la petición y `occurred_at`.
2. **Relay por sondeo** dentro del propio servicio (librería `platform-messaging`): una sola réplica activa por servicio, elegida con un *advisory lock* de PostgreSQL, lee las filas sin publicar en orden de `id`, las publica con el productor idempotente y marca `published_at`. Así se conserva el orden por clave. Si Kafka no responde, reintenta con espera exponencial; el backlog queda en la base. Las filas publicadas se borran a los 7 días.
3. **Consumidores idempotentes**:
   - **Proyecciones** (réplicas locales de solo lectura en el esquema `projection`): upsert que solo aplica el evento si su `aggregateVersion` es mayor que la guardada. Un duplicado o un evento atrasado no cambian nada.
   - **Manejadores con efectos** (por ejemplo, marcar una hora como `FULFILLED`): registran `(consumidor, eventId)` en `messaging.inbox_message` en la misma transacción que el efecto; si ya existe, se omiten. Las filas se borran a los 30 días, más que la retención de los topics de hechos (7 días).
   - Nunca hay claves foráneas hacia tablas de proyección: se pueden reconstruir desde Kafka.
4. **Proyecciones en vez de consultas síncronas** para los datos que se leen en cada petición:

   | Proyección | Fuente | Usada por | Para qué |
   | --- | --- | --- | --- |
   | Acceso (cuentas, perfil base, otorgamientos vigentes) | `vitacore.identity.access.v1` | `scheduling`, `clinicalrecord`, `audit` | Contexto del actor y autorización |
   | Directorio (sedes, especialidades, profesionales y sus roles por sede) | `vitacore.identity.directory.v1` | `scheduling`, `clinicalrecord` | Profesional activo en la sede y alcance `SITE` |
   | Estado del paciente | `vitacore.identity.patient.v1` | `scheduling`, `clinicalrecord` | Existencia y estado (sin datos personales) |
   | Horas | `vitacore.scheduling.appointment.v1` | `clinicalrecord`, `identity` | Relación tratante y vínculo atención–hora (`clinicalrecord`); alcance `LOOKUP` de pacientes (`identity`) |
   | Relación tratante | `vitacore.clinicalrecord.care-relationship.v1` | `identity` | Alcance `TREATING` al leer datos de un paciente |

5. **Límite de frescura fail-closed para la proyección de acceso.** `identity` publica un `AccessHeartbeat` cada 10 s por su outbox, en el mismo topic de una sola partición que los otorgamientos. Cada consumidor guarda la hora del último latido aplicado. Si pasaron más de **60 s**, el servicio **deniega los permisos de personal** (`DENY_AUTHZ_STALE`, auditado) hasta ponerse al día; los permisos `OWN` del paciente siguen. La alerta salta a los 15 s. Como el latido viaja por el mismo camino que una revocación (outbox, relay, broker y consumidor), su ausencia cubre cualquier tramo detenido. El objetivo normal de propagación de una revocación es p99 < 5 s.
6. **Sagas por coreografía, sin transacciones distribuidas.** Cada comando cambia un solo servicio. La única coordinación del MVP:
   - `clinicalrecord` registra la atención y publica `EncounterRegistered` en la misma transacción;
   - `scheduling` consume el evento y pasa la hora de `ARRIVED` a `FULFILLED` (idempotente);
   - si la hora ya no está en `ARRIVED` (por ejemplo, se anuló por error), `scheduling` no la cambia, publica `AppointmentFulfillmentRejected` y se alerta para revisión humana. **No hay compensación automática:** la atención es un hecho clínico inmutable (Ley 20.584, art. 12) y es el punto sin retorno de la saga.
7. **Llamadas síncronas entre servicios** (solo para comandos que necesitan el estado actual del dueño; en el MVP, `clinicalrecord` → `scheduling` al registrar una atención):
   - `RestClient` con *HTTP service clients* de Spring Framework 7; propaga el token del usuario ([ADR-0013](0013-gateway-y-seguridad-entre-servicios.md));
   - tiempos de espera: 500 ms de conexión y 2 s de respuesta;
   - reintentos: como mucho 2, solo en `GET` y ante errores de conexión o 503, con espera exponencial y *jitter*;
   - *circuit breaker* con Spring Cloud CircuitBreaker sobre Resilience4j (ventana de 20 llamadas, 50 % de fallas, 30 s abierto, 3 llamadas de prueba). Abierto → 503 `DEPENDENCY_UNAVAILABLE` con `Retry-After`, y el intento queda auditado como `ERROR`.
8. **Versionado de contratos:**

   | Contrato | Versión | Regla |
   | --- | --- | --- |
   | REST | Ruta `/api/v1` | Solo cambios aditivos; uno incompatible crea `/api/v2` y ambos conviven. `oasdiff` en la CI falla ante un cambio incompatible ([ADR-0014](0014-documentacion-de-api-y-codigo.md)) |
   | FHIR | Ruta `/fhir/r5` y versión de los perfiles | Igual que REST; otra versión FHIR es otra ruta |
   | Eventos | Sufijo `.v<N>` del topic y versión del esquema en el registro | `FULL_TRANSITIVE`; un cambio incompatible crea un topic nuevo ([ADR-0010](0010-mensajeria-con-kafka-y-eventos.md)) |
   | Librerías compartidas | La publicada por `vitacore-platform` | Cada servicio fija la versión que usa y se actualiza en su propio repositorio |

## Alternativas consideradas
- **Relay con CDC (Debezium y Kafka Connect, *outbox event router*):** menor latencia y sin sondeo, pero suma un clúster de Kafka Connect, replicación lógica en cada base y otra pieza que operar. Para este volumen, el sondeo basta. Se reconsidera si la latencia del relay supera el objetivo.
- **Consultas síncronas al dueño en cada petición** (por ejemplo, `identity` para cargar los otorgamientos): sin consistencia eventual y con revocación inmediata, pero `identity` pasaría a ser una dependencia síncrona de cada petición, con su latencia y su caída propagadas a todos. Descartada; se usa solo para los comandos del punto 7.

## Consecuencias
- Código propio pequeño (outbox, relay, inbox y aplicación de proyecciones) en `libs/platform-messaging`, con pruebas de integración contra PostgreSQL y Kafka reales.
- Consistencia eventual visible: una hora recién reservada da relación tratante en segundos, no en el mismo instante. Una revocación rige en segundos (y, como máximo, a los 60 s se bloquea el personal). Cambia la regla de producto sobre la revocación ([reglas del producto](../domain.md)); requiere ✅requisitos.
- Si `identity` cae más de 60 s, los demás servicios bloquean los permisos de personal: `identity` es un servicio de nivel 0 (al menos 2 réplicas en producción).
- Métricas y alertas nuevas: antigüedad del outbox, retraso de consumidores, frescura de proyecciones, registros en `.dlt` y estado de los *circuit breakers* ([ADR-0015](0015-observabilidad-distribuida.md)).
