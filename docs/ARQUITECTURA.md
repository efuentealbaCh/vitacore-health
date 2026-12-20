# Arquitectura

> Estado: **borrador**, pendiente de ✅arquitectura del usuario (y de ✅requisitos donde se indica). Resume las decisiones; el detalle está en [arquitectura/](arquitectura/) y las razones en los [ADR](adr/). Lo no decidido está en [observaciones pendientes](pending.md).

VitaCore es un backend único (monolito modular) en **Java 21 y Spring Boot 4.2**, construido con **Gradle**, que expone una API REST propia (`/api/v1`) y una API **HL7 FHIR R5** (`/fhir/r5`). Persiste en **PostgreSQL 18**, con un esquema por módulo versionado con Flyway, y delega la autenticación en **Keycloak 26.8** (OAuth2/OIDC, MFA para el personal). La aplicación es un servidor de recursos que valida los JWT y decide el permiso fino por recurso. Los datos sensibles se cifran por campo en la aplicación con claves envueltas por un KMS, y cada acceso a datos de pacientes queda auditado de forma **fail-closed**. En local, todo el entorno levanta con `docker compose up`.

## Componentes

| Componente | Tecnología | Responsabilidad |
| --- | --- | --- |
| Aplicación `vitacore-health` | Java 21, Spring Boot 4.2 (Web MVC, Data JPA, Security, Modulith), HAPI FHIR 9.0 | API REST y FHIR, reglas de negocio, autorización por recurso, auditoría, cifrado de campos |
| Base de datos | PostgreSQL 18 + Flyway | Datos de dominio por esquema de módulo y auditoría append-only |
| Identidad | Keycloak 26.8.3 | Usuarios, autenticación, MFA (OTP o WebAuthn) y perfil base como realm role |
| Claves | KMS gestionado (proveedor pendiente) | Clave maestra que envuelve los juegos de claves de datos |
| Observabilidad | Actuator, Micrometer, Prometheus y Grafana | Salud, métricas y logs estructurados sin datos personales |
| Caché (opcional) | Redis | Solo si se mide que hace falta; no está en la fase 1 |

Versiones exactas: [ADR-0003](adr/0003-spring-boot-4-2-y-versiones-de-plataforma.md). Diagramas de componentes y de despliegue: [UML](arquitectura/uml.md).

## Módulos de la aplicación

Paquete raíz propuesto: `cl.vitacore`. Spring Modulith y ArchUnit hacen cumplir los límites ([ADR-0008](adr/0008-estrategia-de-modulos.md)).

| Módulo | Dueño de | Puede depender de |
| --- | --- | --- |
| `identity` | Pacientes, profesionales, especialidades, sedes, cuentas de usuario, **perfil base y roles adicionales** | `audit`, `platform` |
| `scheduling` | Disponibilidad, horas (reserva, reprogramación y cancelación), choque de horario, relación tratante por horas y recordatorios | `identity`, `audit`, `platform` |
| `clinicalrecord` | Atenciones, diagnósticos, indicaciones, recetas, antecedentes, observaciones y consentimientos | `identity`, `scheduling`, `audit`, `platform` |
| `audit` | Eventos de auditoría, integridad (HMAC y puntos de control) y su consulta | `platform` |
| `platform` (técnico) | Seguridad, contexto del actor, cifrado, errores, arranque FHIR y observabilidad | ninguno |

