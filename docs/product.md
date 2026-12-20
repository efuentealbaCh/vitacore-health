# VitaCore

VitaCore es una plataforma backend para clínicas y centros de salud que permite agendar horas médicas y gestionar la ficha clínica electrónica de los pacientes. Expone los recursos clínicos con el estándar HL7 FHIR, controla el acceso por rol y deja auditoría de cada lectura y cambio de datos sensibles. El [glosario](../GLOSSARY.md) define los conceptos y las [reglas del producto](domain.md) reúnen los invariantes que deben conservarse.
El detalle de cada feature está en [requisitos](requisitos/); este documento lo resume sin duplicarlo. La fuente original es [la idea del proyecto](vitacore-health.md).

## Quiénes lo usan
- **Paciente:** reserva, reprograma y cancela sus horas.
- **Médico:** registra atenciones en la ficha clínica de sus pacientes.
- **Administrativo:** apoya la gestión de agenda y pacientes (permisos por definir).
- **Administrador:** gestiona el sistema (permisos por definir).

## Funcionalidad
- **Identidad y organización:** gestión de pacientes, profesionales, especialidades y sedes; autenticación con Keycloak y roles.
- **Agenda:** disponibilidad por profesional, reserva, reprogramación y cancelación de horas con control de choques de horario; recordatorios de horas con un proceso programado.
- **Ficha clínica:** atenciones, diagnósticos, indicaciones, recetas, antecedentes y observaciones.
- **Interoperabilidad:** recursos FHIR `Patient`, `Practitioner`, `Appointment`, `Encounter` y `Observation` por API.
- **Seguridad y auditoría:** auditoría de accesos y cambios sobre la ficha y cifrado de campos sensibles.
- **Documentación de API:** OpenAPI y una colección de pruebas.

## Límites del producto
Fuera del MVP: frontend completo (como mucho, un cliente mínimo opcional para la demo), facturación, integración con previsiones o laboratorios reales y telemedicina. Se construye como microservicios ([arquitectura](ARQUITECTURA.md)): depende de Keycloak para la identidad, de PostgreSQL para los datos (una base por servicio) y de Kafka para la comunicación entre servicios. Por eso un cambio de rol tarda segundos en aplicarse en todos los servicios, y la primera entrega demostrable es un recorte del MVP ([plan de la fase 1](arquitectura/fase-1-plan.md#recorte-del-mvp)).

La [arquitectura](ARQUITECTURA.md) y la [operación](operations.md) describen la implementación. Las [observaciones pendientes](pending.md) guardan lo que falta decidir.
