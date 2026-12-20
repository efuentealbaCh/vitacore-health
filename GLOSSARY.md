# Glosario de VitaCore

VitaCore es un backend para agendar horas médicas y llevar la ficha clínica electrónica de los pacientes. Estos términos son el vocabulario común de código, documentos y agentes; usa siempre el término definido aquí. Entre paréntesis va el nombre en código (propuesta) y, si existe, el recurso FHIR equivalente.

## Identidad y organización
**Paciente** (`Patient`, FHIR `Patient`):
Persona que recibe atención y cuyos datos forman su ficha clínica; como usuario, es un perfil base o un rol adicional.
_Evitar_: cliente, usuario (cuando se habla del paciente).

**Profesional** (`Practitioner`, FHIR `Practitioner`):
Persona de salud que ofrece disponibilidad, atiende horas y registra atenciones en la ficha; su usuario tiene el perfil base médico.
_Evitar_: doctor, prestador.

**Especialidad** (`Specialty`):
Área clínica en la que se ofrece atención (por ejemplo, pediatría); un profesional atiende en una o más.
_Evitar_: servicio, área.

**Sede** (`Site`):
Lugar físico de la clínica o centro de salud donde se atiende una hora.
_Evitar_: sucursal, centro (como sinónimo de sede).

**Prestador** (`Organization`, FHIR `Organization`):
Clínica o centro de salud responsable de la ficha clínica y de los datos; un despliegue de VitaCore sirve a un prestador (propuesta).
_Evitar_: cliente, empresa.

## Usuarios, perfiles y permisos
**Usuario** (`UserAccount`):
Cuenta con la que una persona inicia sesión; se enlaza con Keycloak y tiene un perfil base.
_Evitar_: cuenta (sin calificar), login.

**Perfil base** (`BaseProfile`):
Lo que una persona es en el sistema, uno por usuario: paciente, médico, administrativo o administrador. Define qué roles adicionales puede adquirir.
_Evitar_: tipo de usuario, rol principal.

**Rol** (`Role`):
Conjunto de permisos que concede un otorgamiento: paciente, médico, administrativo, jefe de sede, administrador o auditor. El perfil base da su rol; los demás son roles adicionales.
_Evitar_: perfil (para un rol adicional), grupo.

**Rol adicional**:
Rol que un usuario adquiere además del de su perfil base (por ejemplo, un médico que también es jefe de sede o paciente), con alcance, vigencia, otorgante y motivo.
_Evitar_: rol secundario, permiso extra.

**Otorgamiento de rol** (`RoleGrant`):
Registro que concede un rol a un usuario con su alcance y vigencia; no se borra ni se edita, solo se revoca, y queda auditado.
_Evitar_: asignación (como sustantivo técnico), permiso.

**Alcance** (`scope`):
Parte de los datos sobre la que rige un rol o permiso: propio, propia agenda, sede, relación tratante, búsqueda exacta o global.
_Evitar_: ámbito, scope (en documentos; en código sí).

**Vigencia** (`validity`):
Intervalo de tiempo en que un otorgamiento de rol está activo.
_Evitar_: duración, expiración.

**Relación tratante** (`CareRelationship`):
Vínculo de un médico con un paciente que lo atiende o lo atenderá, que le permite acceder a su ficha clínica; la regla exacta está en [la matriz de permisos](docs/arquitectura/permisos.md).
_Evitar_: médico de cabecera, paciente asignado.

**Médico**:
Perfil base y rol de quien es profesional; accede a la ficha de sus pacientes por relación tratante.
_Evitar_: doctor.

**Administrativo**:
Perfil base o rol adicional del personal de la clínica que apoya la gestión de agenda y pacientes de una sede; no accede al contenido clínico.
_Evitar_: secretaria, recepción.

**Jefe de sede** (`SITE_MANAGER`):
Rol adicional que gestiona la disponibilidad, las horas y el personal de una sede; no accede al contenido clínico.
_Evitar_: director, encargado de sede.

**Administrador**:
Perfil base con la mayor capacidad de gestión del sistema (sedes, profesionales, usuarios y roles); no accede al contenido clínico.
_Evitar_: admin (en documentos), superusuario.

**Auditor** (`AUDITOR`):
Rol adicional que consulta la auditoría para cumplimiento y protección de datos; no accede al contenido clínico.
_Evitar_: fiscalizador, revisor.

**Prohibición explícita**:
Regla de autorización que deniega aunque un rol conceda el permiso (por ejemplo, un médico no escribe en su propia ficha).
_Evitar_: excepción, bloqueo.

## Agenda
**Disponibilidad** (`Availability`):
Bloques de tiempo en que un profesional puede atender en una sede.
_Evitar_: horario libre, agenda (para un bloque).

