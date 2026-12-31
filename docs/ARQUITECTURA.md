# Arquitectura

> Estado: **arquitectura aprobada** por el usuario el 2026-12-21; lo marcado como propuesta sigue por confirmar. **Implementado en parte** (2026-12-30): entorno local, validación del token, migraciones y librerías de cifrado y mensajería; la lógica de negocio, las rutas del gateway, la auditoría distribuida y FHIR están pendientes ([estado](tareas/fase-1.md)). Este documento describe el diseño completo. Resume las decisiones; el detalle está en [arquitectura/](arquitectura/) y las razones en los [ADR](adr/). Lo no decidido está en [observaciones pendientes](pending.md).

VitaCore es un backend de **microservicios** en **Java 21 y Spring Boot 4.2**, con **un repositorio por servicio** y build con **Gradle**. Hacia afuera hay una sola entrada, un **gateway** (Spring Cloud Gateway), que expone la API REST propia (`/api/v1`) y la API **HL7 FHIR R5** (`/fhir/r5`). Detrás hay cuatro servicios de negocio: `identity`, `scheduling`, `clinicalrecord` y `audit`. **Cada servicio tiene su propia base PostgreSQL 18**, versionada con Flyway, y ningún servicio lee la base de otro. Los servicios se comunican por eventos en **Kafka** (Avro con Schema Registry), publicados con un **outbox transaccional**, y mantienen proyecciones locales de los datos que necesitan de otros. **Keycloak 26.8** autentica (OAuth2/OIDC, MFA para el personal); el gateway y cada servicio validan el JWT, y cada servicio decide el permiso fino sobre sus recursos. Los datos sensibles se cifran por campo con claves propias de cada servicio, envueltas por un KMS. Cada acceso a datos de pacientes queda auditado de forma **fail-closed**: primero en un outbox local, en la misma transacción, y luego consolidado en `audit`. En local, todo levanta con `docker compose up`.

## Componentes

