# VitaCore

Backend de agenda médica y ficha clínica para clínicas y centros de salud, con recursos HL7 FHIR, acceso por rol y auditoría de datos sensibles. Son microservicios (`gateway`, `identity`, `scheduling`, `clinicalrecord` y `audit`) comunicados por Kafka, cada uno en su propio repositorio. Hoy el repositorio solo tiene documentación; el código llega en la fase 1 ([idea del proyecto](docs/vitacore-health.md)).

- Java 21, Spring Boot 4.2 y Gradle Wrapper (Kotlin DSL). **No es un monorepo**: cada servicio vive en su repositorio hermano `../vitacore-<servicio>` y lo compartido en `../vitacore-platform` ([ADR-0002](docs/adr/0002-gradle-como-herramienta-de-build.md)). Tras un cambio, ejecuta `./gradlew check` en el repositorio afectado; si cambia la plataforma, ejecuta antes `./gradlew publishAll` en ella y comprueba los servicios que la usan.
- Cada servicio es dueño de su base: nunca leas ni escribas la base de otro servicio ni crees claves foráneas entre servicios. Los datos de otro servicio llegan por sus eventos (outbox) o por su API.
- Toda lectura o cambio de la ficha clínica pasa por autorización en el servicio dueño y queda auditado en su base antes de completarse, también los intentos denegados.
- Valida en el borde toda entrada externa (los recursos FHIR con HAPI FHIR). Los errores usan códigos estables y los logs, métricas, trazas y mensajes nunca contienen datos de salud ni identificadores de pacientes; los eventos de Kafka solo llevan UUID y códigos.
- Lee los secretos del entorno; en el repositorio solo van valores de ejemplo documentados.
- Para el vocabulario y las reglas del dominio, lee [el glosario](GLOSSARY.md) y [las reglas del producto](docs/domain.md).
- Para implementar y revisar, consulta [los estándares de código](CODING_STANDARDS.md). Para límites entre componentes u operación, consulta [la arquitectura](docs/ARQUITECTURA.md) o [la operación](docs/operations.md).
- Los requisitos de cada feature están en [docs/requisitos](docs/requisitos/).
- [La guía de desarrollo](docs/development-guide.md) enlaza el resto, incluidas las [observaciones pendientes](docs/pending.md).
- Para preparar otro equipo o crear los chats por repositorio, sigue [el equipo de chats](docs/equipo-chats.md). El estado de las tareas está en [docs/tareas](docs/tareas/fase-1.md).
- Tras cambiar la aplicación, lee y sigue [verify-vitacore-health](.agents/skills/verify-vitacore-health/SKILL.md) para elegir y ejecutar las comprobaciones.
