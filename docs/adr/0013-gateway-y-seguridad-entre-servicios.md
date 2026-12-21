# ADR-0013: API Gateway y seguridad entre servicios

- Estado: Aceptado (aprobado por el usuario el 2026-12-21)
- Fecha: 2026-12-20
- Detalle: [matriz de permisos](../arquitectura/permisos.md#dónde-se-hace-cumplir-cada-control), [catálogo de servicios](../arquitectura/servicios.md) y [plan de la fase 1](../arquitectura/fase-1-plan.md#gateway)

## Contexto
Con cinco desplegables ([ADR-0009](0009-microservicios-y-fronteras.md)), los clientes necesitan una sola entrada y los servicios deben protegerse también entre sí. La autorización por recurso y la auditoría fail-closed viven en el servicio dueño del dato ([ADR-0005](0005-perfiles-y-roles-adicionales.md), [ADR-0012](0012-auditoria-fail-closed-distribuida.md)): un rechazo que ocurra fuera de ese servicio no quedaría auditado.

## Decisión
1. **Spring Cloud Gateway Server Web MVC** (Spring Cloud 2026.0.1, Gateway 5.1.1, artefacto `spring-cloud-starter-gateway-server-webmvc`) como única entrada externa (`gateway`). Usa el mismo modelo de programación que los servicios (Web MVC con hilos virtuales).
2. **Responsabilidades del gateway** (y solo estas):
   - enrutamiento por lista blanca: `/api/v1/<recurso>` y `/fhir/r5/<TipoDeRecurso>` hacia el servicio dueño ([tabla de rutas](../arquitectura/servicios.md#rutas-del-gateway)); cualquier otra ruta responde 404. `/internal/**`, `/actuator/**` y `/v3/api-docs/**` de los servicios nunca se exponen;
   - **autenticación**: valida el JWT de Keycloak (firma por JWKS, `iss`, `aud = vitacore-api`, `exp`) y rechaza con 401 un token ausente o inválido. Un token inválido no identifica a nadie ni a ningún recurso, así que no es un acceso auditable: se cuenta en una métrica sin el token;
   - reenvía la cabecera `Authorization` tal cual (sin sesión ni `TokenRelay`, que es para clientes OAuth2 con sesión);
   - elimina las cabeceras que un cliente podría falsificar (`X-Request-Id`, `X-Forwarded-*` y cualquier `X-Vitacore-*`) y genera `X-Request-Id` (UUIDv7);
   - límites de tamaño de cuerpo y cabeceras, tiempos de espera por ruta (sin reintentos: los comandos no son idempotentes), CORS para el cliente web de demo y cabeceras de seguridad;
   - sirve la `CapabilityStatement` FHIR agregada y el descubrimiento SMART como contrato estático ([ADR-0004](0004-fhir-r5-con-hapi-fhir.md));
   - en `local`, Swagger UI con las especificaciones de todos los servicios ([ADR-0014](0014-documentacion-de-api-y-codigo.md)).
3. **El gateway no decide permisos.** Ni roles, ni scopes, ni `acr`: todo eso lo decide y lo audita el servicio dueño. Así cada rechazo con identidad queda auditado.
4. **Cada servicio es un *resource server* que vuelve a validar el JWT** (confianza cero): no confía en el gateway ni en cabeceras de identidad añadidas por otros, y rechaza cualquier petición sin un token válido, venga de donde venga. El costo es bajo: la validación es local, con las JWKS en caché.
5. **Llamadas entre servicios en nombre de un usuario** (en el MVP, `clinicalrecord` → `scheduling`): se propaga el mismo token del usuario. El servicio llamado autoriza y audita como si la petición viniera del gateway; así el actor real queda en la auditoría de ambos servicios.
6. **Llamadas de sistema** (sin usuario; ninguna en la fase 1, previstas para un futuro `notification`): *client credentials* de Keycloak con un cliente por servicio y una audiencia propia del servicio llamado; el actor auditado es el servicio, con propósito `HOPERAT`.
7. **Identidad de servicio y transporte:**
   - **Producción:** mTLS entre todos los servicios, provisto por la plataforma (malla de servicios o certificados gestionados por el orquestador, según el hosting, que está pendiente). Las políticas de red solo permiten las rutas del [catálogo](../arquitectura/servicios.md#contratos-entre-servicios): gateway → servicios, `clinicalrecord` → `scheduling`, servicios → Kafka, registro, Keycloak y su propia base.
   - **Kafka:** TLS, autenticación por servicio (SASL SCRAM o mTLS) y ACL por principal ([ADR-0010](0010-mensajeria-con-kafka-y-eventos.md)).
   - **PostgreSQL:** roles por servicio (`<servicio>_migrator`, `<servicio>_app`) con acceso solo a su base, y TLS `verify-full`.
   - **KMS:** cada servicio tiene su identidad IAM, que solo puede descifrar los juegos de claves de ese servicio ([ADR-0006](0006-cifrado-de-campos-y-gestion-de-claves.md)).
   - **Local (Compose):** red interna sin mTLS ni ACL de Kafka; es una diferencia documentada y solo hay datos ficticios.
8. **Endurecimiento previsto (no en el MVP):** *token exchange* estándar (RFC 8693, soportado por Keycloak desde la 26.2) para que el token propagado a `scheduling` tenga una audiencia propia, y limitación de tasa por usuario en el gateway (filtro con Bucket4j).

## Alternativas consideradas
- **Gateway Server WebFlux:** más funciones (limitación de tasa con Redis, más filtros), pero introduce un segundo modelo de programación (reactivo) solo para el borde, y Redis. Descartada; se reconsidera si el gateway necesita funciones que solo tiene WebFlux.
- **Autorizar en el gateway** (o un BFF con sesión que decida por rol): descarta pronto, pero el gateway no conoce el recurso (paciente, sede, relación tratante) y sus rechazos no quedarían en la auditoría fail-closed. Descartada; el gateway solo autentica.

## Consecuencias
- El JWT se valida dos veces (gateway y servicio). Es intencional y barato.
- Todo token emitido para `vitacore-api` sirve en cualquier servicio: un servicio comprometido podría reutilizar el token de un usuario contra otro hasta que expire (5 min). Lo mitigan mTLS, las políticas de red y la autorización por recurso; el *token exchange* lo cierra después ([pendientes](../pending.md)).
- El gateway es nuevo punto único de entrada: al menos 2 réplicas en producción, sin estado.

## Fuentes (consultadas el 2026-12-20)
- [Spring Cloud Release Train 2026.0.1](https://docs.spring.io/spring-cloud-release/reference/index.html) (Boot 4.2.1; Gateway 5.1.1; CircuitBreaker 5.1.0) y [generaciones de Spring Cloud](https://api.spring.io/projects/spring-cloud/generations) (2026.0.x con soporte OSS hasta 2027-12-31)
- [Spring Cloud Gateway: variantes](https://docs.spring.io/spring-cloud-gateway/reference/index.html), [starter de Server Web MVC](https://docs.spring.io/spring-cloud-gateway/reference/spring-cloud-gateway-server-webmvc/starter.html), [TokenRelay](https://docs.spring.io/spring-cloud-gateway/reference/spring-cloud-gateway-server-webmvc/filters/tokenrelay.html) y [RateLimiter con Bucket4j](https://docs.spring.io/spring-cloud-gateway/reference/spring-cloud-gateway-server-mvc/filters/ratelimiter.html)
- [Standard Token Exchange en Keycloak 26.2](https://www.keycloak.org/2025/05/standard-token-exchange-kc-26-2) y [RFC 8693](https://rfc-editor.org/rfc/rfc8693)
