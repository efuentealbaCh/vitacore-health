# ADR-0014: Documentación de API, eventos y código

- Estado: Aceptado (aprobado por el usuario el 2026-12-21)
- Fecha: 2026-12-20
- Decisión del usuario: definir un estándar de documentación de la API (OpenAPI por servicio con springdoc) y del código (Javadoc, `package-info.java`, ADR, diagramas como código y AsyncAPI para los eventos).
- Detalle: [estándar de documentación del código](../arquitectura/documentacion-codigo.md) y [estándares de código](../../CODING_STANDARDS.md#documentación)

## Contexto
Con varios servicios que se despliegan por separado, la documentación de las interfaces es un contrato: un cambio sin aviso en una ruta o en un evento rompe a otro servicio o a un cliente. Hay tres tipos de interfaz con herramientas distintas: REST (`/api/v1`), FHIR (`/fhir/r5`) y eventos de Kafka. La idea del proyecto ya pedía «documentación OpenAPI y colección de pruebas».

## Decisión
1. **REST: código primero con contrato versionado.**
   - springdoc-openapi 3.3.0 en cada servicio genera OpenAPI 3.1 desde los controladores. Anotaciones obligatorias: `@Tag` por controlador; `@Operation` con `operationId`, resumen y descripción; un `@ApiResponse` por cada estado posible, incluidos los errores `application/problem+json` con su `code` estable; `@Schema` con descripción y ejemplo en cada campo de los DTO; `@SecurityRequirement` con el esquema OIDC de Keycloak.
   - El documento generado se guarda en el repositorio como contrato: `contracts/openapi/<servicio>.yaml`. Una prueba de integración de cada servicio (`OpenApiContractIT`) arranca el servicio, genera el documento y falla si difiere del guardado. Actualizar el contrato es un cambio visible en la PR.
   - En la CI, `oasdiff breaking` compara el contrato de la PR con el de `main` y falla ante un cambio incompatible (nivel `ERR`). Un cambio incompatible exige una versión nueva de la ruta ([ADR-0011](0011-consistencia-outbox-y-proyecciones.md#decisión)).
   - Los ejemplos usan solo valores ficticios, nunca datos reales.
2. **Eventos: contrato primero.** Los `.avsc` de `contracts/avro/` son la fuente: generan el código y los registra la CI ([ADR-0010](0010-mensajeria-con-kafka-y-eventos.md)). Cada esquema y cada campo llevan `doc`. Cada servicio tiene un documento **AsyncAPI 3.1.0** en `contracts/asyncapi/<servicio>.yaml` con sus operaciones `send` y `receive`, que referencia los `.avsc`. La CI lo valida con el CLI de AsyncAPI.
3. **FHIR: conformidad primero.** Los perfiles R5 de VitaCore y la `CapabilityStatement` agregada viven en `contracts/fhir/`. Una prueba de cada servicio comprueba que lo que expone su servidor HAPI coincide con su parte de la `CapabilityStatement` ([FHIR](../arquitectura/fhir.md#capabilitystatement)).
4. **Publicación:**
   - Los contratos versionados en el repositorio son la documentación publicada; la CI los adjunta como artefactos de cada ejecución. Generar además HTML estático es opcional y la herramienta se elige en la tarea de CI.
   - En `local`, el gateway sirve Swagger UI con las especificaciones de los cuatro servicios (propiedad `springdoc.swagger-ui.urls`, a través de rutas del gateway que solo existen con ese perfil).
   - **En producción, Swagger UI y `/v3/api-docs` están deshabilitados** en todos los servicios y en el gateway; una prueba lo comprueba con el perfil `prod`. En staging, solo detrás de autenticación.
5. **Código:**
   - Javadoc obligatorio en los tipos y métodos públicos de `domain` y `application`, en los DTO de `web` y en la API pública de cada librería de `libs/`. Explica el porqué, las reglas del glosario que aplica y los errores que lanza; no repite la firma.
   - `package-info.java` en cada paquete, con su responsabilidad en una o dos frases y `@NullMarked` (JSpecify, que usan Spring Framework 7 y NullAway).
   - `./gradlew check` ejecuta `javadoc` con *doclint* (`-Xdoclint:all` y advertencias como error) sobre esos paquetes; un Javadoc ausente o mal formado hace fallar el build.
6. **Arquitectura:** las decisiones van en ADR (`docs/adr/`), y los diagramas, como código Mermaid dentro de los documentos (C4 de contexto y contenedores, componentes, despliegue, clases, estados y secuencias). La CI valida que todos los bloques Mermaid se rendericen.

## Alternativas consideradas
- **OpenAPI contrato primero con `openapi-generator`** (interfaces generadas desde el YAML): permite diseñar la API antes del código, pero duplica la fuente de las anotaciones, el código generado complica la revisión y las anotaciones obligatorias quedarían en código que nadie edita. El diseño previo de rutas ya se hace en los documentos de arquitectura (tablas de contratos) antes de implementar. Descartada.
- **Structurizr DSL para C4** (un modelo y varias vistas): evita que los diagramas se contradigan, pero añade una herramienta y un formato que GitHub no muestra. Descartada por ahora; se reconsidera si los diagramas Mermaid empiezan a divergir.

## Consecuencias
- Herramientas nuevas en la CI: `oasdiff` y el CLI de AsyncAPI (imágenes con tag fijo al implementar). No llegan a las imágenes de los servicios.
- Cada PR que cambia una API muestra el diff del contrato; `reviewer` lo revisa como código.
- springdoc 3.3.0 sobre Boot 4.2 se confirma en la tarea F1-15 de la fase 1 ([plan](../arquitectura/fase-1-plan.md)).

## Fuentes (consultadas el 2026-12-20)
- [springdoc-openapi](https://springdoc.org/) (3.3.0; `springdoc.swagger-ui.urls`)
- [oasdiff](https://www.github.com/Tufin/oasdiff) (`breaking` con `--fail-on ERR`)
- [Notas de AsyncAPI 3.1.0](https://www.asyncapi.com/blog/release-notes-3.1.0)
