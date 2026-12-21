# ADR-0010: Mensajería con Kafka, Avro y Schema Registry

- Estado: Aceptado (aprobado por el usuario el 2026-12-21)
- Fecha: 2026-12-20
- Decisión del usuario: usar Kafka desde el inicio para la comunicación asíncrona entre servicios.
- Detalle: [catálogo de eventos](../arquitectura/eventos.md) (topics, esquemas, claves y consumidores)

## Contexto
Con una base por servicio ([ADR-0009](0009-microservicios-y-fronteras.md)), los cambios de estado de un servicio deben llegar a los otros sin transacciones distribuidas: otorgamientos de rol para autorizar, horas para calcular la relación tratante, atenciones para cerrar la hora y eventos de auditoría para consolidarlos. Los eventos son contratos entre servicios que se despliegan por separado, así que necesitan esquema, versionado y comprobación de compatibilidad. Además, VitaCore maneja datos sensibles (leyes 19.628, 20.584 y 21.719): lo que viaja por Kafka queda almacenado en el broker durante su retención.

## Decisión
1. **Apache Kafka 4.4** en modo KRaft (sin ZooKeeper, que Kafka 4 ya no admite). En local, un nodo con la imagen oficial `apache/kafka:4.4.0`; en producción, un clúster de 3 brokers o un servicio gestionado (pendiente con el hosting). El cliente lo gestiona el BOM de Spring Boot 4.2 (`kafka-clients` 4.4.0).
2. **Spring for Apache Kafka 4.2** directo (`KafkaTemplate`, `@KafkaListener`, `DefaultErrorHandler`), sin Spring Cloud Stream: el manejo de errores, el orden y el reintento se configuran de forma explícita.
3. **Avro + Schema Registry.** Los esquemas `.avsc` de `contracts/avro/` son la fuente (contrato primero) y generan las clases Java con `avro-compiler` 1.12.2 en un plugin de convención (`libs/event-schemas`). El registro es **Confluent Schema Registry 8.4.1** (imagen `confluentinc/cp-schema-registry:8.4.1`, versión de Confluent Platform alineada con Kafka 4.4). Los servicios usan `io.confluent:kafka-avro-serializer` 8.4.1, que es Apache 2.0 y se descarga del repositorio Maven de Confluent. Solo se usa la API REST compatible con Confluent; por eso el servidor se puede cambiar por Apicurio Registry (Apache 2.0) sin tocar el código.
   - Estrategia de sujetos: `TopicRecordNameStrategy` (un sujeto por topic y tipo de evento), porque un topic lleva varios tipos de evento de la misma entidad para conservar su orden.
   - Compatibilidad: **`FULL_TRANSITIVE`** en todos los sujetos. Solo se admite añadir o quitar campos con valor por defecto, así que productores y consumidores se despliegan en cualquier orden y se puede reprocesar desde el inicio de un topic compactado.
   - `auto.register.schemas=false` en todos los perfiles salvo `local` y las pruebas. En staging y producción, la CI registra los esquemas antes del despliegue.
   - Comprobación local sin registro: una prueba de `libs/event-schemas` compara cada esquema con todas sus versiones anteriores (guardadas en `contracts/avro/`) usando `SchemaCompatibility` de Avro en ambos sentidos.
