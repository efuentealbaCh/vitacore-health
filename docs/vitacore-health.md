# VitaCore: agenda médica y ficha clínica

Repo sugerido: `vitacore-health`
Prioridad: proyecto 1 (se desarrolla primero)
Duración estimada: 3 a 4 semanas, con agentes de IA, ~3 h diarias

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

- Monolito modular con límites claros por contexto (agenda, ficha clínica, identidad, auditoría). Se puede separar en servicios después si aporta valor.
- Java 21, Spring Boot 3, Spring Web, Spring Data JPA, Spring Security, Spring Batch.
- HAPI FHIR para modelos y validación de recursos.
- PostgreSQL con migraciones Flyway.
- Keycloak para identidad.
- Redis opcional para caché de disponibilidad.
- Docker Compose para levantar todo el entorno local.

## 4. Calidad y operación

- Pruebas unitarias con JUnit 5 y Mockito, e integración con Testcontainers.
- Pruebas de contrato de la API.
- GitHub Actions: build, tests y análisis estático.
- Observabilidad: Actuator, Micrometer, Prometheus y Grafana, con logs estructurados.
- Cobertura mínima objetivo: 70% en dominio y servicios.

## 5. Fases

1. **Base (semana 1):** repo, Docker Compose, CI, Keycloak, esquema de base de datos, esqueleto modular.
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
