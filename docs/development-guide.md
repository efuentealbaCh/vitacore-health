# Guía de desarrollo

- [Idea del proyecto](vitacore-health.md): descripción, alcance del MVP, fases y criterios de terminado originales (fuente histórica: dice «Spring Boot 3» y no menciona microservicios).
- [Glosario](../GLOSSARY.md): vocabulario compartido.
- [Estándares de código](../CODING_STANDARDS.md): implementación y revisión.
- [Producto](product.md): actores, funcionalidad y alcance.
- [Reglas del producto](domain.md): invariantes del dominio y qué servicio hace cumplir cada una.
- [Arquitectura](ARQUITECTURA.md): servicios, límites y lista de decisiones.
- Detalle de arquitectura: [servicios](arquitectura/servicios.md), [eventos](arquitectura/eventos.md), [permisos](arquitectura/permisos.md), [datos sensibles](arquitectura/datos-sensibles.md), [UML](arquitectura/uml.md), [modelo de datos](arquitectura/modelo-datos.md), [FHIR](arquitectura/fhir.md), [documentación de código](arquitectura/documentacion-codigo.md), [cumplimiento legal](arquitectura/legal-cumplimiento.md) y [plan de la fase 1](arquitectura/fase-1-plan.md).
- [Desarrollo y operación](operations.md): entorno local con Compose, comandos por servicio, runbooks, publicación y recuperación.
- [Observaciones pendientes](pending.md): preguntas y decisiones por revisar.
- [Requisitos](requisitos/): uno por feature.
- [Decisiones de arquitectura](adr/).
- [Tareas y estado](tareas/).
- [Equipo de chats](equipo-chats.md): dejar repositorios y chats de T3 Code en otro equipo.
- El [README](../README.md) es la entrada general del repositorio.

## Orden de lectura recomendado

Para quien llega al proyecto (persona o agente). Cada paso se apoya en el anterior.

| # | Leer | Por qué en este punto |
| --- | --- | --- |
| 1 | [Glosario](../GLOSSARY.md) | Todo lo demás usa este vocabulario («hora», «atención», «servicio», «proyección», «outbox»). Leerlo primero evita confundir términos parecidos, como hora y atención, o servicio y especialidad |
| 2 | [Producto](product.md) y [reglas del producto](domain.md) | Qué hace el sistema y qué no puede romperse nunca (choque de horario, relación tratante, auditoría fail-closed). Hay que saber el *qué* antes del *cómo* |
| 3 | [Arquitectura](ARQUITECTURA.md) | El mapa en una página: los cinco servicios, sus límites y la lista de ADR con su estado. Da el contexto para ubicar cada documento siguiente |
| 4 | [ADR-0009](adr/0009-microservicios-y-fronteras.md) y [servicios](arquitectura/servicios.md) | Por qué hay microservicios y por qué estas fronteras, qué no se separó, quién es dueño de cada dato y qué contratos hay entre servicios. Es la regla que más condiciona el código: ninguna base compartida |
| 5 | [UML](arquitectura/uml.md) | Las secuencias muestran cómo una petición cruza el gateway, los servicios y Kafka (reserva, saga de la atención, auditoría con Kafka caído). Hacen concretas las reglas de los pasos 2 a 4 |
| 6 | [ADR-0010](adr/0010-mensajeria-con-kafka-y-eventos.md), [ADR-0011](adr/0011-consistencia-outbox-y-proyecciones.md) y [eventos](arquitectura/eventos.md) | Outbox, idempotencia, proyecciones, sagas y versionado de esquemas. Hace falta antes de tocar cualquier código que publique o consuma un evento, porque los errores aquí son silenciosos (duplicados, desorden, datos viejos) |
| 7 | [ADR-0012](adr/0012-auditoria-fail-closed-distribuida.md) | La regla más delicada: cómo la auditoría sigue siendo fail-closed con servicios separados, qué pasa si cae Kafka y cómo se concilia. Todo acceso a datos de pacientes depende de ella |
| 8 | [Permisos](arquitectura/permisos.md), [ADR-0005](adr/0005-perfiles-y-roles-adicionales.md) y [ADR-0013](adr/0013-gateway-y-seguridad-entre-servicios.md) | Quién puede hacer qué, con qué alcance, y en qué capa se hace cumplir (gateway o servicio). Se lee después de la mensajería porque la autorización usa la proyección de acceso |
| 9 | [Datos sensibles](arquitectura/datos-sensibles.md) y [ADR-0006](adr/0006-cifrado-de-campos-y-gestion-de-claves.md) | Qué campos se cifran, con qué claves de qué servicio, y qué nunca va a logs, trazas ni eventos. Es la lista que revisa cada PR |
| 10 | [Modelo de datos](arquitectura/modelo-datos.md) | Las tablas concretas de cada base, incluidas outbox, inbox y proyecciones, y lo que ya no puede ser clave foránea. Se entiende mejor después de los pasos 6 a 9, que explican por qué existen |
| 11 | [FHIR](arquitectura/fhir.md) y [ADR-0004](adr/0004-fhir-r5-con-hapi-fhir.md) | Qué servicio expone cada recurso R5, cómo enruta el gateway y qué búsquedas no se soportan entre servicios. Solo hace falta al trabajar en la API FHIR |
| 12 | [Estándares de código](../CODING_STANDARDS.md), [documentación de código](arquitectura/documentacion-codigo.md) y [ADR-0014](adr/0014-documentacion-de-api-y-codigo.md) | Cómo escribir, probar y documentar el código (OpenAPI, AsyncAPI, Javadoc). Se lee justo antes de implementar, con el diseño ya claro |
| 13 | [ADR-0002](adr/0002-gradle-como-herramienta-de-build.md), [ADR-0003](adr/0003-spring-boot-4-2-y-versiones-de-plataforma.md) y [ADR-0015](adr/0015-observabilidad-distribuida.md) | Build, versiones y observabilidad: material de consulta al montar el entorno o al cambiar una dependencia |
| 14 | [Plan de la fase 1](arquitectura/fase-1-plan.md) y [operación](operations.md) | Qué se construye primero, en qué orden, con qué criterio de terminado y cómo se ejecuta. Es el punto de partida del trabajo diario |
| 15 | [Cumplimiento legal](arquitectura/legal-cumplimiento.md) | La base legal de muchas reglas. Es un borrador técnico que requiere revisión legal; se lee para entender el porqué, no para decidir cumplimiento |
| 16 | [Observaciones pendientes](pending.md) | Lo que todavía no está decidido. Se lee al final para no tomar una propuesta por una decisión |

Solo como historia: [ADR-0001](adr/0001-monolito-modular-y-stack-base.md), [ADR-0007](adr/0007-auditoria-fail-closed.md), [ADR-0008](adr/0008-estrategia-de-modulos.md) (reemplazados) y la [idea del proyecto](vitacore-health.md).
