# ADR-0004: FHIR R5 con el servidor REST de HAPI FHIR

- Estado: Aceptado (aprobado por el usuario el 2026-12-21)
- Fecha: 2026-12-20 (revisado el mismo día para microservicios: puntos 2 y 6 de la decisión)
- Decisión del usuario: usar el estándar vigente y el más completo; R5 por defecto salvo bloqueo real.
- Detalle: [FHIR en VitaCore](../arquitectura/fhir.md)

## Contexto
Versiones disponibles (verificado el 2026-12-20):
- **R5 (5.0.0, 2023-03-26)** es la «current published version» según el historial oficial de HL7. Es la más completa: rediseña `Appointment`, `Encounter`, `AuditEvent` y `Consent`, e introduce `CodeableReference`.
- **R4 (4.0.1)** y **R4B (4.3.0)** son anteriores. R4 tiene el contenido normativo base y es la versión sobre la que está casi todo el ecosistema.
- **R6** sigue en balotaje y no aparece en el historial oficial de publicaciones; no es candidata.
- **HL7 Chile CL Core 1.9.3** (trial-use, 2025-06-02) es la guía nacional. Está construida sobre **FHIR 4.0.1** (con paquete R4B) y no tiene perfil de `Appointment`.
- HAPI FHIR soporta R4, R4B y R5 con módulos de estructuras y validación propios.
- La Ley 20.584 (art. 13, texto vigente) exige que la ficha clínica electrónica pueda interoperar con otros prestadores y deja los estándares al Ministerio de Salud. No pude verificar qué estándar técnico fijó el Ministerio.

## Decisión
1. **FHIR R5** como versión de la API FHIR de VitaCore, publicada bajo una URL base con versión: `/fhir/r5`.
2. **Servidor REST de HAPI FHIR** (`RestfulServer`) en **cada servicio dueño de recursos FHIR** (`identity`, `scheduling`, `clinicalrecord` y `audit`), registrado como servlet de Spring Boot detrás de la cadena de Spring Security, con la configuración común de la librería `platform-fhir`. Los proveedores de recursos traducen desde el dominio del servicio. El gateway enruta `/fhir/r5/<TipoDeRecurso>` al servicio dueño de ese tipo ([FHIR](../arquitectura/fhir.md#servidores-y-enrutamiento)). No se usa el servidor JPA de HAPI: los datos viven en las tablas de cada servicio y FHIR es una representación.
3. Validación de toda entrada con el validador de HAPI (`FhirInstanceValidator`) contra la base R5 y los perfiles propios de VitaCore. La respuesta se valida en las pruebas.
4. **Alineación con CL Core sin declarar conformidad**: los perfiles R5 de VitaCore reutilizan las convenciones chilenas de CL Core (identificador RUN, segundo apellido, país emisor del documento, identidad de género). La conformidad con CL Core no se puede declarar en R5.
5. Salida prevista para interoperar: una fachada `/fhir/r4` que convierte con `hapi-fhir-converter` (R5→R4) y valida contra `hl7.fhir.cl.clcore`. No se construye en el MVP. Se activa si la interoperabilidad con otros prestadores entra en el alcance.
6. **Una sola API FHIR hacia afuera:** la `CapabilityStatement` agregada (`/fhir/r5/metadata`) y el descubrimiento SMART son un contrato versionado en `contracts/fhir/` que sirve el gateway. Cada servicio prueba que lo que expone coincide con su parte. Las búsquedas con `_include`, `_revinclude` o encadenadas entre recursos de servicios distintos, y los `Bundle` de transacción con recursos de más de un servicio, no se soportan y la `CapabilityStatement` no los declara.

## Alternativas consideradas
- **R4 con CL Core como API principal**: conformidad nacional inmediata y el mayor ecosistema, pero es una versión anterior y menos completa, en contra de la preferencia del usuario. Para el MVP no es un bloqueo real, porque la integración con terceros está fuera de alcance ([idea](../vitacore-health.md), §2). Pasa a ser la opción a revisar si la interoperabilidad se vuelve requisito.
- **Controladores Spring con los modelos de HAPI**: más control sobre las rutas, pero habría que reimplementar `CapabilityStatement`, el análisis de parámetros de búsqueda, la paginación de `Bundle`, `OperationOutcome` y `_format`. Descartada.
- **Servidor JPA de HAPI como repositorio clínico**: duplica el modelo de dominio y ata el esquema y las versiones de Hibernate a HAPI. Descartada.

## Consecuencias
- Riesgo principal: si un prestador, el Ministerio de Salud o un cliente exige CL Core (R4), hay que construir la fachada R4. El costo se acota porque el dominio es independiente de la versión y HAPI trae convertidores. La pregunta está en [pendientes](../pending.md).
- SMART App Launch 2.2 se define sobre R4, pero su sintaxis de scopes es la misma para R5. Se usa sin contexto de lanzamiento EHR en el MVP ([fhir.md](../arquitectura/fhir.md#smart-on-fhir-y-scopes)).
- Algunos recursos R5 tienen un nivel de madurez bajo. Se documentan por recurso y se prueban contra el validador.
- La compatibilidad de HAPI 9.0.0 con Boot 4.2 se comprueba en la tarea F1-16 ([ADR-0003](0003-spring-boot-4-2-y-versiones-de-plataforma.md)).
- Con microservicios, HAPI se carga en cuatro servicios en vez de uno (más memoria y arranque más lento por servicio). La cadena de validación se configura una vez en `platform-fhir`, y cada servicio solo precarga los perfiles de sus recursos.

## Fuentes (consultadas el 2026-12-20)
- [Historial de publicaciones FHIR](https://hl7.org/fhir/history.html) y [balotaje R6](https://hl7.org/fhir/6.0.0-ballot3/ballot-intro.html)
- [CL Core, versión publicada](https://hl7chile.cl/fhir/ig/clcore/) y [perfil CL Paciente](https://hl7chile.cl/fhir/ig/clcore/StructureDefinition-CorePacienteCl.html)
- [Versiones FHIR soportadas por HAPI](https://hapifhir.io/hapi-fhir/docs/getting_started/versions.html)
- [SMART App Launch 2.2: scopes](https://hl7.org/fhir/smart-app-launch/scopes-and-launch-context.html)
- [Ley 20.584, texto vigente (BCN)](https://www.bcn.cl/leychile/navegar?idNorma=1039348)
