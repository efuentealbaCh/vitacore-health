# Estándares de código

Guían los cambios y las revisiones en VitaCore. Aplícalos al comportamiento que cambias y conserva los contratos y datos existentes. El vocabulario está en [GLOSSARY.md](GLOSSARY.md).

> Estado: **borrador** pendiente de confirmación del usuario. Las decisiones abiertas están en [observaciones pendientes](docs/pending.md).

## General
- Cada regla de negocio tiene un único lugar autoritativo: la capa `application` o `domain` del servicio dueño del dato (ver [servicios](docs/arquitectura/servicios.md)). Los controladores REST, los proveedores FHIR y los consumidores de eventos solo traducen y delegan; los clientes solo presentan las acciones disponibles.
- Lecturas, decisiones y escrituras que dependen entre sí son atómicas dentro de un servicio (`@Transactional` en `application`, no en el controlador); conserva los límites de transacción existentes. El control de choques de horario no depende solo de una lectura previa.
- Un comando cambia los datos de un solo servicio. No hay transacciones distribuidas: lo que debe pasar en otro servicio se publica como evento ([ADR-0011](docs/adr/0011-consistencia-outbox-y-proyecciones.md)).
- Los tipos conservan el significado de estados y errores entre capas; valida los datos externos en vez de forzar tipos. Usa códigos de error estables para los clientes y mensajes controlados para las personas, sin exponer detalles internos.
- Los nombres siguen el glosario y los contratos existentes; cambiar un modelo interno no rompe datos guardados, rutas públicas, eventos ni consumidores.
- Extrae lógica compartida solo cuando los consumidores tienen la misma responsabilidad; evita abstracciones que solo mueven código. Las librerías de `libs/` son solo técnicas: nunca contienen tipos ni reglas de dominio.

## Servicios y límites
- **Ninguna base compartida:** un servicio solo se conecta a su propia base. No leas ni escribas tablas de otro servicio, ni crees claves foráneas hacia datos de otro servicio ni hacia tablas de proyección.
- Un servicio nunca depende de otro en el build; comparten solo librerías de `libs/` y contratos de `contracts/`.
- Para datos de otro servicio, usa su proyección local (construida desde sus eventos) o, si hace falta el estado actual en un comando, su API, con la política de resiliencia de [ADR-0011](docs/adr/0011-consistencia-outbox-y-proyecciones.md). Una llamada síncrona nueva entre servicios se propone antes de implementarse.
- Estructura de paquetes y reglas de ArchUnit: [ADR-0009](docs/adr/0009-microservicios-y-fronteras.md).

