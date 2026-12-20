# Estándar de documentación de la API y del código

> Estado: **borrador técnico**, pendiente de ✅arquitectura. Decisión: [ADR-0014](../adr/0014-documentacion-de-api-y-codigo.md). Las reglas cortas para revisar están en los [estándares de código](../../CODING_STANDARDS.md#documentación); aquí está el detalle con ejemplos. Nada de esto está implementado.

## Qué se documenta, dónde y quién lo comprueba

| Qué | Formato y herramienta | Dónde vive | Fuente de verdad | Lo comprueba |
| --- | --- | --- | --- | --- |
| API REST de cada servicio | OpenAPI 3.1 generado por springdoc-openapi 3.3.0 | Anotaciones en `web` y contrato en `contracts/openapi/<servicio>.yaml` | El código (código primero), con el contrato versionado | `OpenApiContractIT` (diferencias) y `oasdiff` en la CI (cambios incompatibles) |
| API FHIR | Perfiles R5 y `CapabilityStatement` agregada | `contracts/fhir/` | El contrato (conformidad primero) | Prueba de cada servicio contra su parte de la `CapabilityStatement` |
| Eventos de Kafka | Avro (`.avsc`) y AsyncAPI 3.1.0 | `contracts/avro/` y `contracts/asyncapi/<servicio>.yaml` | Los `.avsc` (contrato primero) | Prueba de compatibilidad y lista blanca; CLI de AsyncAPI en la CI |
| API pública del código | Javadoc | `domain`, `application`, DTO de `web` y `libs/*` | El código | `javadoc` con *doclint* en `./gradlew check` |
| Responsabilidad de cada paquete | `package-info.java` con `@NullMarked` | Cada paquete | El código | Regla de ArchUnit (todo paquete tiene `package-info`) y NullAway |
| Decisiones | ADR | `docs/adr/` | El ADR | `reviewer` |
| Diagramas | Mermaid (C4 de contexto y contenedores, componentes, despliegue, clases, estados y secuencias) | Dentro de los documentos de `docs/` | El documento | Renderizado con mermaid-cli en la CI |

## API REST (OpenAPI con springdoc)

### Reglas
1. **Código primero, contrato versionado.** springdoc genera el documento desde los controladores. El resultado se guarda en `contracts/openapi/<servicio>.yaml` y forma parte de la PR.
2. **Anotaciones obligatorias:**
   - `@Tag` en cada controlador (nombre del recurso y descripción).
   - `@Operation` en cada método con `operationId` estable (verbo y recurso en inglés), `summary` de una línea y `description` con quién puede usarlo y qué queda auditado.
   - Un `@ApiResponse` por cada estado posible. Los errores usan `application/problem+json` con el esquema común `ApiProblem` (de `platform-core`) y nombran su `code` estable.
   - `@Schema` en cada DTO y en cada campo, con `description` y `example`. Los ejemplos son **siempre ficticios**: UUID de prueba, fechas de ejemplo y textos inventados; nunca un RUN, nombre o dato de salud real.
   - `@Parameter` en los parámetros de ruta y de consulta; `@Parameter(hidden = true)` en el `ActorContext`.
   - `@SecurityRequirement(name = "oidc")` en cada controlador. El esquema `oidc` (OpenID Connect con la URL de descubrimiento de Keycloak) se declara una vez en `platform-core`.
3. **Nada sensible en el contrato:** ninguna búsqueda por RUN en la URL (va en el cuerpo), ningún ejemplo con datos reales y ninguna descripción que revele detalles internos (tablas, clases o stack).
4. **Exposición:**

   | Perfil | `/v3/api-docs` del servicio | Swagger UI |
   | --- | --- | --- |
   | `local` | Sí, en la red interna | En el gateway, con los cuatro servicios (`springdoc.swagger-ui.urls` hacia `/api-docs/<servicio>`) |
   | `test` (CI) | Sí (lo usa `OpenApiContractIT`) | No |
   | `staging` | Solo detrás de autenticación | Solo detrás de autenticación |
   | `prod` | **Deshabilitado** | **Deshabilitado** (una prueba con el perfil `prod` lo comprueba) |

5. **Detección de cambios:**
   - `OpenApiContractIT` (en cada servicio) arranca el servicio con Testcontainers, descarga `/v3/api-docs` y falla si difiere de `contracts/openapi/<servicio>.yaml`. El documento generado queda en `build/openapi/` para copiarlo cuando el cambio es intencional.
   - En la CI, `oasdiff breaking` compara el contrato de la PR con el de `main` y falla con cambios incompatibles (`--fail-on ERR`). Un cambio incompatible exige una ruta nueva (`/api/v2`).

### Ejemplo de controlador documentado

Ilustrativo (servicio `identity`); no es código del repositorio.

```java
/**
 * Endpoints de otorgamiento de roles adicionales. Solo traduce HTTP:
 * la autorización por recurso, la auditoría y el evento los hace
 * {@link RoleGrantService}.
 */
@Tag(name = "Role grants", description = "Otorgamiento y revocación de roles adicionales")
@SecurityRequirement(name = "oidc")
@RestController
@RequestMapping("/api/v1")
class RoleGrantController {

    private final RoleGrantService roleGrants;

    RoleGrantController(RoleGrantService roleGrants) {
        this.roleGrants = roleGrants;
    }

    @Operation(
            operationId = "grantRole",
            summary = "Otorga un rol adicional a un usuario",
            description = "Solo ADMINISTRATOR con MFA (acr 2) y nunca a sí mismo. "
                    + "Se audita siempre, también cuando se deniega.")
    @ApiResponse(responseCode = "201", description = "Otorgamiento creado",
            content = @Content(schema = @Schema(implementation = RoleGrantResponse.class)))
    @ApiResponse(responseCode = "401", description = "AUTH_REQUIRED, AUTH_INVALID_TOKEN o AUTH_STEP_UP_REQUIRED",
            content = @Content(mediaType = "application/problem+json",
                    schema = @Schema(implementation = ApiProblem.class)))
    @ApiResponse(responseCode = "403", description = "ACCESS_DENIED",
            content = @Content(mediaType = "application/problem+json",
                    schema = @Schema(implementation = ApiProblem.class)))
    @ApiResponse(responseCode = "409", description = "ROLE_GRANT_OVERLAP",
            content = @Content(mediaType = "application/problem+json",
                    schema = @Schema(implementation = ApiProblem.class)))
    @ApiResponse(responseCode = "422", description = "ROLE_GRANT_NOT_ALLOWED",
            content = @Content(mediaType = "application/problem+json",
                    schema = @Schema(implementation = ApiProblem.class)))
    @ApiResponse(responseCode = "503", description = "AUDIT_UNAVAILABLE",
            content = @Content(mediaType = "application/problem+json",
                    schema = @Schema(implementation = ApiProblem.class)))
    @PostMapping("/users/{userId}/role-grants")
    @ResponseStatus(HttpStatus.CREATED)
    RoleGrantResponse grant(
            @Parameter(description = "Usuario que recibe el rol",
                    example = "0190a5b2-7c1e-7000-8000-000000000101")
            @PathVariable UUID userId,
            @Valid @RequestBody GrantRoleRequest request,
            @Parameter(hidden = true) ActorContext actor) {
        return roleGrants.grant(actor, userId, request.toCommand());
    }
}

/** Datos para otorgar un rol adicional. */
@Schema(description = "Otorgamiento de un rol adicional")
record GrantRoleRequest(
        @Schema(description = "Rol adicional", example = "SITE_MANAGER")
        @NotNull Role role,
        @Schema(description = "Sede del alcance; obligatoria para roles de sede",
                example = "6f1c2a8e-0000-4000-8000-000000000001")
        @Nullable UUID siteId,
        @Schema(description = "Inicio de la vigencia (UTC)", example = "2027-01-01T03:00:00Z")
        @NotNull Instant validFrom,
        @Schema(description = "Fin de la vigencia (UTC), como mucho 12 meses después",
                example = "2027-12-31T03:00:00Z")
        @Nullable Instant validUntil,
        @Schema(description = "Motivo del otorgamiento; nunca datos de salud",
                example = "Jefatura de la sede Centro", maxLength = 500)
        @NotBlank @Size(max = 500) String reason) {
}
```

## API FHIR

- La `CapabilityStatement` agregada (`contracts/fhir/CapabilityStatement-vitacore.json`) y los perfiles R5 de VitaCore son el contrato. El gateway sirve la `CapabilityStatement` en `/fhir/r5/metadata` ([FHIR](fhir.md#capabilitystatement)).
- Cada servicio tiene una prueba que compara los recursos, interacciones y parámetros de búsqueda que registra su `RestfulServer` con su parte del contrato.
- Los proveedores de recursos documentan en Javadoc el mapeo dominio → R5 y lo que no se soporta.

## Eventos: AsyncAPI y Avro

- Los `.avsc` llevan `doc` en el registro y en cada campo ([catálogo de eventos](eventos.md)).
- Un documento AsyncAPI por servicio en `contracts/asyncapi/<servicio>.yaml` con sus operaciones `send` y `receive`. Los mensajes referencian los `.avsc`; no repiten los campos.
- La CI valida cada documento con el CLI de AsyncAPI.

Ejemplo ilustrativo (`contracts/asyncapi/clinicalrecord.yaml`, solo la parte de `EncounterRegistered`):

```yaml
asyncapi: 3.1.0
info:
  title: VitaCore clinicalrecord events
  version: 1.0.0
  description: Eventos que publica y consume clinicalrecord. Nunca llevan contenido clínico.
channels:
  encounter:
    address: vitacore.clinicalrecord.encounter.v1
    messages:
      encounterRegistered:
        $ref: '#/components/messages/EncounterRegistered'
operations:
  publishEncounterRegistered:
    action: send
    channel:
      $ref: '#/channels/encounter'
    messages:
      - $ref: '#/channels/encounter/messages/encounterRegistered'
components:
  messages:
    EncounterRegistered:
      name: EncounterRegistered
      title: Atención registrada
      summary: Hecho de la atención para cerrar la hora; sin contenido clínico.
      contentType: application/octet-stream
      payload:
        schemaFormat: application/vnd.apache.avro;version=1.9.0
        schema:
          $ref: '../avro/clinicalrecord/EncounterRegistered.avsc'
      bindings:
        kafka:
          key:
            type: string
            description: encounterId (UUID)
```

## Código Java

### Javadoc
- **Obligatorio** en los tipos y métodos públicos de `domain` y `application`, en los DTO de `web` y en la API pública de cada librería de `libs/`.
- Explica **por qué** y **qué garantiza**: la regla del glosario que aplica, las precondiciones, qué audita, qué evento publica y qué excepciones con código estable lanza. No repite la firma ni el nombre del método.
- Usa los términos del [glosario](../../GLOSSARY.md) y enlaza con `{@link}`.
- Nunca incluye datos reales ni ejemplos con datos de personas.
- `./gradlew check` ejecuta `javadoc` con `-Xdoclint:all` y las advertencias como error sobre esos paquetes.

### `package-info.java`
Uno por paquete, con la responsabilidad del paquete en una o dos frases y `@NullMarked` (JSpecify). Ejemplo ilustrativo:

```java
/**
 * Casos de uso de otorgamiento y revocación de roles adicionales. Cada método
 * público es una transacción: decide el permiso, registra el evento de auditoría
 * en {@code audit_outbox} y escribe el evento de dominio en el outbox, o no
 * cambia nada.
 */
@NullMarked
package cl.vitacore.identity.application;

import org.jspecify.annotations.NullMarked;
```

### Comentarios en el código
Solo donde el porqué no es evidente (por ejemplo, por qué una lectura de la ficha usa una transacción de escritura). Sin código comentado ni comentarios que repitan el código.

## Arquitectura

- **ADR** en `docs/adr/NNNN-titulo.md` con: estado, fecha, decisión del usuario (si la hay), contexto, decisión, alternativas consideradas (como máximo una por decisión), consecuencias y fuentes. Un ADR aceptado no se reescribe: se reemplaza por otro y se marca como «Reemplazado».
- **Diagramas Mermaid** dentro del documento que explican. Identificadores en inglés y textos en español. Niveles C4: contexto y contenedores en [UML](uml.md#contexto-c4-nivel-1); componentes y secuencias, donde se usan. Cada diagrama tiene un título de sección que dice qué muestra.

## Lista de comprobación para la PR

- [ ] Endpoints nuevos o cambiados con todas las anotaciones y ejemplos ficticios; contrato `contracts/openapi/` actualizado.
- [ ] Sin cambios incompatibles, o con ruta nueva y aviso.
- [ ] Eventos nuevos o cambiados con `doc`, compatibilidad comprobada, AsyncAPI y [catálogo](eventos.md) actualizados.
- [ ] Javadoc en la API pública cambiada y `package-info.java` en los paquetes nuevos.
- [ ] ADR si cambia una decisión; diagramas actualizados si cambia un flujo.
