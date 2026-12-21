# Desarrollo y operación

> **Parcialmente verificado.** Desde el 2026-12-21 existen `vitacore-platform` y los cinco servicios vacíos; `docker-compose.yml` aún no. Los comandos de abajo son los previstos en [ADR-0002](adr/0002-gradle-como-herramienta-de-build.md) y en el [plan de la fase 1](arquitectura/fase-1-plan.md), y no se pueden ejecutar todavía. La configuración de ejemplo irá en un `.env.example` en la raíz.

## Desarrollo local
- Requisitos: JDK 21 y Docker con Docker Compose v2, con al menos 8 GB de RAM para Docker. Gradle no hace falta instalado: se usa `./gradlew`.
- Arrancar todo el entorno: `docker compose up -d --wait`. Levanta `gateway`, `identity`, `scheduling`, `clinicalrecord`, `audit`, PostgreSQL (una base por servicio), Keycloak, Kafka, Schema Registry y `kafka-init`, que crea los topics y termina. Con trazas, métricas y tableros: `docker compose --profile observability up -d --wait` (añade el colector de OpenTelemetry, Tempo, Prometheus y Grafana).
- Puertos en el equipo (solo `127.0.0.1`): gateway 8080 (única entrada a VitaCore), Keycloak 8180, PostgreSQL 5432, Kafka 9094, Schema Registry 8085, Prometheus 9090 y Grafana 3000. Los servicios no publican puertos: se llega a ellos por el gateway.
- Estado y logs: `docker compose ps` y `docker compose logs -f <servicio>`. Los logs son JSON con `service`, `request_id` y `trace_id`.
- Detener sin borrar datos: `docker compose down`. Borrar también los volúmenes (bases y Kafka): `docker compose down -v`, solo si se quiere empezar de cero.
- Los secretos (contraseñas de cada base, clientes de Keycloak, juegos de claves de cada servicio) se leen de variables de entorno; nunca van al repositorio.

## Compilar y probar
Cada repositorio se compila por separado. Primero, una vez y tras cada cambio en `vitacore-platform`: `./gradlew publishAll` en ese repositorio.

| Para | Comando, dentro del repositorio | Necesita Docker |
| --- | --- | --- |
| Compilar | `./gradlew compileJava` | No |
| Unitarias y ArchUnit | `./gradlew test` | No |
| Integración | `./gradlew integrationTest` | Sí, cuando existan pruebas con Testcontainers |
| Todo (formato, análisis, pruebas, Javadoc y cobertura) | `./gradlew check` | Igual |

## Depurar un servicio fuera de Docker
En el repositorio del servicio: `./gradlew bootRun --args='--spring.profiles.active=local'`. Puertos: gateway 8080, `identity` 8091, `scheduling` 8092, `clinicalrecord` 8093 y `audit` 8094; la salud (gestión) en 9090 a 9094 respectivamente. La conexión con la infraestructura de Compose se documentará cuando exista (F1-06). Ojo: 9090 y 9094 coinciden con los puertos previstos de Prometheus y Kafka; se ajusta en F1-06.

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