## Eventos y mensajería
- Un evento se escribe en `messaging.outbox_event` **en la misma transacción** que el cambio que lo origina; nunca se publica directamente a Kafka desde un caso de uso.
- Los consumidores son idempotentes: los efectos se registran en `messaging.inbox_message` y las proyecciones se aplican solo si la versión del agregado es mayor.
- Los eventos llevan el contenido mínimo: UUID, códigos, estados, fechas y versiones. **Nunca** RUN, nombres, contacto, contenido clínico, motivos en texto libre, valores de búsqueda ni tokens ([eventos](docs/arquitectura/eventos.md#campos-permitidos)).
- Un esquema Avro solo cambia de forma compatible (`FULL_TRANSITIVE`): campos nuevos con valor por defecto, enums con `UNKNOWN`. Un cambio incompatible es un topic nuevo `.v<N+1>`.
- Un error que no se puede reintentar envía el mensaje al `.dlt`; los logs del consumidor registran topic, partición, offset y tipo de evento, nunca la clave ni el contenido.

## Java y Spring
- Código, identificadores y commits en inglés; documentación en español.
- Inyección por constructor; nada de inyección por campo.
- Entidades JPA solo en `persistence` de su servicio; la API expone DTO, recursos FHIR o eventos, nunca entidades.
- Usa `record` para DTO y valores inmutables, y `java.time` con zona explícita para fechas y horas de agenda.
- Los clientes HTTP entre servicios usan `RestClient` con tiempos de espera explícitos y propagan el token del usuario.

## Documentación
Detalle y ejemplo de controlador en [documentación de código](docs/arquitectura/documentacion-codigo.md); decisión en [ADR-0014](docs/adr/0014-documentacion-de-api-y-codigo.md).
- **REST:** cada endpoint tiene `@Operation` (con `operationId` y `summary`), un `@ApiResponse` por cada código posible (incluidos 401, 403 y 503) y `@SecurityRequirement`. Cada DTO y cada campo tienen `@Schema` con descripción y un ejemplo **ficticio**. El contrato generado se guarda en `contracts/openapi/<servicio>.yaml` y se actualiza en el mismo cambio.
- **Eventos:** el `.avsc` (con `doc` en el registro y en cada campo) es la fuente; el AsyncAPI del servicio se actualiza en el mismo cambio.
- **Javadoc** obligatorio en las clases y métodos públicos de `domain`, `application`, los DTO de `web` y las librerías: qué hace, qué invariantes protege y qué excepciones lanza. *Doclint* falla el build.
- Cada paquete tiene `package-info.java` con su responsabilidad y `@NullMarked`.
- Los comentarios explican el porqué, no el qué. Ningún ejemplo, comentario ni documento lleva datos reales.
- Una decisión de arquitectura relevante se registra como ADR; los diagramas son Mermaid en Markdown.

## Pruebas
- Prueba el comportamiento relevante a través del flujo afectado, incluidas denegaciones de acceso, reintentos, duplicados, desorden de eventos y concurrencia cuando afectan al resultado.
- Unitarias con JUnit y Mockito (`*Test.java`); integración con Testcontainers contra PostgreSQL, Keycloak, Kafka y Schema Registry reales (`*IT.java`); sin H2, base en memoria ni broker simulado. Pruebas de contrato para la API REST (`OpenApiContractIT`), los eventos (compatibilidad de Avro) y FHIR (conformidad con la `CapabilityStatement`).
- Cobertura mínima del 70 % en `domain` y `application` de cada servicio, medida con JaCoCo en `./gradlew check`.
- Los datos de prueba son ficticios; nunca uses datos reales de pacientes.

## Seguridad y datos sensibles
- Toda ruta exige autenticación salvo las marcadas como públicas de forma explícita (por ejemplo, salud de Actuator en la red interna o `GET /fhir/r5/metadata`).
- Cada servicio valida el JWT aunque la petición venga del gateway; no confíes en cabeceras de identidad añadidas por otros.
- La autorización por recurso (qué ficha u hora puede ver o cambiar cada usuario) se comprueba en el servicio dueño, no en el gateway ni solo con el rol en la ruta. Si la proyección de acceso no está al día, se deniega.
- Los datos sensibles van en campos cifrados con los juegos de claves del servicio; no se escriben en logs, métricas, trazas, mensajes de error, eventos ni URL.
- Las claves de cifrado y los secretos se leen del entorno; nunca van al repositorio ni a los logs.

## Auditoría
- Cada lectura y cambio de la ficha clínica y de los datos de pacientes ajenos genera un evento de auditoría con quién, qué y cuándo, también cuando se deniega.
- El evento se escribe con `AuditRecorder` en `messaging.audit_outbox` de la base del servicio, en la misma transacción que el acceso (los `DENY`, en una transacción propia): si no se puede escribir, el acceso no se completa ([ADR-0012](docs/adr/0012-auditoria-fail-closed-distribuida.md)).
- Los eventos de auditoría no se modifican ni se borran desde la aplicación, ni en el `audit_outbox` ni en `audit`.

## Migraciones Flyway
- Todo cambio de esquema es una migración nueva `V<n>__<descripcion_en_ingles>.sql` en `services/<servicio>/src/main/resources/db/migration`, que solo toca la base de ese servicio.
- Una migración aplicada nunca se edita ni se renombra; los errores se corrigen con otra migración.
- Las migraciones se prueban con Testcontainers en `./gradlew :services:<servicio>:check`.
- Un cambio que borra o reescribe datos requiere aprobación explícita del usuario antes de aplicarse.