## Límites
- La aplicación es la única dueña de la validación, la autorización y las reglas de negocio. Keycloak autentica y entrega el perfil base; los roles adicionales, su alcance y su vigencia viven en `identity` ([ADR-0005](adr/0005-perfiles-y-roles-adicionales.md), [matriz de permisos](arquitectura/permisos.md)).
- Permiso efectivo = rol vigente × acción × recurso, con su condición de alcance (propio, propia agenda, sede, relación tratante, búsqueda exacta o global). Las prohibiciones explícitas prevalecen. Lo decide el servicio del módulo dueño, nunca solo la ruta.
- Toda lectura o cambio de la ficha y de los datos de pacientes ajenos, y todo intento denegado, se audita en la misma transacción. Si no se puede auditar, el acceso no se completa ([ADR-0007](adr/0007-auditoria-fail-closed.md)).
- Los campos sensibles se cifran en la aplicación (AES-256-GCM con Tink; claves por propósito envueltas por el KMS). Se buscan por índice ciego y nunca aparecen en logs, métricas, trazas, URL ni mensajes de error ([ADR-0006](adr/0006-cifrado-de-campos-y-gestion-de-claves.md), [datos sensibles](arquitectura/datos-sensibles.md)).
- Ningún módulo accede a las tablas de otro y no hay claves foráneas entre esquemas: la comunicación es por la API pública.
- El esquema solo cambia con migraciones Flyway versionadas ([modelo de datos](arquitectura/modelo-datos.md)).
- FHIR es una representación: los recursos R5 se traducen desde el módulo dueño y HAPI FHIR valida su estructura. No se usa el servidor JPA de HAPI ([ADR-0004](adr/0004-fhir-r5-con-hapi-fhir.md), [FHIR](arquitectura/fhir.md)).
- Separar un módulo en un servicio propio solo se considera si aporta valor medible; no es un objetivo del MVP.

## Construcción
Gradle con Kotlin DSL y wrapper (`./gradlew`), en un solo artefacto. Comandos: `./gradlew compileJava`, `./gradlew test` (unitarias), `./gradlew integrationTest` (Testcontainers con PostgreSQL y Keycloak reales) y `./gradlew check` (todo, más análisis estático, verificación de módulos y JaCoCo ≥ 70 % en dominio y servicios). Ver [ADR-0002](adr/0002-gradle-como-herramienta-de-build.md) y [la operación](operations.md).

## Documentos de detalle

| Documento | Contenido |
| --- | --- |
| [Permisos](arquitectura/permisos.md) | Perfiles, roles adicionales, reglas de otorgamiento y matriz rol × recurso × acción |
| [Datos sensibles](arquitectura/datos-sensibles.md) | Clasificación por campo, cifrado, índice ciego, gestión de claves y qué nunca va a logs |
| [UML](arquitectura/uml.md) | Componentes, despliegue, clases por módulo, estados de la hora y secuencias |
| [Modelo de datos](arquitectura/modelo-datos.md) | Diagrama ER y DDL ilustrativo de PostgreSQL |
| [FHIR](arquitectura/fhir.md) | Mapeo a recursos R5, búsqueda, validación, CapabilityStatement, SMART y AuditEvent |
| [Cumplimiento legal](arquitectura/legal-cumplimiento.md) | Borrador técnico de requisitos legales en Chile (**no es asesoría legal**) |
| [Plan de la fase 1](arquitectura/fase-1-plan.md) | Repositorio, paquetes, Keycloak, Compose, CI, observabilidad, entornos, contratos y tareas |

## Decisiones

| ADR | Decisión | Estado |
| --- | --- | --- |
| [0001](adr/0001-monolito-modular-y-stack-base.md) | Monolito modular y stack base | Propuesto |
| [0002](adr/0002-gradle-como-herramienta-de-build.md) | Gradle (Kotlin DSL) | Propuesto |
| [0003](adr/0003-spring-boot-4-2-y-versiones-de-plataforma.md) | Spring Boot 4.2.1 y versiones de la plataforma | Propuesto |
| [0004](adr/0004-fhir-r5-con-hapi-fhir.md) | FHIR R5 con el servidor REST de HAPI | Propuesto |
| [0005](adr/0005-perfiles-y-roles-adicionales.md) | Perfil base, roles adicionales y autorización por recurso | Propuesto |
| [0006](adr/0006-cifrado-de-campos-y-gestion-de-claves.md) | Cifrado de campos y gestión de claves | Propuesto |
| [0007](adr/0007-auditoria-fail-closed.md) | Auditoría fail-closed y append-only | Propuesto |
| [0008](adr/0008-estrategia-de-modulos.md) | Límites con Spring Modulith y ArchUnit | Propuesto |

La puesta en marcha y la operación están en [operations.md](operations.md).
