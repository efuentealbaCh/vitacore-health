# Desarrollo y operación

> **NO VERIFICADO.** Hoy el repositorio no tiene `settings.gradle.kts`, Gradle Wrapper, servicios ni `docker-compose.yml`: se crean en la fase 1. Los comandos de abajo son los previstos en [ADR-0002](adr/0002-gradle-como-herramienta-de-build.md) y en el [plan de la fase 1](arquitectura/fase-1-plan.md), y no se pueden ejecutar todavía. La configuración de ejemplo irá en un `.env.example` en la raíz.

## Desarrollo local
- Requisitos: JDK 21 y Docker con Docker Compose v2, con al menos 8 GB de RAM para Docker. Gradle no hace falta instalado: se usa `./gradlew`.
- Arrancar todo el entorno: `docker compose up -d --wait`. Levanta `gateway`, `identity`, `scheduling`, `clinicalrecord`, `audit`, PostgreSQL (una base por servicio), Keycloak, Kafka, Schema Registry y `kafka-init`, que crea los topics y termina. Con trazas, métricas y tableros: `docker compose --profile observability up -d --wait` (añade el colector de OpenTelemetry, Tempo, Prometheus y Grafana).
- Puertos en el equipo (solo `127.0.0.1`): gateway 8080 (única entrada a VitaCore), Keycloak 8180, PostgreSQL 5432, Kafka 9094, Schema Registry 8085, Prometheus 9090 y Grafana 3000. Los servicios no publican puertos: se llega a ellos por el gateway.
- Estado y logs: `docker compose ps` y `docker compose logs -f <servicio>`. Los logs son JSON con `service`, `request_id` y `trace_id`.
- Detener sin borrar datos: `docker compose down`. Borrar también los volúmenes (bases y Kafka): `docker compose down -v`, solo si se quiere empezar de cero.
- Los secretos (contraseñas de cada base, clientes de Keycloak, juegos de claves de cada servicio) se leen de variables de entorno; nunca van al repositorio.

## Compilar y probar
| Para | Comando | Necesita Docker |
| --- | --- | --- |
| Compilar todo | `./gradlew compileJava` | No |
| Unitarias y ArchUnit de todo el monorepo | `./gradlew test` | No |
| Integración de todo el monorepo (Testcontainers con PostgreSQL, Keycloak, Kafka y Schema Registry) | `./gradlew integrationTest` | Sí |
| Todo, con análisis estático, Javadoc, contratos y cobertura ≥ 70 % por servicio | `./gradlew check` | Sí |
| Un servicio y las librerías que usa | `./gradlew :services:<servicio>:check` | Sí |
| Una librería | `./gradlew :libs:<librería>:test` | No |
| Una clase de prueba | `./gradlew :services:<servicio>:test --tests <Clase>` o `./gradlew :services:<servicio>:integrationTest --tests <Clase>IT` | La segunda, sí |
| Contrato OpenAPI de un servicio | `./gradlew :services:<servicio>:integrationTest --tests OpenApiContractIT` | Sí |
| Compatibilidad de los esquemas Avro | `./gradlew :libs:event-schemas:check` | No |

## Depurar un servicio fuera de Docker
1. `docker compose stop identity` (o el servicio que se quiera depurar).
2. `./gradlew :services:identity:bootRun` con el perfil `local`: usa el puerto 8091 (`scheduling` 8092, `clinicalrecord` 8093, `audit` 8094) y se conecta por `localhost` a PostgreSQL, Kafka, Schema Registry y Keycloak.
3. Para que el gateway lo use: `VITACORE_ROUTES_IDENTITY_URI=http://host.docker.internal:8091 docker compose up -d gateway`.
4. Al terminar: `docker compose up -d identity gateway` para volver a la configuración normal.

## Runbooks (previstos)
- **Outbox de auditoría atrasado** (alerta `vitacore.audit.outbox.oldest.age` > 5 min): revisar si Kafka o el registro están caídos (`docker compose ps`, salud del servicio). El acceso sigue funcionando y los eventos se publican al volver; no se borra nada a mano.
- **Proyección de acceso sin latido** (alerta a los 15 s; denegación a los 60 s): revisar `identity`, su relay y el consumidor del servicio afectado. Los permisos de personal vuelven solos al llegar el siguiente latido.
- **Registros en un `.dlt`**: el mensaje fallido se inspecciona con las herramientas de Kafka **sin copiar su contenido a tickets ni a chats**; tras corregir la causa, se reprocesa con el procedimiento que documente `devops`.
- **Conciliación `MISMATCH`**: `audit` lista los días y servicios con diferencias. El reenvío (volver a publicar los eventos de ese día desde el `audit_outbox` de la fuente) es un procedimiento aprobado, que en producción requiere confirmación humana ([ADR-0012](adr/0012-auditoria-fail-closed-distribuida.md)).
- **Partición por defecto de `audit_event` con filas**: `dba` crea la partición del rango que falta y mueve las filas.

## Publicación y recuperación
- Antes de desplegar: CI en verde en GitHub Actions (build, contratos, imágenes y `compose-smoke`) y `./gradlew check` local en verde.
- Cada servicio se despliega por separado: primero el trabajo de migración de su base (rol `<servicio>_migrator`) y luego el servicio. Como los esquemas de eventos son compatibles hacia atrás y hacia adelante (`FULL_TRANSITIVE`) y las API solo admiten cambios aditivos, productor y consumidor se despliegan en cualquier orden; un cambio incompatible crea una versión nueva del topic o de la ruta ([ADR-0011](adr/0011-consistencia-outbox-y-proyecciones.md)).
- Pendiente: ver [observaciones pendientes](pending.md) (destino de la demo, orquestador, respaldos de cada base, restauración con reconciliación de proyecciones, RPO y RTO).
