# Observaciones pendientes

Preguntas y decisiones por confirmar. Que un punto esté aquí no prueba el estado real: contrástalo con el código y el entorno antes de darlo por resuelto. Al resolverlo, pásalo al documento que corresponda y bórralo de aquí.

Resuelto el 2026-12-20 (como propuesta, pendiente de ✅arquitectura): versión de Spring Boot ([ADR-0003](adr/0003-spring-boot-4-2-y-versiones-de-plataforma.md)), Gradle multiproyecto ([ADR-0002](adr/0002-gradle-como-herramienta-de-build.md)), versión y forma de la API FHIR ([ADR-0004](adr/0004-fhir-r5-con-hapi-fhir.md)), perfiles y roles ([ADR-0005](adr/0005-perfiles-y-roles-adicionales.md)), campos sensibles y cifrado ([ADR-0006](adr/0006-cifrado-de-campos-y-gestion-de-claves.md)), el término «hora» y la ubicación de la idea del proyecto en `docs/`. En la revisión del mismo día para microservicios: servicios y fronteras ([ADR-0009](adr/0009-microservicios-y-fronteras.md)), Kafka y formato de los eventos ([ADR-0010](adr/0010-mensajeria-con-kafka-y-eventos.md)), consistencia y fallos entre servicios ([ADR-0011](adr/0011-consistencia-outbox-y-proyecciones.md)), auditoría fail-closed distribuida ([ADR-0012](adr/0012-auditoria-fail-closed-distribuida.md), reemplaza a ADR-0007), gateway y seguridad entre servicios ([ADR-0013](adr/0013-gateway-y-seguridad-entre-servicios.md)), documentación de API y código ([ADR-0014](adr/0014-documentacion-de-api-y-codigo.md)) y observabilidad distribuida ([ADR-0015](adr/0015-observabilidad-distribuida.md)). Spring Modulith ([ADR-0008](adr/0008-estrategia-de-modulos.md)) queda retirado.

