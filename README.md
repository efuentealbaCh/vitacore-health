# VitaCore

Backend de agenda médica y ficha clínica para clínicas y centros de salud, con recursos HL7 FHIR R5, acceso por rol y auditoría de datos sensibles. Son microservicios en Java 21 y Spring Boot 4.2, cada uno en su propio repositorio. Todos los datos de desarrollo son ficticios.

Este repositorio es el principal: guarda la documentación, la infraestructura local y la coordinación.

## Estado actual

La base técnica está montada, pero **todavía no hay lógica de agenda ni de ficha clínica**. Detalle por tarea en [el estado de la fase 1](docs/tareas/fase-1.md).

| Implementado | Pendiente |
| --- | --- |
| Entorno local con Docker Compose, roles de base y topics | Rutas del gateway (F1-15) |
| Realm de Keycloak con MFA para el personal | Perfiles, roles y proyección de acceso (F1-13, F1-14) |
| Validación del token en los cinco servicios | Auditoría distribuida (F1-12) |
| Migraciones de las cuatro bases | FHIR (F1-16), agenda (fase 2) y ficha clínica (fase 3) |
| Librerías de cifrado y mensajería, y contratos de eventos | Que los servicios usen esas librerías |
| CI en los siete repositorios | Métricas y trazas (F1-17) |

## Repositorios