El [diagrama de integración](../README.md#integración-de-sistemas) muestra qué conexiones están en uso y cuáles pendientes.

| Componente | Tecnología | Responsabilidad |
| --- | --- | --- |
| `gateway` | Spring Cloud Gateway Server Web MVC 5.1 | Única entrada: enrutamiento, validación del JWT, `X-Request-Id`, `CapabilityStatement` agregada y, en local, Swagger UI. No decide permisos |
| `identity` | Spring Boot 4.2 (Web MVC, Data JPA, Security, Kafka), HAPI FHIR 9.0 | Usuarios, perfil base y roles adicionales; pacientes, profesionales, sedes y especialidades |
| `scheduling` | Igual | Disponibilidad, horas y choque de horario; recordatorios (fase 4) |
| `clinicalrecord` | Igual | Ficha clínica, atenciones, entradas clínicas, consentimientos y relación tratante |
| `audit` | Igual | Registro consolidado de auditoría, integridad (HMAC y puntos de control) y conciliación con cada servicio |
| Bases de datos | PostgreSQL 18 + Flyway | Una base por servicio, con su esquema de dominio, su mensajería (outbox e inbox) y sus proyecciones |
| Mensajería | Apache Kafka 4.4 (KRaft) y Confluent Schema Registry 8.4 | Eventos de dominio y de auditoría con esquemas Avro compatibles hacia atrás y hacia adelante |
| Identidad | Keycloak 26.8.4 | Usuarios, autenticación, MFA (OTP o WebAuthn) y perfil base como realm role |
| Claves | KMS gestionado (proveedor pendiente) | Clave maestra por servicio que envuelve sus juegos de claves de datos |
| Observabilidad | Actuator, Micrometer, OpenTelemetry Collector, Tempo, Prometheus y Grafana | Salud, métricas, trazas distribuidas y logs estructurados sin datos personales |

Versiones exactas: [ADR-0003](adr/0003-spring-boot-4-2-y-versiones-de-plataforma.md). Diagramas C4, de despliegue y de secuencia: [UML](arquitectura/uml.md). Catálogo de servicios, rutas y librerías: [servicios](arquitectura/servicios.md).

## Servicios

| Servicio | Dueño de | Publica | Consume | Llamadas síncronas |
| --- | --- | --- | --- | --- |
| `gateway` | Nada (sin estado) | — | — | A todos los servicios, con el token del usuario |
| `identity` | Usuarios, perfil base, otorgamientos de rol, pacientes, profesionales, roles del profesional, sedes, especialidades y prestador | Acceso, directorio y estado del paciente | Horas y relación tratante | — |
| `scheduling` | Disponibilidad, horas, historial de cambios y recordatorios | Horas y recordatorios | Acceso, directorio, estado del paciente y atenciones | — |
| `clinicalrecord` | Ficha, atenciones, entradas clínicas, consentimientos y relación tratante | Atenciones y relación tratante | Acceso, directorio, estado del paciente y horas | A `scheduling`, al registrar una atención |
| `audit` | Registro consolidado de auditoría y conciliación | — | Acceso, eventos de auditoría y puntos de control | — |

Además, `identity`, `scheduling` y `clinicalrecord` publican sus eventos de auditoría y su punto de control diario. Topics y eventos: [catálogo de eventos](arquitectura/eventos.md). Qué no se separa en otro servicio y por qué: [ADR-0009](adr/0009-microservicios-y-fronteras.md).

## Límites
- Cada servicio es el único dueño de sus datos, su validación, su autorización y sus reglas de negocio. **No hay base compartida**: ningún servicio se conecta a la base de otro, no hay claves foráneas entre servicios y las referencias son UUID ([modelo de datos](arquitectura/modelo-datos.md)).
- Keycloak autentica y entrega el perfil base; los roles adicionales, su alcance y su vigencia viven en `identity` y llegan a los demás servicios por su proyección de acceso ([ADR-0005](adr/0005-perfiles-y-roles-adicionales.md), [matriz de permisos](arquitectura/permisos.md)).
- Permiso efectivo = rol vigente × acción × recurso, con su condición de alcance (propio, propia agenda, sede, relación tratante, búsqueda exacta o global). Las prohibiciones explícitas prevalecen. Lo decide el servicio dueño del recurso, nunca el gateway ni solo la ruta. El gateway autentica; cada servicio vuelve a validar el token ([ADR-0013](adr/0013-gateway-y-seguridad-entre-servicios.md)).
- Un cambio de rol se propaga en segundos. Si la proyección de acceso de un servicio lleva más de 60 s sin noticias de `identity`, ese servicio deniega los permisos de personal (fail-closed). Reemplaza a la regla anterior «en la petición siguiente» (aprobado el 2026-12-21).
- Toda lectura o cambio de la ficha y de los datos de pacientes ajenos, y todo intento denegado, se audita en el `audit_outbox` del servicio, en la misma transacción. Si no se puede escribir, el acceso no se completa. La publicación a `audit` es asíncrona, sin pérdida y conciliada a diario. La excepción son las consultas al propio servicio `audit`, que se registran directamente en `audit_event`, en la misma transacción y sin Kafka ([ADR-0012](adr/0012-auditoria-fail-closed-distribuida.md)).
- Los cambios de estado se publican con un outbox en la misma transacción; los consumidores son idempotentes. Cada comando cambia los datos de un solo servicio; no hay transacciones distribuidas ([ADR-0011](adr/0011-consistencia-outbox-y-proyecciones.md)).
- Los eventos solo llevan identificadores seudónimos y códigos, nunca datos de identificación ni de salud ([ADR-0010](adr/0010-mensajeria-con-kafka-y-eventos.md), [datos sensibles](arquitectura/datos-sensibles.md#eventos-y-kafka)).
- Los campos sensibles se cifran en cada servicio (AES-256-GCM con Tink; juegos de claves por servicio y propósito, envueltos por el KMS). Se buscan por índice ciego y nunca aparecen en logs, métricas, trazas, URL ni mensajes de error ([ADR-0006](adr/0006-cifrado-de-campos-y-gestion-de-claves.md)).
- El esquema de cada base solo cambia con migraciones Flyway versionadas del servicio dueño.
- FHIR es una representación: cada servicio traduce sus recursos R5 y HAPI FHIR valida su estructura; el gateway enruta por tipo de recurso. No se usa el servidor JPA de HAPI ([ADR-0004](adr/0004-fhir-r5-con-hapi-fhir.md), [FHIR](arquitectura/fhir.md)).
- Las librerías compartidas (`libs/`) son solo técnicas; ninguna tiene tipos ni reglas de dominio. Un servicio nunca depende de otro en el build.
- Toda API y todo evento tiene un contrato versionado en `contracts/` que la CI valida ([ADR-0014](adr/0014-documentacion-de-api-y-codigo.md), [documentación de código](arquitectura/documentacion-codigo.md)).

## Construcción
Un repositorio por servicio más `vitacore-platform` (convention plugins, BOM, librerías y esquemas de eventos, publicados como artefactos) y este repositorio (documentación e infraestructura). Cada servicio es una imagen independiente y se comprueba con `./gradlew check` dentro de su repositorio. Las rutas `services/`, `libs/` y `contracts/avro` de otros documentos se traducen según [ADR-0002](adr/0002-gradle-como-herramienta-de-build.md), y ver también [la operación](operations.md).

## Documentos de detalle

| Documento | Contenido |
| --- | --- |
| [Servicios](arquitectura/servicios.md) | Responsabilidad, dueño de cada dato, contratos síncronos y asíncronos, rutas del gateway, estructura interna y librerías |
| [Eventos](arquitectura/eventos.md) | Topics, claves, particiones, retención, eventos y sus campos, y cómo evolucionan los esquemas |
| [Permisos](arquitectura/permisos.md) | Perfiles, roles adicionales, reglas de otorgamiento, matriz rol × recurso × acción y dónde se hace cumplir cada control |
| [Datos sensibles](arquitectura/datos-sensibles.md) | Clasificación por campo, cifrado, índice ciego, claves por servicio, eventos y qué nunca va a logs |
| [UML](arquitectura/uml.md) | C4 (contexto y contenedores), despliegue, clases por servicio, estados de la hora y secuencias entre servicios con Kafka |
| [Modelo de datos](arquitectura/modelo-datos.md) | Una base por servicio, outbox, inbox, proyecciones, diagramas ER y DDL ilustrativo validado en PostgreSQL 18 |
| [FHIR](arquitectura/fhir.md) | Qué servicio expone cada recurso R5, enrutamiento, búsqueda, validación, CapabilityStatement, SMART y AuditEvent |
| [Documentación de código](arquitectura/documentacion-codigo.md) | OpenAPI con springdoc, AsyncAPI, Javadoc, `package-info`, diagramas como código y ejemplo de controlador documentado |
| [Cumplimiento legal](arquitectura/legal-cumplimiento.md) | Borrador técnico de requisitos legales en Chile (**no es asesoría legal**) |
| [Plan de la fase 1](arquitectura/fase-1-plan.md) | Repositorio, gateway, Kafka, Compose, CI, observabilidad, entornos, contratos, tareas, estimación y recorte del MVP |

## Decisiones

| ADR | Decisión | Estado |
| --- | --- | --- |
| [0001](adr/0001-monolito-modular-y-stack-base.md) | Monolito modular y stack base | Reemplazado por 0009 |
| [0002](adr/0002-gradle-como-herramienta-de-build.md) | Gradle (Kotlin DSL), un repositorio por servicio | Aceptado |
| [0003](adr/0003-spring-boot-4-2-y-versiones-de-plataforma.md) | Spring Boot 4.2.1 y versiones de la plataforma | Aceptado |
| [0004](adr/0004-fhir-r5-con-hapi-fhir.md) | FHIR R5 con el servidor REST de HAPI, por servicio | Aceptado |
| [0005](adr/0005-perfiles-y-roles-adicionales.md) | Perfil base, roles adicionales y autorización por recurso | Aceptado |
| [0006](adr/0006-cifrado-de-campos-y-gestion-de-claves.md) | Cifrado de campos y gestión de claves | Aceptado |
| [0007](adr/0007-auditoria-fail-closed.md) | Auditoría fail-closed y append-only (una base) | Reemplazado por 0012 |
| [0008](adr/0008-estrategia-de-modulos.md) | Límites con Spring Modulith y ArchUnit | Reemplazado por 0009 |
| [0009](adr/0009-microservicios-y-fronteras.md) | Microservicios, fronteras y una base por servicio | Aceptado |
| [0010](adr/0010-mensajeria-con-kafka-y-eventos.md) | Kafka, Avro con Schema Registry y diseño de eventos | Aceptado |
| [0011](adr/0011-consistencia-outbox-y-proyecciones.md) | Outbox transaccional, proyecciones, sagas y llamadas síncronas | Aceptado |
| [0012](adr/0012-auditoria-fail-closed-distribuida.md) | Auditoría fail-closed distribuida | Aceptado |
| [0013](adr/0013-gateway-y-seguridad-entre-servicios.md) | Gateway y seguridad entre servicios | Aceptado |
| [0014](adr/0014-documentacion-de-api-y-codigo.md) | Documentación de API, eventos y código | Aceptado |
| [0015](adr/0015-observabilidad-distribuida.md) | Observabilidad distribuida | Aceptado |

La puesta en marcha y la operación están en [operations.md](operations.md).