## Producto (usuario, `pm`)
- **Propagación de roles (cambia una regla del producto):** con microservicios, un otorgamiento o una revocación se aplica en los demás servicios en segundos (objetivo p99 < 5 s), con un límite fail-closed de 60 s, y ya no «en la petición siguiente». ¿Se aprueba ([ADR-0005](adr/0005-perfiles-y-roles-adicionales.md), [reglas del producto](domain.md))?
- **Estimación y recorte:** la fase 1 se estima en unas 52 jornadas de 3 horas (unas 10 semanas) y el MVP completo en unas 148 (unos 7 meses), frente a las 3 o 4 semanas de la idea original. ¿Se aceptan el plazo y el recorte propuesto (Hito A y Hito B del [plan](arquitectura/fase-1-plan.md#estimación))?
- ¿Se aprueba la [matriz de permisos](arquitectura/permisos.md) propuesta? En especial: qué hacen el administrativo, el jefe de sede, el administrador y el auditor, y la tabla de compatibilidad entre perfil base y roles adicionales.
- Relación tratante: ¿bastan las ventanas propuestas (atención en los últimos 12 meses u hora entre hoy menos 12 meses y hoy más 7 días)? ¿Se necesita además asignar un equipo de cuidado de forma explícita?
- ¿Puede un jefe de sede otorgar roles en su propia sede, o solo el administrador (propuesta)? ¿Otorgar `AUDITOR` requiere la aprobación de una segunda persona?
- ¿Todo profesional es médico, o habrá otros profesionales de salud (enfermería, matronería) con otro perfil?
- ¿Un paciente puede tener dos horas superpuestas con profesionales distintos? ¿El choque de horario considera también la sede?
- Reprogramación y cancelación: plazos mínimos antes del inicio. ¿Se aprueba que también puedan hacerlas el médico (en su agenda) y el administrativo o el jefe de sede (en su sede), conservando el historial?
- Recordatorios: canal (correo, SMS u otro), antelación y si el MVP solo registra el envío o lo envía de verdad. El canal decide si nace el servicio `notification`.
- ¿Se confirma que el paciente lee su propia ficha y que el profesional puede reservar entradas (art. 23 de la Ley 20.584)? ¿El paciente puede ver quién accedió a su ficha?
- Acceso de emergencia: ¿se incluye en la fase 3 la lectura con motivo por un médico sin relación tratante (propósito `ETREAT`, revisión posterior)?
- Búsqueda de pacientes: con el cifrado solo se busca por RUN u otro documento exacto. ¿Basta, o se necesita buscar por nombre?
- ¿Los pacientes se registran solos (autorregistro en Keycloak) o solo los registra el personal?
- ¿Se recoge un motivo de la hora escrito por el paciente? Es un dato de salud y obliga a un juego de claves propio en `scheduling`.
- ¿Un despliegue de VitaCore sirve a un solo prestador (propuesta) o a varios (multi-tenant)?
- Menores de edad: ¿quién accede a la ficha de un niño o adolescente (tutor, el propio adolescente) y desde qué edad?

## Datos y legal (usuario, `legal`, `dba`)
- Revisión de `legal` y de un abogado del [borrador técnico de cumplimiento](arquitectura/legal-cumplimiento.md), en especial su lista «Lo que no se pudo verificar».
- La Ley 21.719 entra en vigencia el 15-10-2027 (Ley 21.855). ¿Qué plazo de retención tienen los eventos de auditoría (propuesta: al menos 15 años, como la ficha) y los eventos de inicio de sesión de Keycloak?
- Kafka guarda datos personales seudónimos (UUID de pacientes y actores): ¿son aceptables las retenciones del [catálogo de eventos](arquitectura/eventos.md#topics) y el uso de lápidas en los topics compactados para la supresión?
- Licencia del servidor de Schema Registry de Confluent (Confluent Community License): ¿permite el modelo de operación previsto para VitaCore? Si no, se usa Apicurio Registry, compatible con la misma API ([ADR-0010](adr/0010-mensajeria-con-kafka-y-eventos.md)).
- Interoperabilidad: ¿el MVP o el primer despliegue deben intercambiar datos con otros prestadores o con el Ministerio de Salud? Si es así, el estándar de hecho es FHIR R4 con CL Core y hay que construir la fachada `/fhir/r4` ([ADR-0004](adr/0004-fhir-r5-con-hapi-fhir.md)).
- ¿Qué firma exigen los registros de la ficha (Decreto 41, art. 7): basta la autoría autenticada o se requiere firma electrónica avanzada?
- ¿La receta de VitaCore debe tener validez legal como receta electrónica, o es solo un registro clínico?
- ¿Aplica la Ley 21.663 (ciberseguridad) a la clínica, al operador de VitaCore o a ambos?
- ¿Quién hace la evaluación de impacto (Ley 21.719, art. 15 ter) antes de producción?
- Confirmar que los datos de la demo desplegada serán siempre ficticios.
- Procedimiento de restauración de una sola base con reconciliación de las proyecciones de los demás servicios ([modelo de datos](arquitectura/modelo-datos.md#respaldos-y-restauración-con-varias-bases)), a cargo de `dba` y `devops`.

## Técnica (usuario, `arquitecto`)
- Paquete raíz Java y `group` de Gradle: propuesta `cl.vitacore`.
- Proveedor de hosting, región y KMS (AWS KMS, Google Cloud KMS, Azure Key Vault o Vault). La región decide si hay transferencia internacional de datos.
- Orquestador de producción y cómo se provee el mTLS entre servicios (malla de servicios o certificados del orquestador), y si Kafka es gestionado o propio ([ADR-0013](adr/0013-gateway-y-seguridad-entre-servicios.md)).
- *Token exchange* (RFC 8693) para que el token propagado de `clinicalrecord` a `scheduling` tenga audiencia propia, y limitación de tasa en el gateway: después del MVP.
- Firma de los eventos de auditoría en el servicio de origen (además del HMAC en `audit`), como endurecimiento posterior ([ADR-0012](adr/0012-auditoria-fail-closed-distribuida.md)).
- Diseño de `Patient/$everything`, que compone datos de `identity`, `scheduling` y `clinicalrecord` ([FHIR](arquitectura/fhir.md#servidores-y-enrutamiento)).
- URL canónica de los perfiles FHIR de VitaCore y `system` del RUN.
- Terminologías: CIE-10 para diagnósticos, codificación de medicamentos y especialidades, y licencias de SNOMED CT y LOINC.
- Recordatorios (fase 4): propuesta, tarea programada en `scheduling` que publica `ReminderDue` por el outbox; un servicio `notification` solo cuando haya canal. Spring Batch solo si el volumen lo justifica.
- Redis: solo si se mide que la caché de disponibilidad hace falta.
- Herramienta para la colección de pruebas de la API.
- Planificar el salto de Spring Boot 4.2 y Spring Cloud 2026.0 a las líneas siguientes antes del fin de su soporte OSS (2027-12-31).
- ¿Se activa la verificación de dependencias de Gradle (`verification-metadata.xml`)?

## Operación (usuario, `devops`)
- Destino de la demo desplegada, respaldos de cada base, prueba de restauración y objetivos RPO y RTO.
- Retención y destino de los logs centralizados y de las trazas.
- Construir y probar en la CI solo los servicios afectados por un cambio (filtros de rutas o detección de proyectos afectados por Gradle); en la fase 1 se construye todo.
- Si se incorpora un cliente web para la demo, crear `DESIGN.md` y ampliar la verificación con la interfaz.

## Harness y documentación
- Las pruebas aún no existen: completar el [mapa de cobertura](../.agents/skills/verify-vitacore-health/coverage.md) en la fase 1.
- ¿Se enlaza la [guía de desarrollo](development-guide.md) desde el README? El README está vacío; lo completa `documentador` en la tarea F1-20.
- [Producto](product.md) aún lista solo cinco recursos FHIR y los cuatro roles iniciales: actualizarlo con los perfiles y roles adicionales cuando se den los ✅ (`pm`).
- [Operación](operations.md) describe el Compose y los comandos previstos: confirmarlos contra los reales cuando existan (`devops` o `documentador`).
- La [idea del proyecto](vitacore-health.md) dice «Spring Boot 3», «recordatorios de citas» y no menciona microservicios: se conserva como fuente original. Las decisiones vigentes están en los ADR y en el glosario.
