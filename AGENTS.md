# VitaCore

Backend de agenda médica y ficha clínica para clínicas y centros de salud, con recursos HL7 FHIR, acceso por rol y auditoría de datos sensibles. Hoy el repositorio solo tiene documentación; el código llega en la fase 1 ([idea del proyecto](docs/vitacore-health.md)).

- Java 21, Spring Boot 4.2 y Gradle Wrapper (Kotlin DSL). Tras un cambio, ejecuta las pruebas y la compilación de lo afectado con `./gradlew test` y `./gradlew compileJava`.
- Toda lectura o cambio de la ficha clínica pasa por autorización en la aplicación y queda auditado, también los intentos denegados.
- Valida en el borde toda entrada externa (los recursos FHIR con HAPI FHIR). Los errores usan códigos estables y los logs, métricas y mensajes nunca contienen datos de salud ni identificadores de pacientes.
- Lee los secretos del entorno; en el repositorio solo van valores de ejemplo documentados.
- Para el vocabulario y las reglas del dominio, lee [el glosario](GLOSSARY.md) y [las reglas del producto](docs/domain.md).
- Para implementar y revisar, consulta [los estándares de código](CODING_STANDARDS.md). Para límites entre componentes u operación, consulta [la arquitectura](docs/ARQUITECTURA.md) o [la operación](docs/operations.md).
- Los requisitos de cada feature están en [docs/requisitos](docs/requisitos/).
- [La guía de desarrollo](docs/development-guide.md) enlaza el resto, incluidas las [observaciones pendientes](docs/pending.md).
- Tras cambiar la aplicación, lee y sigue [verify-vitacore-health](.agents/skills/verify-vitacore-health/SKILL.md) para elegir y ejecutar las comprobaciones.