4. **Topics** (detalle en el [catálogo](../arquitectura/eventos.md#topics)): nombre `vitacore.<servicio-dueño>.<entidad>.v<N>`. Solo el servicio dueño publica en sus topics; los eventos de auditoría los publican todos los servicios en `vitacore.audit.access-event.v1`. `auto.create.topics.enable=false`: los topics se crean como código (en local, un contenedor de inicio; en producción, la herramienta de IaC que se elija).
   - Los topics de estado (acceso, directorio, pacientes, horas y relación tratante) son **compactados** y cada evento lleva el estado completo de la entidad (*event-carried state transfer*). Un consumidor nuevo reconstruye su proyección leyendo desde el inicio.
   - Los topics de hechos (atenciones, recordatorios, auditoría y conciliación) usan retención por tiempo.
   - Clave = id de la entidad cuyo orden importa (`appointmentId`, `grantId`, …). El número de particiones se fija al crear el topic, porque cambiarlo rompe el orden por clave.
5. **Entrega al menos una vez e idempotencia.** Productor idempotente con `acks=all` (en producción, factor de replicación 3 y `min.insync.replicas=2`). Los consumidores confirman el offset después de hacer commit en su base y son idempotentes: las proyecciones aplican un evento solo si su `aggregateVersion` es mayor que la guardada, y los demás manejadores registran el `eventId` en una tabla *inbox* en la misma transacción ([ADR-0011](0011-consistencia-outbox-y-proyecciones.md)).
6. **Errores y *dead-letter*.** `DefaultErrorHandler` con reintento bloqueante y espera exponencial, que conserva el orden de la partición (no se usan los topics de reintento no bloqueantes, porque rompen el orden).
   - Errores no recuperables (deserialización, esquema desconocido, validación): directo a `<topic>.dlt`.
   - Errores transitorios: en los topics de acceso y de auditoría se reintenta **sin límite** (con espera máxima de 60 s) y se alerta; saltarse un evento sería perder una revocación o un registro de auditoría. En los demás, 10 intentos y luego `<topic>.dlt`.
   - Cada `.dlt` tiene las mismas particiones que su topic, retención de 30 días y alerta en cuanto recibe un registro. El reproceso es manual y está en un runbook ([operación](../operations.md)).
7. **Contenido mínimo y protección de los datos.** Por Kafka **nunca** viajan datos de las clases `ID`, `CONTACT`, `PERS` (salvo la IP del actor en la auditoría), `SENS_HEALTH`, `SENS_OTHER` ni `SECRET` ([datos sensibles](../arquitectura/datos-sensibles.md#eventos-y-kafka)): solo identificadores sustitutos (UUID), códigos de catálogo, estados y fechas. El UUID del paciente ya es un seudónimo: su correspondencia con la persona solo existe, cifrada, en `identity`. Si un consumidor necesita un dato sensible, lo pide al dueño por su API con su identidad, autorizado y auditado (*claim check*); nunca va en el evento. Se hace cumplir con:
   - una prueba de lista blanca sobre los esquemas (sin campos `string` libres fuera de la lista aprobada);
   - una prueba canario que lee todos los topics durante la prueba de extremo a extremo y busca el RUN y el nombre del paciente ficticio;
   - revisión de `seguridad` de todo esquema nuevo.
8. **Seguridad del broker en producción:** TLS, autenticación por servicio (SASL SCRAM o mTLS, según el hosting), ACL por principal (cada servicio escribe solo en sus topics y en los de auditoría, y lee solo los que consume con su grupo), cifrado del disco y registro de esquemas con autenticación. Sin interfaces que permitan navegar mensajes en producción.
9. **Catálogo como contrato:** AsyncAPI 3.1.0 por servicio en `contracts/asyncapi/`, que referencia los `.avsc` ([ADR-0014](0014-documentacion-de-api-y-codigo.md)).
10. **Evolución:** un cambio incompatible crea un topic nuevo `.v<N+1>`. El productor publica en ambos durante la migración (dos filas en el outbox), los consumidores migran y el topic anterior se retira con un aviso registrado en el catálogo.

## Alternativas consideradas
- **JSON con JSON Schema (o JSON sin registro):** legible y sin generación de código, pero las reglas de compatibilidad de JSON Schema son más débiles (modelos de contenido abierto o cerrado) y el mensaje pesa más. Avro tiene reglas de evolución maduras que el registro aplica. Descartada; el costo de Avro es la generación de código, porque el plugin de Gradle más usado está archivado desde 2023 y hay que usar `avro-compiler` en un plugin de convención propio.
- **Apicurio Registry como servidor:** Apache 2.0 y multiformato. El servidor de Confluent usa la Confluent Community License, que permite usarlo pero no ofrecerlo como servicio en competencia con Confluent. Se elige Confluent por documentación y herramientas; si `legal` objeta la licencia, se cambia por Apicurio sin tocar el código (pendiente en [observaciones](../pending.md)).

## Consecuencias
- Infraestructura nueva: broker y registro. En local suman unos 1,5 GB de memoria; el registro guarda sus esquemas en el topic `_schemas` del mismo broker.
- Repositorio Maven adicional (Confluent) en la cadena de suministro: se fija por grupo (`io.confluent`) para que no sirva otros artefactos.
- Los servicios dependen del registro al arrancar (resuelven y guardan en caché los id de esquema; sin eso no están *ready*), pero no en cada escritura ([ADR-0011](0011-consistencia-outbox-y-proyecciones.md)).
- Cada esquema y cada topic nuevos pasan por el catálogo, la prueba de lista blanca y la revisión de `seguridad`.

## Resultado del spike F1-01b (2026-12-21)
Se probó con Spring Boot 4.2.1, PostgreSQL 18, Kafka 4.4.0 y Schema Registry 8.4.1 en Testcontainers. **Compatible, con dos ajustes obligatorios:**

1. Excluir `org.apache.kafka:kafka-clients` de `io.confluent:kafka-avro-serializer`: Confluent trae `8.4.1-ccs`, que desplaza al 4.4.0 del BOM de Boot y no está en Maven Central.
2. Declarar los paquetes de eventos en la propiedad de sistema `org.apache.avro.SERIALIZABLE_PACKAGES` al arrancar cada servicio y en las pruebas: sin eso, Avro 1.12.2 rechaza las clases generadas al consumir.

Se comprobó que un evento publicado dos veces por una caída del relay se procesa una vez, que dos relays concurrentes no duplican, que el consumidor continúa la traza guardada en el outbox y que su *span* no incluye la clave del mensaje. Jackson 2 (2.22.3) y Jackson 3 (3.1.9) conviven.

Quedan sin probar: Schema Registry caído y resolución de ids al arrancar, compatibilidad `FULL_TRANSITIVE`, `.dlt`, envío de trazas a un colector y arranque como imagen.

## Fuentes (consultadas el 2026-12-20)
- [Descargas de Apache Kafka](https://kafka.apache.org/community/downloads/) (4.4.0 del 2026-10-22, imagen `apache/kafka:4.4.0`)
- [Versiones gestionadas por Spring Boot 4.2](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html) (`kafka-clients` 4.4.0, `spring-kafka` 4.2.0, `testcontainers-kafka` 2.0.5)
- [Manejo de errores de Spring for Apache Kafka](https://docs.spring.io/spring-kafka/reference/kafka/annotation-error-handling.html) y [reintentos no bloqueantes](https://docs.spring.io/spring-kafka/reference/4.2/retrytopic/features.html) (pierden el orden)
- [Notas de Confluent Platform 8.4](https://docs.confluent.io/platform/8.4/release-notes/index.html) (Kafka 4.4; parche 8.4.1) y [FAQ de la Confluent Community License](https://confluent.io/confluent-community-license-faq)
- [Avro 1.12.2](https://avro.apache.org/blog/2026/08/12/avro-1.12.2/) y [estado del plugin gradle-avro-plugin](https://www.github.com/davidmc24/gradle-avro-plugin/releases) (archivado)
- [Apicurio Registry 3.x](https://docs.redhat.com/en/documentation/red_hat_build_of_apicurio_registry/3.0/html-single/release_notes_for_apicurio_registry_3.0/index)
