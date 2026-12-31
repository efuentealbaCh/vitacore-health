# VitaCore: agenda médica y ficha clínica

Repo sugerido: `vitacore-health`
Prioridad: proyecto 1 (se desarrolla primero)
Duración estimada: 3 a 4 semanas, con agentes de IA, ~3 h diarias

> Idea original del proyecto, actualizada el 2026-12-30 en la arquitectura para reflejar las decisiones vigentes. El detalle está en [la arquitectura](ARQUITECTURA.md) y los [ADR](adr/); el estado real, en [el README](../README.md).

## 1. Descripción

Plataforma backend para clínicas y centros de salud que permite agendar horas médicas y gestionar la ficha clínica electrónica de los pacientes. Expone los recursos clínicos con el estándar HL7 FHIR, controla el acceso por rol y deja auditoría de cada lectura y cambio de datos sensibles.

Demuestra: seguridad real (Spring Security, OAuth2), manejo de datos sensibles, interoperabilidad con estándares de salud y diseño de dominio complejo.

## 2. Alcance (MVP)

**Incluido**
- Gestión de pacientes, profesionales, especialidades y sedes.
- Agenda: disponibilidad por profesional, reserva, reprogramación y cancelación de horas, con control de choques de horario.
- Ficha clínica: atenciones, diagnósticos, indicaciones, recetas y antecedentes.
- Recursos FHIR expuestos por API: `Patient`, `Practitioner`, `Appointment`, `Encounter`, `Observation`.
- Autenticación y autorización con Keycloak (OAuth2/OIDC) y roles: paciente, médico, administrativo, administrador.
- Auditoría de accesos y cambios (quién, qué, cuándo) sobre la ficha.
- Cifrado de campos sensibles en base de datos.
- Recordatorios de citas con un proceso programado (Spring Batch o scheduler).
- Documentación OpenAPI y colección de pruebas.

**Fuera de alcance (por ahora)**
- Frontend completo (solo un cliente mínimo opcional para la demo).
- Facturación, integración con previsiones o laboratorios reales.
- Telemedicina.

## 3. Arquitectura

- Microservicios (`gateway`, `identity`, `scheduling`, `clinicalrecord` y `audit`), un repositorio por servicio y una base por servicio ([ADR-0009](adr/0009-microservicios-y-fronteras.md)). La idea inicial de un monolito modular quedó descartada.
- Java 21 y Spring Boot 4.2 ([ADR-0003](adr/0003-spring-boot-4-2-y-versiones-de-plataforma.md)), con Gradle ([ADR-0002](adr/0002-gradle-como-herramienta-de-build.md)) y Spring Security.
- Kafka con Avro y outbox transaccional entre servicios ([ADR-0010](adr/0010-mensajeria-con-kafka-y-eventos.md)).
- HAPI FHIR para modelos y validación de recursos FHIR R5 ([ADR-0004](adr/0004-fhir-r5-con-hapi-fhir.md)).
- PostgreSQL con migraciones Flyway.
- Keycloak para identidad.
- Redis opcional para caché de disponibilidad, solo si se mide que hace falta.
- Docker Compose para levantar todo el entorno local.

## 4. Calidad y operación

- Pruebas unitarias con JUnit 5 y Mockito, e integración con Testcontainers.
- Pruebas de contrato de la API.
- GitHub Actions: build, tests y análisis estático.
- Observabilidad: Actuator, Micrometer, Prometheus y Grafana, con logs estructurados.
- Cobertura mínima objetivo: 70% en dominio y servicios.

## 5. Fases

1. **Base (semana 1):** repositorios, Docker Compose, CI, Keycloak, bases de datos y esqueletos de los servicios.
2. **Agenda (semana 2):** profesionales, disponibilidad, reservas y reglas de choque.
3. **Ficha clínica y FHIR (semana 3):** atenciones, recursos FHIR, permisos finos, auditoría y cifrado.
4. **Cierre (semana 4):** recordatorios, observabilidad, documentación, README con diagramas y demo desplegada.

## 6. Qué muestra en el CV

- Spring Security con OAuth2 y control de acceso por rol y por recurso.
- Estándar FHIR y modelado de dominio de salud.
- Auditoría, privacidad y cifrado de datos sensibles.
- Testing con Testcontainers, CI y observabilidad.

## 7. Criterios de terminado

- Un paciente puede reservar, reprogramar y cancelar una hora; un médico registra una atención en la ficha.
- Un usuario sin permiso no puede ver una ficha ajena, y el intento queda auditado.
- Todo el entorno levanta con un solo `docker compose up`.
- CI en verde y README con diagrama de arquitectura y decisiones técnicas.
