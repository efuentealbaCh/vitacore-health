# ADR-0015: Observabilidad distribuida con trazas

- Estado: Aceptado (aprobado por el usuario el 2026-12-21)
- Fecha: 2026-12-20
- Detalle: [plan de la fase 1](../arquitectura/fase-1-plan.md#observabilidad) y [qué nunca va a logs, métricas ni trazas](../arquitectura/datos-sensibles.md#qué-nunca-va-a-logs-métricas-trazas-ni-mensajes-de-error)

## Contexto
Una petición ahora cruza el gateway, uno o dos servicios, Kafka y los consumidores de otros servicios. Sin trazas distribuidas no se puede saber dónde se pierde tiempo ni por qué un evento no llegó. La idea del proyecto pedía Actuator, Micrometer, Prometheus, Grafana y logs estructurados; las trazas estaban como opcionales para la fase 4. Al mismo tiempo, los ids de paciente y los datos de salud nunca deben llegar a la telemetría, y las instrumentaciones automáticas suelen añadir URL completas, consultas SQL o claves de mensajes (que en algunos topics son el id del paciente).

## Decisión
1. **Instrumentación nativa de Spring Boot 4.2:** `spring-boot-starter-opentelemetry` (puente de Micrometer Tracing con OpenTelemetry y exportación OTLP), gestionado por el BOM de Boot (Micrometer Tracing 1.8.x y OpenTelemetry 1.68.x en Boot 4.2.0). Sin el agente Java de OpenTelemetry.
2. **Propagación W3C (`traceparent`)** por HTTP (gateway → servicio → servicio) y en las cabeceras de Kafka (observación activada en `KafkaTemplate` y en los contenedores de consumidores). El outbox guarda el `traceparent` de la petición que escribió el evento y el relay lo pone en la cabecera, así el *span* del consumidor queda enlazado con la petición original aunque se publique segundos después.
3. **OpenTelemetry Collector** (distribución *contrib*) como único destino de las trazas: aplica una **lista blanca de atributos** y descarta el resto (entre otros, `url.full`, `url.query`, cabeceras, texto de consultas SQL y la clave del mensaje de Kafka). Es una segunda barrera además de la configuración de cada servicio. Exporta a **Grafana Tempo**, que se consulta desde el mismo Grafana.
4. **Métricas:** Prometheus sigue leyendo `/actuator/prometheus` de cada servicio en su puerto de gestión. Métricas nuevas, todas con etiquetas de baja cardinalidad: antigüedad y tamaño de cada outbox, fallas de publicación, retraso de consumidores, frescura de proyecciones, registros en `.dlt`, estado de los *circuit breakers*, duplicados y diferencias de conciliación de auditoría.
5. **Logs:** JSON (formato ECS de Spring Boot) a la salida estándar, con `service`, `trace_id`, `span_id` y `request_id`; nunca el actor ni el paciente. En local se leen con `docker compose logs`; el destino centralizado en producción sigue pendiente.
6. **Muestreo:** 100 % en local y en la CI; 10 % en producción (configurable). `request_id` siempre está en los logs y en la auditoría, así que la correlación con la auditoría no depende del muestreo.
7. **Alertas** (Grafana): las de antes (fallas de auditoría, 5xx, picos de `DENY`, Keycloak o JWKS caídos, pool de conexiones y certificados) más outbox de auditoría con más de 5 min, proyección de acceso con más de 15 s, registros en un `.dlt`, *circuit breaker* abierto, broker o registro no disponibles y diferencias de conciliación.

## Alternativas consideradas
- **Jaeger como backend de trazas:** maduro y con su propia interfaz, pero suma una segunda interfaz además de Grafana. Tempo se integra con los tableros y alertas que ya existen. Descartada.
- **Agente Java de OpenTelemetry:** instrumenta más librerías sin código, pero añade atributos difíciles de controlar (riesgo de ids en la telemetría) y otra pieza en cada imagen. El starter de Boot da la instrumentación de Spring con el control de Micrometer. Descartada.

## Consecuencias
- Contenedores nuevos en el perfil `observability` de Compose: colector y Tempo (tags fijos al implementar), además de Prometheus y Grafana.
- La prueba canario de logs se amplía a las trazas: exporta a un colector de prueba y busca los valores ficticios del paciente.
- El spike de la fase 1 comprueba qué atributos añade la observación de Spring Kafka (por ejemplo, la clave del mensaje) para desactivarlos también en el servicio.

## Fuentes (consultadas el 2026-12-20)
- [OpenTelemetry con Spring Boot](https://spring.io/blog/2025/11/18/opentelemetry-with-spring-boot/) y [observabilidad en Spring Boot 4.2](https://docs.spring.io/spring-boot/4.2/reference/actuator/observability.html)
- [Versiones gestionadas por Spring Boot 4.2](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html) (Micrometer Tracing 1.8.0, OpenTelemetry 1.68.0)
