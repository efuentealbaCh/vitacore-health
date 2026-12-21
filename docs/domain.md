# Reglas del producto

Usa [el glosario](../GLOSSARY.md) para el vocabulario. [Producto](product.md) describe actores y alcance. Estas reglas salen de [la idea del proyecto](vitacore-health.md) y de las decisiones del usuario; el detalle por feature irá en [requisitos](requisitos/). Las reglas marcadas **(propuesta)** son del diseño técnico y esperan ✅requisitos. Cada regla indica qué servicio la hace cumplir ([servicios](arquitectura/servicios.md)).

## Agenda
- Un profesional nunca tiene dos horas que se superpongan en el tiempo. Lo hace cumplir el servicio `scheduling` al reservar y al reprogramar, con una restricción de su base de datos que también actúa ante reservas simultáneas. Si hay choque de horario, la operación se rechaza con un error estable y no cambia nada.
- Una hora solo se reserva dentro de la disponibilidad del profesional. Lo hace cumplir el servicio `scheduling`; fuera de la disponibilidad, la reserva se rechaza.
- Un paciente puede reservar, reprogramar y cancelar sus propias horas. `scheduling` comprueba que la hora es del paciente autenticado; si no, deniega.
- Reprogramar cambia la fecha u hora de la misma hora y guarda el cambio en su historial. Cancelar exige un código de motivo y libera el bloque. **(propuesta)**
- Una hora pasa a realizada (`FULFILLED`) solo cuando `clinicalrecord` registra su atención; `scheduling` lo aplica al recibir el evento. **(propuesta)**

## Perfiles y roles
- Cada usuario tiene un único perfil base: paciente, médico, administrativo o administrador. Solo un administrador lo cambia, nunca el propio usuario.
- Un usuario puede adquirir roles adicionales compatibles con su perfil base (por ejemplo, un médico que también es jefe de sede o paciente). Cada otorgamiento tiene alcance (global o por sede), vigencia, otorgante y motivo, y queda auditado. Lo hace cumplir el servicio `identity`.
- Solo un administrador otorga y revoca roles, y nadie se los otorga ni revoca a sí mismo. Las reglas de compatibilidad y vigencia máxima están en la [matriz de permisos](arquitectura/permisos.md).
- Un rol vencido deja de regir en la petición siguiente en todos los servicios. Un rol revocado deja de regir en `identity` en la petición siguiente y en los demás servicios en segundos (objetivo: menos de 5 s). Si un servicio lleva más de 60 s sin poder confirmar que sus datos de roles están al día, deniega todos los permisos de personal. Reemplaza a «un rol revocado deja de regir en la petición siguiente», que solo era posible con una base compartida (aprobado el 2026-12-21).
- Todo permiso de personal exige que el usuario haya iniciado sesión con MFA.

## Ficha clínica
- Un médico registra atenciones en la ficha clínica de los pacientes con los que tiene relación tratante. Lo hace cumplir el servicio `clinicalrecord`, que deniega a quien no tenga permiso.
- Un usuario sin permiso no puede ver una ficha ajena. El servicio dueño decide el permiso por recurso, no solo por rol (el gateway no decide permisos); el intento se deniega y queda auditado.
- El personal administrativo, los jefes de sede, los administradores y los auditores no acceden al contenido clínico, salvo que la misma persona sea médico con relación tratante (Ley 20.584, art. 13).
- Las entradas de la ficha no se borran ni se sobrescriben: se corrigen con una enmienda. La ficha se conserva al menos 15 años desde su última entrada.
- Un médico no registra entradas en su propia ficha. **(propuesta)**
- Un paciente puede leer su propia ficha, salvo las entradas que el profesional reserve. **(propuesta; pendiente de ✅requisitos y revisión legal)**

## Auditoría y datos sensibles
- Cada lectura y cambio de la ficha clínica, de los datos de pacientes de otras personas y de los roles genera un evento de auditoría con quién, qué, cuándo, propósito y resultado, incluidos los intentos denegados. Lo hace cumplir el servicio dueño del dato, que lo registra en su base antes de completar el acceso; el servicio `audit` lo consolida y lo concilia a diario.
- Si el evento de auditoría no se puede registrar en el servicio dueño, el acceso se bloquea (fail-closed) y no cambia nada. Si solo falla la mensajería o el servicio `audit`, el acceso sigue y el evento se entrega después, sin perderse.
- Los eventos de auditoría no se modifican ni se borran.
- Los campos sensibles se guardan cifrados en la base de datos y no aparecen en logs, métricas, trazas, URL ni mensajes de error. Qué campos son y cómo se cifran está en [datos sensibles](arquitectura/datos-sensibles.md). Lo hace cumplir la capa de persistencia de cada servicio, con sus propias claves. Los eventos entre servicios solo llevan identificadores seudónimos y códigos.
