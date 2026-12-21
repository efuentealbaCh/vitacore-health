# ADR-0012: Auditoría fail-closed distribuida con outbox de auditoría local

- Estado: Aceptado (aprobado por el usuario el 2026-12-21)
- Fecha: 2026-12-20
- Decisión del usuario: si no se puede registrar la auditoría, el acceso se bloquea (fail-closed); se mantiene con microservicios.
- Reemplaza: [ADR-0007](0007-auditoria-fail-closed.md). Se conservan su alcance, su contenido mínimo y su inmutabilidad en capas; cambia dónde y cómo se escribe el registro.
- Detalle: [modelo de datos](../arquitectura/modelo-datos.md#auditoría), [secuencias](../arquitectura/uml.md#auditoría-con-kafka-caído) y [mapeo a AuditEvent](../arquitectura/fhir.md#auditoría-como-auditevent)

## Contexto
El Decreto 41 de 2012 (art. 9) exige registrar «las fechas y personas que han accedido a las fichas», y la Ley 20.584 (art. 12) pide autenticidad del contenido y de sus cambios. En el monolito, el evento de auditoría se insertaba en la misma transacción que el acceso y en la misma base: si la inserción fallaba, el acceso no ocurría.

Con microservicios, el registro consolidado vive en el servicio `audit` y el acceso ocurre en otro servicio. Un servicio no puede bloquear un acceso esperando a que otro servicio confirme el registro sin acoplar su disponibilidad a la de ese otro, y sin una transacción distribuida no puede garantizar que «acceso hecho» y «evento registrado» ocurran juntos.

## Decisión
1. **El registro fail-closed es local.** Cada servicio que accede a datos auditables (`identity`, `scheduling` y `clinicalrecord`) inserta el evento en su propia tabla `messaging.audit_outbox` mediante `AuditRecorder` (librería `platform-audit`), **en la misma transacción que el acceso**:
   - acceso permitido: se decide, se inserta el evento (`PERMIT`), se lee o escribe el dato y se hace commit. Si la inserción falla, se revierte todo y el cliente recibe 503 `AUDIT_UNAVAILABLE` sin datos;
   - acceso denegado: el evento (`DENY`) se inserta en una transacción propia (`REQUIRES_NEW`) y luego se responde 403. Si también falla, se responde 503 y el acceso sigue denegado;
   - error después de permitir: el evento original se revierte con la transacción y un manejador registra `ERROR` en una transacción propia, como mejor esfuerzo;
   - las lecturas de la ficha usan transacciones de lectura y escritura (una `readOnly` no admitiría la inserción).

   El acceso y su evento son atómicos en la base del servicio dueño del dato: o existen ambos o ninguno. **No se añade un punto de falla nuevo**: si esa base no está, el dato tampoco.
2. **Consolidación asíncrona.** El relay del servicio ([ADR-0011](0011-consistencia-outbox-y-proyecciones.md)) publica las filas de `audit_outbox` en `vitacore.audit.access-event.v1` (evento `AccessAudited`). `audit` las consume y las inserta en `audit_event` con `ON CONFLICT DO NOTHING` sobre `(event_id, occurred_at)`; un duplicado no crea otra fila.
3. **Los accesos del propio `audit`** (consultas del `AUDITOR` o del paciente a su auditoría) se registran directamente en `audit_event` en la misma transacción, sin Kafka.
4. **Garantías:**

   | Propiedad | Cómo se cumple |
   | --- | --- |
   | No se pierde | El evento queda persistido con el acceso (mismo commit). El relay entrega al menos una vez y `audit` es idempotente. Las filas de `audit_outbox` no se borran hasta conciliarse |
   | Orden | No hace falta un orden global. Cada evento lleva `occurred_at` (reloj del servicio, sincronizado por NTP) y `recorded_at` (ingreso en `audit`). Las consultas ordenan por `occurred_at`. Por fuente, el relay publica en orden de `id` |
   | Inmutabilidad | En el servicio: el rol de la aplicación solo tiene `INSERT` y `SELECT` sobre `audit_outbox`, más `UPDATE` de `published_at` (un trigger rechaza cualquier otro cambio); sin `DELETE`. En `audit`: solo `INSERT` y `SELECT`, triggers contra `UPDATE`, `DELETE` y `TRUNCATE`, HMAC por fila (`audit-integrity`), punto de control diario encadenado y copia de los puntos de control en almacenamiento WORM (como en [ADR-0007](0007-auditoria-fail-closed.md)) |
   | Conciliación | Cada servicio publica a diario un `AuditSourceCheckpoint` (topic `vitacore.audit.source-checkpoint.v1`) con la cantidad y el resumen SHA-256 de los `eventId` de sus eventos del día anterior (UTC). `audit` lo compara con lo ingerido. Si no coincide, alerta y se pide reenviar el día: se reinician los `published_at` de esas filas, el relay las reenvía y `audit` descarta los duplicados |
   | Integridad en tránsito | TLS y ACL de Kafka: solo los principales de `identity`, `scheduling` y `clinicalrecord` escriben en el topic de auditoría ([ADR-0013](0013-gateway-y-seguridad-entre-servicios.md)). Firmar cada evento en el origen queda como endurecimiento futuro ([pendientes](../pending.md)) |

5. **Si Kafka cae:** los accesos siguen funcionando, porque el registro ya es durable en la base del servicio. El backlog de `audit_outbox` crece; la alerta salta si la fila sin publicar más antigua supera los 5 minutos. Al volver Kafka, el relay vacía el backlog en orden y `audit` lo ingiere. Mientras tanto, las consultas de auditoría están atrasadas: `audit` informa la frescura por fuente (hora del último evento ingerido) en cada respuesta, para que el `AUDITOR` sepa que el registro consolidado aún no está completo.
6. **Si `audit` cae:** los accesos siguen y los eventos esperan en Kafka (retención de 30 días en el topic) y en cada `audit_outbox`. Las consultas de auditoría no están disponibles.
7. **Retención local:** `audit_outbox` se particiona por mes. Una partición se elimina, con un procedimiento operativo del rol migrador (nunca desde la aplicación), cuando tiene más de 90 días y todos sus días están conciliados.
8. **Ingreso en `audit`:** `audit_event` se particiona por mes en `occurred_at` (no en `recorded_at`), para que la restricción única `(event_id, occurred_at)` detecte un reenvío aunque llegue otro día. Una partición por defecto recibe lo que no tenga partición; si recibe filas, se alerta. Los errores transitorios del consumidor se reintentan sin límite ([ADR-0010](0010-mensajeria-con-kafka-y-eventos.md)).
9. **Se mantienen de [ADR-0007](0007-auditoria-fail-closed.md):** el contenido mínimo (quién, qué, acción, resultado y motivo, propósito, cuándo e id de la petición; nunca datos clínicos ni valores de búsqueda), el alcance (ficha, datos de pacientes ajenos, horas de terceros, otorgamientos y perfiles, y todo intento denegado), la retención propuesta de 15 años y quién consulta la auditoría.

## Alternativas consideradas
- **Llamada síncrona al servicio `audit` antes de responder:** el registro consolidado estaría al día, pero cada acceso a la ficha dependería de la disponibilidad y la latencia de `audit`. Sin transacción distribuida, un tiempo de espera deja el resultado ambiguo: si `audit` guardó el evento y el acceso luego se revierte, queda un acceso fantasma; si se bloquea por precaución, `audit` se vuelve un punto único de falla de toda la ficha. Descartada.

## Consecuencias
- Fail-closed real con la misma garantía que el monolito: no hay acceso sin registro durable. Lo que se vuelve eventual es la consolidación y la consulta, no el registro.
- Hay dos lugares con datos de auditoría (el outbox local, temporal, y `audit`, definitivo). Ambos tienen las mismas restricciones de acceso e inmutabilidad, y el outbox local no se expone por API.
- Métricas y alertas nuevas: `vitacore.audit.outbox.oldest.age` (> 5 min), `vitacore.audit.write.failures` (> 0), `vitacore.audit.reconciliation.mismatches` (> 0), registros en `vitacore.audit.access-event.v1.dlt` (> 0) y filas en la partición por defecto (> 0).
- El reloj de cada servicio importa: NTP obligatorio y alerta si la diferencia entre `occurred_at` y `recorded_at` es negativa más allá de un margen.
