# ADR-0008: Límites de módulos con Spring Modulith y ArchUnit

- Estado: **Reemplazado** por [ADR-0009](0009-microservicios-y-fronteras.md) (2026-12-20).
- Fecha: 2026-12-20
- Decisión del usuario: módulos `identity`, `scheduling`, `clinicalrecord` y `audit`.

> Nota de reemplazo (2026-12-20): los cuatro módulos pasan a ser servicios con su propia base, y el límite lo hace cumplir el build (un servicio no depende de otro) y la red, no Spring Modulith. Las reglas de ArchUnit del punto 5 siguen vigentes dentro de cada servicio ([ADR-0009](0009-microservicios-y-fronteras.md), punto 6). La regla «sin claves foráneas entre esquemas» pasa a ser «una base por servicio». Spring Modulith se retira. El texto de abajo se conserva como historia y no se modificó.
- Detalle: [plan de la fase 1](../arquitectura/fase-1-plan.md#estructura-de-paquetes)

## Contexto
[ADR-0001](0001-monolito-modular-y-stack-base.md) dejaba los límites entre módulos a la convención y la revisión. En un sistema con datos de salud, un import indebido (por ejemplo, la agenda leyendo un repositorio de la ficha) se salta la autorización y la auditoría del módulo dueño. Hace falta que lo detecte una prueba automática y no solo una persona en la revisión.

## Decisión
1. **Spring Modulith 2.2** define los módulos como subpaquetes directos del paquete raíz (propuesta: `cl.vitacore`): `identity`, `scheduling`, `clinicalrecord`, `audit` y un módulo técnico `platform`.
2. La API pública de cada módulo es su paquete raíz (fachadas, `record` de DTO y eventos). Todo lo demás vive en `<modulo>.internal..` y no se puede usar desde fuera.
3. Dependencias permitidas, declaradas con `@ApplicationModule(allowedDependencies = ...)` en cada `package-info.java`:

   | Módulo | Puede depender de |
   | --- | --- |
   | `platform` | ninguno |
   | `audit` | `platform` |
   | `identity` | `audit`, `platform` |
   | `scheduling` | `identity`, `audit`, `platform` |
   | `clinicalrecord` | `identity`, `scheduling`, `audit`, `platform` |

   `platform` contiene seguridad (resource server, contexto del actor), cifrado, manejo de errores, arranque del servidor FHIR y observabilidad. No conoce los módulos de negocio: reúne los beans que ellos registran (por ejemplo, los `IResourceProvider` de FHIR).
4. Una prueba unitaria `ModularityTest` ejecuta `ApplicationModules.of(VitaCoreApplication.class).verify()` (detecta ciclos, accesos a `internal` y dependencias no declaradas) y forma parte de `./gradlew test`.
5. **ArchUnit**, que ya llega como dependencia de Spring Modulith, cubre las reglas de [estándares de código](../../CODING_STANDARDS.md) que Modulith no comprueba: nada de inyección por campo, `@Transactional` fuera de los controladores, controladores sin acceso a repositorios, entidades JPA fuera de las firmas públicas y ningún uso de `java.util.Date` ni de `LocalDateTime` sin zona en la agenda.
6. **Datos**: un esquema PostgreSQL por módulo (`identity`, `scheduling`, `clinicalrecord`, `audit`). No hay claves foráneas entre esquemas: se referencia por id (UUID) y la existencia se valida con la API del módulo dueño ([modelo de datos](../arquitectura/modelo-datos.md)).
7. La comunicación entre módulos es síncrona por API pública. Los eventos de aplicación (con el registro de publicaciones JDBC de Modulith) se reservan para efectos que pueden diferirse, como crear el recordatorio al reservar una hora (fase 4), y nunca para la auditoría ([ADR-0007](0007-auditoria-fail-closed.md)).

## Alternativas consideradas
- **Solo convención y revisión**: sin costo, pero los errores se detectan tarde o nunca. Descartada.
- **Solo ArchUnit**: sirve, pero habría que escribir a mano las reglas de módulos, ciclos y paquetes internos que Modulith ya trae.
- **Multiproyecto Gradle (un subproyecto por módulo)**: el límite lo haría cumplir el compilador, pero multiplica la configuración de build sin aportar más que Modulith para un solo artefacto. Se reconsidera si un módulo se separa como servicio.

## Consecuencias
- Dependencias nuevas: `spring-modulith-starter-core` y `spring-modulith-starter-test` (y la de JDBC cuando se usen eventos). Se justifican por el riesgo de saltarse la autorización.
- `clinicalrecord` depende de `scheduling` para consultar la relación tratante (`CareRelationshipQuery`). El sentido inverso está prohibido.
- El paquete raíz `cl.vitacore` y el `group` de Gradle son una propuesta pendiente de confirmar ([pendientes](../pending.md)).
