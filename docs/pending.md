# Observaciones pendientes

Preguntas y decisiones por confirmar. Que un punto esté aquí no prueba el estado real: contrástalo con el código y el entorno antes de darlo por resuelto. Al resolverlo, pásalo al documento que corresponda y bórralo de aquí.

Resuelto el 2026-12-20 (como propuesta, pendiente de ✅arquitectura): versión de Spring Boot ([ADR-0003](adr/0003-spring-boot-4-2-y-versiones-de-plataforma.md)), Gradle ([ADR-0002](adr/0002-gradle-como-herramienta-de-build.md)), versión y forma de la API FHIR ([ADR-0004](adr/0004-fhir-r5-con-hapi-fhir.md)), perfiles y roles ([ADR-0005](adr/0005-perfiles-y-roles-adicionales.md)), campos sensibles y cifrado ([ADR-0006](adr/0006-cifrado-de-campos-y-gestion-de-claves.md)), auditoría fail-closed en tabla propia ([ADR-0007](adr/0007-auditoria-fail-closed.md)), límites entre módulos ([ADR-0008](adr/0008-estrategia-de-modulos.md)), análisis estático de la CI ([plan de la fase 1](arquitectura/fase-1-plan.md)), el término «hora» y la ubicación de la idea del proyecto en `docs/`.

## Producto (usuario, `pm`)
- ¿Se aprueba la [matriz de permisos](arquitectura/permisos.md) propuesta? En especial: qué hacen el administrativo, el jefe de sede, el administrador y el auditor, y la tabla de compatibilidad entre perfil base y roles adicionales.
- Relación tratante: ¿bastan las ventanas propuestas (atención en los últimos 12 meses u hora entre hoy menos 12 meses y hoy más 7 días)? ¿Se necesita además asignar un equipo de cuidado de forma explícita?
- ¿Puede un jefe de sede otorgar roles en su propia sede, o solo el administrador (propuesta)? ¿Otorgar `AUDITOR` requiere la aprobación de una segunda persona?
- ¿Todo profesional es médico, o habrá otros profesionales de salud (enfermería, matronería) con otro perfil?
- ¿Un paciente puede tener dos horas superpuestas con profesionales distintos? ¿El choque de horario considera también la sede?
- Reprogramación y cancelación: plazos mínimos antes del inicio. ¿Se aprueba que también puedan hacerlas el médico (en su agenda) y el administrativo o el jefe de sede (en su sede), conservando el historial?
- Recordatorios: canal (correo, SMS u otro), antelación y si el MVP solo registra el envío o lo envía de verdad.
- ¿Se confirma que el paciente lee su propia ficha y que el profesional puede reservar entradas (art. 23 de la Ley 20.584)? ¿El paciente puede ver quién accedió a su ficha?
- Acceso de emergencia: ¿se incluye en la fase 3 la lectura con motivo por un médico sin relación tratante (propósito `ETREAT`, revisión posterior)?
- Búsqueda de pacientes: con el cifrado solo se busca por RUN u otro documento exacto. ¿Basta, o se necesita buscar por nombre?
- ¿Los pacientes se registran solos (autorregistro en Keycloak) o solo los registra el personal?
- ¿Se recoge un motivo de la hora escrito por el paciente? Es un dato de salud.
- ¿Un despliegue de VitaCore sirve a un solo prestador (propuesta) o a varios (multi-tenant)?
- Menores de edad: ¿quién accede a la ficha de un niño o adolescente (tutor, el propio adolescente) y desde qué edad?
- El alcance propuesto para la fase 1 excede una semana de unas 3 horas al día. ¿Se acepta la priorización del [plan](arquitectura/fase-1-plan.md#desglose-de-tareas) o se amplía el plazo?

## Datos y legal (usuario, `legal`, `dba`)
- Revisión de `legal` y de un abogado del [borrador técnico de cumplimiento](arquitectura/legal-cumplimiento.md), en especial su lista «Lo que no se pudo verificar».
- La Ley 21.719 entra en vigencia el 15-10-2027 (Ley 21.855). ¿Qué plazo de retención tienen los eventos de auditoría (propuesta: al menos 15 años, como la ficha) y los eventos de inicio de sesión de Keycloak?
- Interoperabilidad: ¿el MVP o el primer despliegue deben intercambiar datos con otros prestadores o con el Ministerio de Salud? Si es así, el estándar de hecho es FHIR R4 con CL Core y hay que construir la fachada `/fhir/r4` ([ADR-0004](adr/0004-fhir-r5-con-hapi-fhir.md)).
- ¿Qué firma exigen los registros de la ficha (Decreto 41, art. 7): basta la autoría autenticada o se requiere firma electrónica avanzada?
- ¿La receta de VitaCore debe tener validez legal como receta electrónica, o es solo un registro clínico?
- ¿Aplica la Ley 21.663 (ciberseguridad) a la clínica, al operador de VitaCore o a ambos?
- ¿Quién hace la evaluación de impacto (Ley 21.719, art. 15 ter) antes de producción?
- Confirmar que los datos de la demo desplegada serán siempre ficticios.

## Técnica (usuario, `arquitecto`)
- Paquete raíz Java y `group` de Gradle: propuesta `cl.vitacore`.
- Proveedor de hosting, región y KMS (AWS KMS, Google Cloud KMS, Azure Key Vault o Vault). La región decide si hay transferencia internacional de datos.
- URL canónica de los perfiles FHIR de VitaCore y `system` del RUN.
- Terminologías: CIE-10 para diagnósticos, codificación de medicamentos y especialidades, y licencias de SNOMED CT y LOINC.
- Recordatorios (fase 4): propuesta `@Scheduled` con eventos de Spring Modulith; Spring Batch solo si el volumen lo justifica.
- Redis: solo si se mide que la caché de disponibilidad hace falta.
- Herramienta para la colección de pruebas de la API y para las pruebas de contrato.
- Planificar el salto de Spring Boot 4.2 a la línea siguiente antes del fin de su soporte OSS (2027-12-31).
- ¿Se activa la verificación de dependencias de Gradle (`verification-metadata.xml`)?

## Operación (usuario, `devops`)
- Destino de la demo desplegada, respaldos de PostgreSQL, prueba de restauración y objetivos RPO y RTO.
- Retención y destino de los logs centralizados.
- Al crear la CI en la fase 1: decidir si se añade `.github/paths-filter.yml` para correr solo los trabajos afectados.
- Si se incorpora un cliente web para la demo, crear `DESIGN.md` y ampliar la verificación con la interfaz.

## Harness y documentación
- Las pruebas aún no existen: completar el [mapa de cobertura](../.agents/skills/verify-vitacore-health/coverage.md) en la fase 1.
- ¿Se enlaza la [guía de desarrollo](development-guide.md) desde el README?
- [Producto](product.md) aún lista solo cinco recursos FHIR y los cuatro roles iniciales: actualizarlo con los perfiles y roles adicionales cuando se den los ✅ (`pm`).
- [Operación](operations.md): añadir los servicios de Compose y el puerto de gestión del [plan de la fase 1](arquitectura/fase-1-plan.md) cuando existan (`devops` o `documentador`).
- La [idea del proyecto](vitacore-health.md) dice «Spring Boot 3» y «recordatorios de citas»: se conserva como fuente original. Las decisiones vigentes están en los ADR y en el glosario.
