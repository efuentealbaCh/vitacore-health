# Mapa de cobertura

Los archivos de prueba son la fuente de verdad de sus escenarios. Ejecuta uno con `./gradlew :services:<servicio>:test --tests <Clase>` (unitaria) o `./gradlew :services:<servicio>:integrationTest --tests <Clase>IT` (integración); en una librería, `:libs:<librería>:` en lugar de `:services:<servicio>:`.

| Área | Proyecto | Pruebas automáticas | Flujo de usuario |
| --- | --- | --- | --- |
| Gateway (rutas, token, cabeceras) | `services/gateway` | Sin pruebas todavía | Sin pruebas todavía |
| Identidad, perfiles y roles | `services/identity` | Sin pruebas todavía | Sin pruebas todavía |
| Agenda | `services/scheduling` | Sin pruebas todavía | Sin pruebas todavía |
| Ficha clínica | `services/clinicalrecord` | Sin pruebas todavía | Sin pruebas todavía |
| Auditoría consolidada y conciliación | `services/audit` | Sin pruebas todavía | Sin pruebas todavía |
| Seguridad, cifrado, mensajería, auditoría local y FHIR | `libs/platform-*` | Sin pruebas todavía | — |
| Esquemas de eventos y compatibilidad | `libs/event-schemas`, `contracts/avro` | Sin pruebas todavía | — |
| Contratos OpenAPI, AsyncAPI y FHIR | `contracts/` | Sin pruebas todavía | — |
| Extremo a extremo y resiliencia (Kafka o `audit` caídos) | Compose | Sin pruebas todavía | Sin pruebas todavía |

Este mapa señala puntos de entrada existentes; no afirma que todo esté cubierto en cada ejecución. Pendiente: ver [observaciones pendientes](../../../docs/pending.md).