**Hora** (`Appointment`, FHIR `Appointment`):
Reserva de un paciente con un profesional en una fecha, hora y sede; es el término canónico (jerga chilena).
_Evitar_: cita, turno, consulta.

**Reserva**:
Acción de tomar una hora dentro de la disponibilidad de un profesional.
_Evitar_: agendamiento, booking.

**Reprogramación**:
Cambio de fecha u hora de una hora ya reservada.
_Evitar_: reagendamiento, cambio de cita.

**Cancelación**:
Anulación de una hora reservada.
_Evitar_: eliminación, baja.

**Choque de horario**:
Superposición en el tiempo de horas que no pueden coexistir (como mínimo, dos horas del mismo profesional); la agenda no la permite.
_Evitar_: conflicto, solapamiento (como término de producto).

**Recordatorio** (`Reminder`):
Aviso que un proceso programado envía antes de una hora reservada.
_Evitar_: notificación (en general), alerta.

## Ficha clínica
**Ficha clínica** (`ClinicalRecord`):
Registro electrónico de la historia de salud de un paciente: atenciones, diagnósticos, indicaciones, recetas, antecedentes y observaciones.
_Evitar_: historia clínica, expediente, ficha (sin calificar fuera de este glosario).

**Atención** (`Encounter`, FHIR `Encounter`):
Encuentro de un paciente con un profesional que este registra en la ficha.
_Evitar_: consulta, visita, hora (la hora es la reserva; la atención es lo que ocurre).

**Diagnóstico** (`Diagnosis`):
Condición de salud que el profesional determina en una atención.
_Evitar_: patología, enfermedad.

**Indicación** (`Instruction`):
Instrucción del profesional al paciente derivada de una atención.
_Evitar_: orden, recomendación.

**Receta** (`Prescription`):
Prescripción de medicamentos emitida en una atención.
_Evitar_: orden médica.

**Antecedente** (`MedicalHistoryItem`):
Dato previo de salud del paciente que se conserva en su ficha (por ejemplo, alergias o enfermedades anteriores).
_Evitar_: historial.

**Observación** (`Observation`, FHIR `Observation`):
Medición o hallazgo registrado sobre el paciente, como un signo vital.
_Evitar_: nota, comentario.

**Enmienda**:
Corrección de una entrada de la ficha que crea una entrada nueva y deja la anterior como enmendada; nunca se sobrescribe ni se borra.
_Evitar_: edición, modificación.

**Consentimiento informado** (`Consent`, FHIR `Consent`):
Decisión del paciente sobre un procedimiento o tratamiento que queda registrada en su ficha.
_Evitar_: autorización, permiso.

## Seguridad y auditoría
**Dato sensible**:
Dato de salud o que identifica a un paciente, protegido por las leyes chilenas 19.628 y 21.719.
_Evitar_: dato privado, dato confidencial.

**Campo cifrado**:
Columna de la base de datos que guarda un dato sensible cifrado en la aplicación.
_Evitar_: campo encriptado, campo oculto.

**Índice ciego** (`BlindIndex`):
HMAC de un valor normalizado (por ejemplo, el RUN) que permite buscarlo por igualdad exacta sin descifrar.
_Evitar_: hash (sin calificar), índice cifrado.

**Juego de claves** (`keyset`):
Conjunto versionado de claves de datos para un propósito (identificación, contenido clínico, índice ciego o integridad de la auditoría), envuelto por la clave maestra del KMS.
_Evitar_: llavero, clave (para el conjunto).

**Evento de auditoría** (`AuditEvent`):
Registro de quién accedió o cambió qué dato de la ficha o de un paciente, cuándo, con qué propósito y con qué resultado, incluidos los intentos denegados.
_Evitar_: log, traza (un log técnico no es auditoría).

**Fail-closed**:
Regla por la que, si el evento de auditoría no se puede registrar, el acceso se bloquea.
_Evitar_: modo seguro, fallback.

**Propósito de uso** (`PurposeOfUse`):
Motivo del acceso que queda en la auditoría: atención, emergencia, solicitud del paciente, operación o cumplimiento.
_Evitar_: razón (sin calificar).

## Interoperabilidad
**FHIR**:
Estándar HL7 para intercambiar información de salud como recursos con estructura definida; VitaCore usa la versión R5.
_Evitar_: HL7 (sin versión), API clínica.

**Recurso FHIR**:
Representación estándar de un concepto de salud que expone la API (por ejemplo, `Patient`, `Practitioner`, `Appointment`, `Encounter` u `Observation`); el mapeo completo está en [FHIR](docs/arquitectura/fhir.md).
_Evitar_: entidad FHIR, DTO FHIR.

**CL Core**:
Guía de implementación FHIR nacional de HL7 Chile (basada en R4); VitaCore reutiliza sus convenciones sin declarar conformidad.
_Evitar_: estándar chileno (sin nombre), MINSAL FHIR.
