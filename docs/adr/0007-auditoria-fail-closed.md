# ADR-0007: Auditoría fail-closed, síncrona y append-only

- Estado: **Reemplazado** por [ADR-0012](0012-auditoria-fail-closed-distribuida.md) (2026-12-20). Siguen vigentes, porque ADR-0012 los retoma: el contenido mínimo (punto 5), el alcance (punto 6), la inmutabilidad en capas (punto 4) y las consecuencias sobre retención y consulta.
- Fecha: 2026-12-20
- Decisión del usuario: si no se puede registrar la auditoría, el acceso se bloquea (fail-closed).

> Nota de reemplazo (2026-12-20): con microservicios, el registro consolidado vive en el servicio `audit` y el acceso ocurre en otro servicio, así que la escritura «en la misma base y la misma transacción que el acceso» ya no es posible tal como se describe abajo. ADR-0012 la cambia por un outbox de auditoría local en la misma transacción que el acceso, con publicación asíncrona a `audit`. El texto de abajo se conserva como historia y no se modificó; donde dice que se descarta el outbox, esa alternativa es justamente la que adopta ADR-0012, con el registro local como garantía fail-closed.
- Detalle: [modelo de datos](../arquitectura/modelo-datos.md#auditoría) y [mapeo a AuditEvent](../arquitectura/fhir.md#auditoría-como-auditevent)

## Contexto
Toda lectura o cambio de la ficha y todo intento denegado deben quedar registrados ([reglas del producto](../domain.md)). El reglamento de fichas clínicas (Decreto 41 de 2012 del Ministerio de Salud, art. 9) exige que el sistema registre «las fechas y personas que han accedido a las fichas». La Ley 20.584 (art. 12) pide asegurar la autenticidad del contenido y de sus cambios. Una auditoría asíncrona (evento en cola o log) podría perder registros sin que se note.

## Decisión
1. **Tabla propia `audit.audit_event`** en la misma base PostgreSQL, en el esquema del módulo `audit`. FHIR `AuditEvent` es solo su representación de lectura.
2. **Escritura síncrona en la transacción del acceso** con la API pública `AuditRecorder` del módulo `audit`:
   - acceso permitido: se decide, se inserta el evento (`PERMIT`), se lee o escribe el dato y se hace commit. Si la inserción falla, la transacción se revierte y el cliente recibe 503 `AUDIT_UNAVAILABLE` sin datos. La respuesta se construye después del commit, porque `@Transactional` va en el servicio;
   - acceso denegado: el evento (`DENY`) se inserta en una transacción propia (`REQUIRES_NEW`) y después se responde 403. Si esa inserción también falla, se responde 503 y el acceso sigue denegado;
   - error después de permitir: el evento original se revierte con la transacción. Un manejador registra un evento `ERROR` en una transacción propia, como mejor esfuerzo.
   - Las lecturas de la ficha usan transacciones de lectura y escritura, porque una transacción `readOnly` no admitiría la inserción del evento.
3. **No se usan eventos asíncronos** (ni el registro de publicaciones de Spring Modulith, ni colas, ni logs) para la auditoría de accesos.
4. **Inmutabilidad en capas**:
   - el rol de base de datos de la aplicación solo tiene `INSERT` y `SELECT` sobre el esquema `audit`; el dueño del esquema es el rol de migraciones, que la aplicación no usa en ejecución;
   - triggers que rechazan `UPDATE` y `DELETE` en la tabla;
   - un HMAC por fila (juego de claves `audit-integrity`, [ADR-0006](0006-cifrado-de-campos-y-gestion-de-claves.md)) y un punto de control diario encadenado (el hash de los eventos del día más el del punto anterior), que deja evidencia de una manipulación aunque la haga alguien con privilegios de DBA. En producción, los puntos de control se copian además a un almacenamiento WORM.
5. **Contenido mínimo**: quién (usuario, roles vigentes, cliente OAuth), qué (tipo y id del recurso, paciente afectado y sede), acción, resultado y código de motivo, propósito de uso, cuándo y el id de la petición. Nunca datos clínicos ni valores de búsqueda: para una búsqueda se registran los nombres de los parámetros, no sus valores.
6. **Alcance**: lecturas y cambios de la ficha y de los datos de pacientes de otras personas, horas de terceros, otorgamientos de roles y cambios de perfil, y los intentos denegados de cualquiera de ellos. Que un paciente lea sus propias horas también se audita, porque el volumen es bajo y simplifica la regla.

## Alternativas consideradas
- **Auditoría asíncrona** (outbox, cola o log estructurado): no bloquea al usuario si el almacén de auditoría cae, pero contradice la decisión fail-closed. Descartada.
- **Guardar directamente recursos FHIR `AuditEvent`** (JSON): consultar por paciente o por actor sería más caro y el esquema quedaría acoplado a la versión FHIR. Descartada; se expone como vista.
- **Encadenar el hash fila a fila**: serializa todas las inserciones en un único punto de bloqueo. Se reemplaza por el HMAC por fila más el punto de control diario.

## Consecuencias
- La disponibilidad de la ficha depende de la de la base de auditoría, que es la misma base: no se añade un punto de falla nuevo. La métrica `vitacore.audit.write.failures` dispara una alerta en cuanto sea mayor que cero.
- Cada lectura de la ficha genera una fila: la tabla se particiona por mes y se indexa por paciente y por actor. La retención propuesta es de al menos 15 años, igual que la ficha, y requiere revisión legal ([pendientes](../pending.md)).
- Quién puede consultar la auditoría: `AUDITOR` todo; el paciente, los accesos a su propia ficha (propuesta pendiente de ✅requisitos).
