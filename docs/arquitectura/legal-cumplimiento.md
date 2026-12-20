# Cumplimiento legal (Chile): requisitos técnicos

> **BORRADOR TÉCNICO. NO ES ASESORÍA LEGAL.** Lo redactó el arquitecto para traducir normas a requisitos de diseño. **Requiere revisión de `legal` y de un abogado humano** antes de usarse para decidir cumplimiento. Solo se citan artículos cuyo texto se leyó en la Biblioteca del Congreso Nacional (LeyChile) el 2026-12-20. Lo que no se pudo verificar está marcado así y en la [lista final](#lo-que-no-se-pudo-verificar).

## Normas revisadas

| Norma | Qué regula | Estado según LeyChile (consulta del 2026-12-20) |
| --- | --- | --- |
| [Ley 19.628](https://www.bcn.cl/leychile/navegar?idNorma=141599) | Protección de la vida privada (datos personales) | Texto vigente hasta el **2027-10-14**. Lo reemplazan las modificaciones de la Ley 21.719 |
| [Ley 21.719](https://www.bcn.cl/leychile/navegar?idNorma=1209272) | Modifica la Ley 19.628 (pasa a llamarse ley sobre Protección de los Datos Personales) y crea la Agencia de Protección de Datos Personales | Publicada el 2024-12-13. **Entra en vigencia el 15-10-2027**: el art. 1° transitorio fue modificado por la **Ley 21.855 (D.O. 23-11-2026)**. Antes la fecha era el 01-12-2026 |
| [Ley 20.584](https://www.bcn.cl/leychile/navegar?idNorma=1039348) | Derechos y deberes de los pacientes, incluida la ficha clínica | Última versión vigente desde el 2026-02-16 |
| [Ley 21.668](https://www.bcn.cl/leychile/navegar?idNorma=1203827) | Modifica la Ley 20.584 para la interoperabilidad de las fichas clínicas | D.O. 2024-05-28 |
| [Decreto 41 de 2012, Ministerio de Salud](https://www.bcn.cl/leychile/navegar?i=1046753) | Reglamento sobre fichas clínicas | Versión única de 2012-12-15. **No pude verificar** si ya se actualizó como ordena la Ley 21.668 (art. 3° transitorio de la Ley 20.584: 18 meses) |
| [Ley 21.663](https://www.bcn.cl/leychile/navegar?idNorma=1202434) | Marco de ciberseguridad | Vigente. Su aplicabilidad a VitaCore requiere análisis legal |

**Consecuencia para el diseño:** VitaCore se diseña desde ya para cumplir el texto de la Ley 21.719, porque entra en vigencia el 15-10-2027, durante la vida esperada del sistema, y sus exigencias técnicas incluyen las de la Ley 19.628 vigente. Hasta esa fecha rige la Ley 19.628 en su texto actual.

**Roles:** el prestador de salud (la clínica) es el responsable de los datos y de la ficha. Si VitaCore se opera como servicio para la clínica, quien lo opera actúa como mandatario o encargado (Ley 21.719, art. 15 bis) y necesita un contrato con la clínica. Esto debe confirmarlo `legal`.

## Requisitos técnicos derivados

Estados: **Diseñado** (cubierto en esta documentación), **Pendiente de requisitos** (necesita ✅requisitos), **Requiere legal** (necesita interpretación) y **Fuera del MVP**.

### Datos sensibles y licitud

| # | Fuente (texto verificado) | Requisito técnico | Dónde | Estado |
| --- | --- | --- | --- | --- |
| L1 | Ley 20.584, art. 12: toda la información de la ficha y de los estudios «será considerada como dato sensible». Ley 19.628, art. 2 g (vigente) y Ley 21.719, art. 2 g: los datos relativos a la salud son datos personales sensibles; el nuevo texto añade el perfil biológico, los datos biométricos y la identidad de género | Clasificación de campos, cifrado del contenido clínico y de la identificación, y acceso por relación tratante | [Datos sensibles](datos-sensibles.md), [ADR-0006](../adr/0006-cifrado-de-campos-y-gestion-de-claves.md) | Diseñado |
| L2 | Ley 19.628, art. 10 (vigente): los datos sensibles no se tratan salvo que la ley lo autorice, haya consentimiento o sean necesarios para otorgar beneficios de salud. Ley 21.719, arts. 16 y 16 bis: los datos de salud solo se tratan para los fines de las leyes sanitarias; sin consentimiento, entre otros casos, cuando es necesario para «diagnóstico médico, prestación de asistencia o tratamiento de tipo sanitario» (art. 16 bis e) | Cada tratamiento se registra con su finalidad y su base de licitud. El propósito de uso queda en cada evento de auditoría. El contenido clínico no se usa para otros fines (analítica, pruebas, demo) | [ADR-0012](../adr/0012-auditoria-fail-closed-distribuida.md), [permisos](permisos.md) | Diseñado (técnico); el registro de finalidades **Requiere legal** |
| L3 | Ley 21.719, art. 16 bis: prohíbe tratar datos de salud recogidos en el ámbito laboral, de seguros y otros, salvo excepción legal | Sin integraciones con empleadores ni aseguradoras. Las exportaciones solo se hacen al titular o a quien la ley indica | [Permisos](permisos.md) | Diseñado |
| L4 | Ley 21.719, art. 3 (finalidad, proporcionalidad, calidad, seguridad, confidencialidad) | Minimización (no se recogen campos sin uso), datos de prueba siempre ficticios, ningún dato real fuera de producción | [Datos sensibles](datos-sensibles.md#clasificación) | Diseñado |
| L5 | Ley 21.719, art. 14 quáter: protección desde el diseño y por defecto | Denegación por defecto, MFA para el personal, alcance mínimo de cada rol y búsquedas siempre acotadas a un paciente | [Permisos](permisos.md), [ADR-0005](../adr/0005-perfiles-y-roles-adicionales.md) | Diseñado |
| L6 | Ley 21.719, art. 16 quáter: datos de niños, niñas y adolescentes | Representante legal en la ficha. Reglas de acceso del tutor y del adolescente a su propia ficha | — | **Requiere legal** y Pendiente de requisitos |

### Ficha clínica

| # | Fuente (texto verificado) | Requisito técnico | Dónde | Estado |
| --- | --- | --- | --- | --- |
| F1 | Decreto 41, art. 6: contenido mínimo. Identificación del paciente (nombre, documento, sexo, fecha de nacimiento, domicilio, contacto, ocupación, representante legal y sistema de salud); número de ficha y prestador; registro cronológico y fechado de todas las atenciones; decisiones del paciente, como los consentimientos informados | Los campos de `identity.patient`, el `clinical_record` con su id y el prestador, las atenciones ordenadas y los consentimientos | [Modelo de datos](modelo-datos.md) | Diseñado |
| F2 | Decreto 41, art. 7: confirmar los datos de identificación en cada atención; nuevos registros «con la identificación del profesional que la otorga y su firma» | La atención exige confirmar la identificación; cada entrada guarda su autor y se expone como `Provenance`. **El tipo de firma (simple o avanzada, Ley 19.799) no lo pude determinar** | [FHIR](fhir.md) | Autoría diseñada; firma **Requiere legal** |
| F3 | Ley 20.584, art. 12: asegurar «la autenticidad de su contenido y de los cambios efectuados en ella». Decreto 41, art. 8: repositorio que garantice registros completos, acceso oportuno, conservación, confidencialidad y autenticidad | Entradas de la ficha inmutables (solo enmiendas), HMAC de la auditoría y triggers que impiden borrar | [Modelo de datos](modelo-datos.md#ficha-clínica-autenticidad-conservación-y-relación-tratante) | Diseñado |
| F4 | Ley 20.584, art. 13: los terceros no relacionados directamente con la atención no acceden a la ficha, «Ello incluye al personal de salud y administrativo del mismo prestador, no vinculado a la atención». El mismo artículo enumera quiénes pueden acceder (letras a a h) | Relación tratante y prohibición `DENY_NON_CLINICAL_STAFF`. Los accesos de tribunales, fiscales, ISP, Ministerio de Salud y Superintendencias se atienden con un procedimiento fuera del sistema (exportación aprobada y auditada) | [Permisos](permisos.md) | Diseñado; el procedimiento para terceros legales **Requiere legal** |
| F5 | Decreto 41, art. 9: el sistema «debe llevar registro de las fechas y personas que han accedido a las fichas» | Auditoría fail-closed de todo acceso, también de los denegados, en cada servicio y consolidada en el servicio `audit` | [ADR-0012](../adr/0012-auditoria-fail-closed-distribuida.md) | Diseñado |
| F6 | Ley 20.584, art. 13: conservar la ficha «por un período de al menos quince años». Decreto 41, art. 11: durante al menos quince años «contados desde el último ingreso de información». Art. 12: después puede eliminarse asegurando confidencialidad y destrucción efectiva | `retain_until` = última entrada + 15 años. Proceso de eliminación aprobado (rol `clinicalrecord_retention`) que también caduca los respaldos y publica lápidas en los topics de Kafka compactados | [Modelo de datos](modelo-datos.md) | Diseñado; el proceso de eliminación queda Fuera del MVP |
| F7 | Decreto 41, art. 8, I: respaldar en cada incorporación, una copia en el lugar de operación y otra en un centro con estricto control de acceso, barreras frente a accesos no autorizados y restauración del servicio en el menor tiempo posible | Respaldos continuos de cada base (PITR con archivado de WAL), segunda ubicación, cifrado, pruebas de restauración periódicas, y RPO y RTO definidos. Con una base por servicio, restaurar una sola exige reconciliar las proyecciones de los demás ([modelo de datos](modelo-datos.md#respaldos-y-restauración-con-varias-bases)) | [Plan de la fase 1](fase-1-plan.md#entornos-y-secretos) | Diseño de operación; RPO y RTO **Pendiente de requisitos** |
| F8 | Ley 20.584, art. 13 (Leyes 21.541 y 21.668): la ficha electrónica y sus sistemas deben estar «diseñados para interoperar»; el Ministerio de Salud determina los estándares | API FHIR R5 y salida prevista a R4 con CL Core. **No pude verificar qué estándar fijó el Ministerio de Salud** | [ADR-0004](../adr/0004-fhir-r5-con-hapi-fhir.md) | **Requiere legal** (y del usuario) |
| F9 | Ley 20.584, art. 13: el titular puede pedir «la entrega gratuita y sin dilaciones indebidas de una copia íntegra» en un formato estructurado, de uso común y que se pueda portar, según la norma técnica del Ministerio de Salud | Operación `Patient/$everything` que entrega un `Bundle` JSON R5, solicitada por el titular y auditada. **No pude verificar la norma técnica** | [FHIR](fhir.md) | Fuera del MVP (fase 3 o 4); **Requiere legal** |
| F10 | Ley 20.584, art. 23: el profesional puede reservar información o restringir el acceso del titular a su ficha por los efectos en su salud mental, informando al representante | Marca `restricted_from_patient` por entrada, que se excluye de la lectura `OWN` y queda auditada | [Modelo de datos](modelo-datos.md) | Pendiente de requisitos |
| F11 | Ley 20.584, art. 14: consentimiento informado, por regla general verbal, pero por escrito en intervenciones quirúrgicas y procedimientos invasivos, entre otros | Registro de consentimientos (`Consent`) vinculado a la atención | [Modelo de datos](modelo-datos.md) | Diseñado (registro); su flujo, Pendiente de requisitos |

### Derechos de los titulares (Ley 21.719, vigente desde el 15-10-2027)

| # | Fuente (texto verificado) | Requisito técnico | Estado |
| --- | --- | --- | --- |
| D1 | Art. 4: derechos de acceso, rectificación, supresión, oposición, portabilidad y bloqueo; los herederos pueden ejercerlos | Flujo de solicitudes de titulares (`data_subject_request`) con identificación del solicitante y de su representante | Fuera del MVP; **Requiere legal** |
| D2 | Art. 11: el responsable acusa recibo y responde «a más tardar dentro de los treinta días corridos», prorrogables una vez hasta por otros treinta, y guarda los respaldos que prueban la respuesta | Plazo calculado y alertas de vencimiento. Se guarda la evidencia de la respuesta | Fuera del MVP |
| D3 | Art. 5: el acceso incluye los destinatarios a quienes se comunicaron los datos | La auditoría permite responder quién accedió a los datos de un titular (índice por `patient_id`) | Diseñado |
| D4 | Art. 6: rectificación | Corrección de la identificación con motivo y auditoría. En la ficha, por enmienda, nunca sobrescribiendo | Diseñado |
| D5 | Art. 7: supresión. No procede cuando el tratamiento es necesario para cumplir una obligación legal (ii) o por razones de interés público en salud pública (iv) | La ficha no se suprime dentro de su plazo de conservación (F6). Los datos sin obligación de conservar (por ejemplo, el contacto para recordatorios) sí se pueden suprimir. Una supresión también publica lápidas en los topics compactados que guardan ids del titular ([datos sensibles](datos-sensibles.md#eventos-y-kafka)) | **Requiere legal** |
| D6 | Art. 8 ter: bloqueo temporal mientras se resuelve una solicitud | Estado de bloqueo por titular que suspende los tratamientos no asistenciales (por ejemplo, los recordatorios) | Fuera del MVP; **Requiere legal** |
| D7 | Art. 9: portabilidad (tratamiento automatizado basado en el consentimiento) | La misma exportación que F9 | **Requiere legal**: la base de licitud de la atención no es el consentimiento |

### Seguridad e incidentes

| # | Fuente (texto verificado) | Requisito técnico | Estado |
| --- | --- | --- | --- |
| S1 | Ley 21.719, art. 14 quinquies: medidas según el riesgo, entre ellas «la seudonimización y el cifrado», confidencialidad, integridad, disponibilidad y resiliencia, capacidad de restaurar y verificación regular de su eficacia; el responsable debe poder acreditarlas | ADR-0006 y ADR-0012, respaldos (F7), análisis de seguridad en la CI, revisión de `seguridad` en cada cambio sensible y pruebas de penetración antes de producción. La evidencia queda versionada en `docs/` | Diseñado; las pruebas de penetración son Fuera del MVP |
| S2 | Ley 21.719, art. 14 sexies: reportar a la Agencia «por los medios más expeditos posibles y sin dilaciones indebidas» las vulneraciones con riesgo razonable; registrar su naturaleza, efectos, categorías de datos, número aproximado de titulares y medidas; si afectan datos sensibles, comunicarlo también a cada titular en lenguaje claro | Procedimiento de respuesta a incidentes. La auditoría permite acotar los titulares afectados en una ventana de tiempo. Registro de incidentes. Alertas de denegaciones anómalas y de fallas de auditoría. La ley no fija un plazo en horas | Procedimiento **Requiere legal**; capacidades técnicas diseñadas |
| S3 | Ley 21.663, art. 9: las instituciones del art. 4 reportan al CSIRT Nacional una alerta temprana dentro de 3 horas, una actualización dentro de 72 horas y un informe final dentro de 15 días corridos. Entre los servicios esenciales se mencionan la «prestación institucional de salud por entidades tales como hospitales, clínicas, consultorios y centros médicos» y los «servicios de tecnología de la información gestionados por terceros» | Si aplica: un runbook con esos plazos, alertas en tiempo real y una persona de guardia | **Requiere legal**: si la clínica o el operador de VitaCore está obligado |
| S4 | Ley 21.719, art. 15 ter: evaluación de impacto obligatoria, entre otros casos, para el «tratamiento masivo de datos o a gran escala» y para el de datos sensibles en las excepciones al consentimiento | Evaluación de impacto antes de producción, apoyada en esta documentación | **Requiere legal** |
| S5 | Ley 21.719, art. 14 bis: deber de secreto | Mínimo privilegio, sin acceso directo a la base de producción para el personal de desarrollo y acceso de emergencia auditado | Diseñado |
| S6 | Ley 21.719, arts. 27 y 28: transferencia internacional | Elegir el hosting y la región sabiendo que, fuera de Chile, se aplican estas reglas | Pendiente de decisión del usuario y **Requiere legal** |
| S7 | Ley 21.719, art. 50: el responsable «podrá designar» un delegado de protección de datos | Rol `AUDITOR` para el delegado o el encargado de cumplimiento | Diseñado |
| S8 | Ley 21.719, art. 3 (proporcionalidad y seguridad) y art. 14 quinquies (seudonimización) aplicados a la mensajería | Los eventos de Kafka solo llevan identificadores seudónimos y códigos, nunca datos de identificación ni de salud; retención acotada por topic, ACL por servicio, TLS y cifrado en reposo del broker. Kafka y sus respaldos cuentan como otro lugar donde hay datos personales seudónimos | Diseñado ([datos sensibles](datos-sensibles.md#eventos-y-kafka)); que la retención de cada topic sea aceptable **Requiere legal** |

## Lo que no se pudo verificar

1. Qué estándar de interoperabilidad (versión FHIR o guía) fijó el Ministerio de Salud según el art. 13 de la Ley 20.584, y si exige CL Core.
2. Si el reglamento de fichas clínicas (Decreto 41) se actualizó tras la Ley 21.668: LeyChile solo muestra la versión de 2012.
3. La norma técnica del Ministerio de Salud sobre el formato de la copia íntegra de la ficha.
4. El tipo de firma exigido para los registros de la ficha electrónica (Decreto 41, art. 7, y Ley 19.799).
5. El plazo de conservación de los registros de acceso (auditoría). Se propone el mismo de la ficha (15 años): **es una propuesta técnica, no un requisito verificado**.
6. El régimen legal de la receta electrónica en Chile y si una receta emitida en VitaCore puede tener validez.
7. Si la Ley 21.663 obliga a la clínica, al operador de VitaCore o a ambos.
8. Los reglamentos e instrucciones de la Agencia de Protección de Datos Personales que se dicten antes del 15-10-2027.
9. Los requisitos sobre el uso de RUN y ClaveÚnica para la identificación de pacientes.
