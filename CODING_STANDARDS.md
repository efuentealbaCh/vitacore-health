# Estándares de código

Guían los cambios y las revisiones en VitaCore. Aplícalos al comportamiento que cambias y conserva los contratos y datos existentes. El vocabulario está en [GLOSSARY.md](GLOSSARY.md).

> Estado: **borrador** pendiente de confirmación del usuario. Las decisiones abiertas están en [observaciones pendientes](docs/pending.md).

## General
- Cada regla de negocio tiene un único lugar autoritativo: el servicio de dominio del módulo dueño (ver [arquitectura](docs/ARQUITECTURA.md)). Los controladores REST y FHIR solo traducen y delegan; los clientes solo presentan las acciones disponibles.
- Lecturas, decisiones y escrituras que dependen entre sí son atómicas (`@Transactional` en el servicio, no en el controlador); conserva los límites de transacción existentes. El control de choques de horario no depende solo de una lectura previa.
- Los tipos conservan el significado de estados y errores entre capas; valida los datos externos en vez de forzar tipos. Usa códigos de error estables para los clientes y mensajes controlados para las personas, sin exponer detalles internos.
- Los nombres siguen el glosario y los contratos existentes; cambiar un modelo interno no rompe datos guardados, rutas públicas ni consumidores.
- Extrae lógica compartida solo cuando los consumidores tienen la misma responsabilidad; evita abstracciones que solo mueven código.

## Java y Spring
- Código, identificadores y commits en inglés; documentación en español.
- Un módulo no importa entidades, repositorios ni paquetes internos de otro: usa su API pública.
- Inyección por constructor; nada de inyección por campo.
- Entidades JPA dentro de su módulo; la API expone DTO o recursos FHIR, nunca entidades.
- Usa `record` para DTO y valores inmutables, y `java.time` con zona explícita para fechas y horas de agenda.

## Pruebas
- Prueba el comportamiento relevante a través del flujo afectado, incluidas denegaciones de acceso, reintentos y concurrencia cuando afectan al resultado.
- Unitarias con JUnit 5 y Mockito (`*Test.java`); integración con Testcontainers contra PostgreSQL y Keycloak reales (`*IT.java`); sin H2 ni base en memoria. Pruebas de contrato para la API.
- Cobertura mínima del 70 % en dominio y servicios, medida con JaCoCo en `./gradlew check`.
- Los datos de prueba son ficticios; nunca uses datos reales de pacientes.

## Seguridad y datos sensibles
- Toda ruta exige autenticación salvo las marcadas como públicas de forma explícita (por ejemplo, salud de Actuator).
- La autorización por recurso (qué ficha u hora puede ver o cambiar cada usuario) se comprueba en el servicio, no solo con el rol en la ruta.
- Los datos sensibles van en campos cifrados; no se escriben en logs, métricas, trazas, mensajes de error ni URL.
- Las claves de cifrado y los secretos se leen del entorno; nunca van al repositorio ni a los logs.

## Auditoría
- Cada lectura y cambio de la ficha clínica genera un evento de auditoría con quién, qué y cuándo, también cuando se deniega.
- El evento se registra en la misma operación que el acceso: si no se puede auditar, el acceso no se completa.
- Los eventos de auditoría no se modifican ni se borran desde la aplicación.

## Migraciones Flyway
- Todo cambio de esquema es una migración nueva `V<n>__<descripcion_en_ingles>.sql` en `src/main/resources/db/migration`.
- Una migración aplicada nunca se edita ni se renombra; los errores se corrigen con otra migración.
- Las migraciones se prueban con Testcontainers en `./gradlew check`.
- Un cambio que borra o reescribe datos requiere aprobación explícita del usuario antes de aplicarse.