| Repositorio | Funcionalidad | Diagramas internos |
| --- | --- | --- |
| `vitacore-health` | Documentación, infraestructura y coordinación | Este archivo |
| [`vitacore-platform`](https://github.com/efuentealbaCh/vitacore-platform#readme) | Librerías técnicas y build | Dependencias, clases, outbox e inbox |
| [`vitacore-gateway`](https://github.com/efuentealbaCh/vitacore-gateway#readme) | Entrada única | Componentes, actividad y secuencia |
| [`vitacore-identity`](https://github.com/efuentealbaCh/vitacore-identity#readme) | Usuarios, roles, pacientes y directorio | Componentes, clases, secuencia y datos |
| [`vitacore-scheduling`](https://github.com/efuentealbaCh/vitacore-scheduling#readme) | Disponibilidad y horas | Componentes, secuencia y datos |
| [`vitacore-clinicalrecord`](https://github.com/efuentealbaCh/vitacore-clinicalrecord#readme) | Ficha clínica y relación tratante | Componentes, secuencia y datos |
| [`vitacore-audit`](https://github.com/efuentealbaCh/vitacore-audit#readme) | Auditoría consolidada | Componentes, estados y datos |

## Integración de sistemas

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/diagramas/integracion-oscuro.svg">
  <img alt="Integración de sistemas de VitaCore: clientes, Keycloak, gateway, servicios, PostgreSQL, Kafka, Schema Registry y observabilidad, con lo pendiente en línea discontinua" src="docs/diagramas/integracion-claro.svg">
</picture>

Se genera con [`generar_integracion.py`](docs/diagramas/generar_integracion.py): `python docs/diagramas/generar_integracion.py`.

## Diagramas UML del sistema

La línea discontinua marca lo pendiente. El diseño objetivo completo (contexto, clases de dominio y secuencias de negocio) está en [docs/arquitectura/uml.md](docs/arquitectura/uml.md).

### Casos de uso

Mermaid no tiene diagrama de casos de uso: se representa con actores y óvalos.

```mermaid
flowchart LR
    pat(["Paciente"])
    staff(["Personal"])
    adm(["Administrador"])
    aud(["Auditor"])

    subgraph vc["VitaCore"]
        login([Iniciar sesión])
        me([Consultar quién soy])
        book([Reservar, reprogramar o cancelar horas])
        enc([Registrar una atención])
        read([Consultar la ficha])
        roles([Asignar roles])
        audit([Consultar la auditoría])
    end

    pat --> login
    pat --> me
    staff --> login
    staff --> me
    pat -.-> book
    pat -.-> read
    staff -.-> book
    staff -.-> enc
    staff -.-> read
    adm -.-> roles
    aud -.-> audit
    classDef pend stroke-dasharray: 5 5
    class book,enc,read,roles,audit pend
```

Iniciar sesión está disponible en Keycloak. «Consultar quién soy» es `GET /api/v1/me`, que todavía no pasa por el gateway.

### Componentes

```mermaid
flowchart TB
    client(["Cliente"])
    gw["gateway"]
    subgraph services["Servicios"]
        identity["identity"]
        scheduling["scheduling"]
        clinical["clinicalrecord"]
        audit["audit"]
    end
    subgraph platform["vitacore-platform"]
        core["core y security<br/>(en uso)"]
        libs["messaging y crypto<br/>(sin usar aún)"]
    end

    client -->|"HTTP"| gw
    gw -.->|"rutas"| services
    core --> gw
    core --> services
    libs -.-> services
    scheduling & clinical & identity -.->|"auditoría"| audit
    identity -.->|"acceso"| scheduling & clinical & audit
    clinical -.->|"consulta la hora"| scheduling
    classDef pend stroke-dasharray: 5 5
    class libs pend
```

### Despliegue local

```mermaid
flowchart TB
    subgraph host["Equipo de desarrollo: docker compose up (puertos en 127.0.0.1)"]
        gw["gateway :8080"]
        svcs["identity, scheduling,<br/>clinicalrecord, audit<br/>(sin puertos publicados)"]
        pg[("postgres :5432<br/>5 bases")]
        kc["keycloak :8180"]
        kafka[["kafka :9094"]]
        sr["schema-registry :8085"]
        init["kafka-init y keycloak-realm<br/>(terminan al preparar)"]
        obs["perfil observability:<br/>otel-collector :4318, tempo,<br/>prometheus :9090, grafana :3000"]
    end

    svcs --> pg
    svcs --> kc
    gw --> kc
    kc --> pg
    sr --> kafka
    init --> kafka
    init --> kc
    svcs -.-> kafka
    svcs -.-> obs
```

El despliegue de producción es una propuesta: ver [uml.md](docs/arquitectura/uml.md#despliegue).

### Secuencia: arranque del entorno

```mermaid
sequenceDiagram
    autonumber
    participant C as Docker Compose
    participant DB as PostgreSQL
    participant K as Kafka
    participant KC as Keycloak
    participant S as Servicios

    C->>DB: crea bases y roles (solo con volumen vacío)
    C->>KC: une e importa el realm
    C->>K: arranca y crea los topics
    C->>S: arranca cuando la base, Keycloak, los topics y el registro están listos
    S->>DB: aplica migraciones (perfil local)
    S-->>C: readiness UP
```

### Secuencia: inicio de sesión y petición autenticada

```mermaid
sequenceDiagram
    autonumber
    actor U as Usuario
    participant KC as Keycloak
    participant S as gateway o servicio

    U->>KC: Authorization Code + PKCE (el personal, con segundo factor)
    KC-->>U: access token con perfil base y acr
    U->>S: petición con Bearer JWT
    S->>KC: JWKS (en caché)
    S->>S: valida token, segundo factor y perfil
    S-->>U: respuesta, o 401 / 403 problem+json
```

Las secuencias de [publicar y consumir eventos](https://github.com/efuentealbaCh/vitacore-platform#readme) están implementadas como librería. Las de negocio son diseño: [reservar](docs/arquitectura/uml.md#reservar-una-hora), [registrar una atención](docs/arquitectura/uml.md#registrar-una-atención-saga-atención--hora), [acceso denegado](docs/arquitectura/uml.md#acceso-denegado-a-una-ficha-ajena-con-auditoría) y [asignar un rol](docs/arquitectura/uml.md#asignar-un-rol-adicional-y-propagarlo).

### Datos: un dueño por servicio

```mermaid
flowchart LR
    identity["identity"] --> di[("identity<br/>usuarios, roles, pacientes,<br/>profesionales, sedes")]
    scheduling["scheduling"] --> ds[("scheduling<br/>mensajería y proyección<br/>de acceso")]
    clinical["clinicalrecord"] --> dc[("clinicalrecord<br/>mensajería y proyección<br/>de acceso")]
    audit["audit"] --> da[("audit<br/>eventos, puntos de control y<br/>proyección de acceso")]
```

Ningún servicio lee la base de otro. El diagrama entidad-relación de cada base está en el README de su repositorio.

### Estados de la hora (diseño, fase 2)

```mermaid
stateDiagram-v2
    [*] --> BOOKED : reservar
    BOOKED --> BOOKED : reprogramar
    BOOKED --> ARRIVED : llegada
    BOOKED --> CANCELLED : cancelar
    BOOKED --> NOSHOW : inasistencia
    ARRIVED --> FULFILLED : atención registrada
    BOOKED --> ENTERED_IN_ERROR : anular
    ARRIVED --> ENTERED_IN_ERROR : anular
```

## Ejecutar y probar

Requiere JDK 21, Git y Docker con Compose v2 (al menos 8 GB de RAM para Docker). Los demás repositorios se clonan como carpetas hermanas.

```bash
cp .env.example .env
docker compose up -d --wait --build
python infra/scripts/smoke.py
```

Con observabilidad: `docker compose --profile observability up -d --wait`. Cada repositorio se comprueba con `./gradlew check`, tras `./gradlew publishAll` en `vitacore-platform`. Más en [desarrollo y operación](docs/operations.md).

## Documentación

[Arquitectura](docs/ARQUITECTURA.md) · [Diagramas de diseño](docs/arquitectura/uml.md) · [Glosario](GLOSSARY.md) · [Reglas del producto](docs/domain.md) · [Estándares de código](CODING_STANDARDS.md) · [Guía de desarrollo](docs/development-guide.md) · [Pendientes](docs/pending.md)
