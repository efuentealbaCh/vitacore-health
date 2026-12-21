# Equipo de chats de VitaCore

Cómo dejar en cualquier equipo los repositorios y los chats de T3 Code, todos dentro del proyecto `vitacore-health`.

## En un equipo nuevo (persona)

1. Instala JDK 21, Git, Docker Desktop, T3 Code y `gh`, y ejecuta `gh auth login`.
2. Clona el repositorio principal en tu carpeta de repositorios: `gh repo clone efuentealbaCh/vitacore-health`.
3. Agrega esa carpeta como proyecto en T3 Code y abre un chat.
4. Escribe: **«Lee `docs/equipo-chats.md` y crea el equipo de chats».**

Ese chat queda como **coordinación**.

## Antes de cambiar de equipo

El historial de los chats queda en cada equipo: los chats nuevos solo saben lo que está en los repositorios. Antes de cambiar:

- Haz commit y push de la rama de trabajo en cada repositorio.
- Actualiza [el estado de la fase](tareas/fase-1.md) y [los pendientes](pending.md), y súbelos.

## Instrucciones para el agente de coordinación

1. **Repositorios.** En la carpeta que contiene a `vitacore-health`, clona los que falten, como carpetas hermanas y con su mismo nombre, desde `efuentealbaCh/`: `vitacore-platform`, `vitacore-gateway`, `vitacore-identity`, `vitacore-scheduling`, `vitacore-clinicalrecord` y `vitacore-audit`. En los que ya existan, no cambies de rama ni toques cambios sin confirmar; informa si están atrasados respecto del remoto.
2. **Plataforma.** En `vitacore-platform`, ejecuta `publishAll` con el wrapper. Sin esto los servicios no compilan.
3. **Chats.** Lista los chats del proyecto actual. Crea solo los de la tabla que no existan, con el mismo título, en este proyecto, sin worktree. El mensaje inicial es la [plantilla](#mensaje-inicial) con los datos de su fila.
4. **Comprobación.** Espera las respuestas, revisa que cada una coincida con su fila y entrega al usuario los enlaces, los bloqueos y el siguiente paso según [el estado de la fase](tareas/fase-1.md).

| Título | Repositorio | Responsabilidad | Tareas de la fase 1 | Lee además |
| --- | --- | --- | --- | --- |
| VitaCore · platform | `vitacore-platform` | Librerías técnicas (sin tipos de dominio) y configuración de build | F1-03, F1-07, F1-08 (sin `GET /me`), F1-10, F1-11 (`.avsc` y compatibilidad) y la parte de librería de F1-12, F1-14 y F1-16 | `eventos.md`, `documentacion-codigo.md` |
| VitaCore · identity | `vitacore-identity` | Usuarios, perfiles, roles, pacientes, profesionales, sedes y especialidades | F1-05, F1-08 (`GET /me`), F1-11 (AsyncAPI), F1-13, F1-16 | `modelo-datos.md`, `permisos.md` |
| VitaCore · scheduling | `vitacore-scheduling` | Disponibilidad y horas; en la fase 1 solo consume la proyección de acceso | F1-05, F1-11 (AsyncAPI), F1-14, F1-16 | `modelo-datos.md` |
| VitaCore · clinicalrecord | `vitacore-clinicalrecord` | Ficha clínica y relación tratante; en la fase 1 solo consume la proyección de acceso | F1-05, F1-11 (AsyncAPI), F1-14, F1-16 | `modelo-datos.md`, `datos-sensibles.md` |
| VitaCore · audit | `vitacore-audit` | Auditoría consolidada, integridad y conciliación | F1-05, F1-11 (AsyncAPI), F1-12 (servicio), F1-14, F1-16 | `modelo-datos.md`, ADR-0012 |
| VitaCore · gateway | `vitacore-gateway` | Entrada única: rutas, JWT, cabeceras, FHIR estático y Swagger UI local; sin base de datos | F1-15, F1-16 (`contracts/fhir/`) | ADR-0013 |

El chat de coordinación lleva lo que no es de un solo repositorio: documentación, F1-04 (realm), F1-06 (Compose), F1-09 (CI), F1-17 a F1-22 y el estado de la fase.

## Mensaje inicial

```text
Eres el responsable de <repositorio>, carpeta hermana ../<repositorio>. Esta sesión arranca en vitacore-health (documentación).

Responsabilidad: <responsabilidad>.
Tus tareas de la fase 1: <tareas>. Los criterios y dependencias están en docs/arquitectura/fase-1-plan.md.

Reglas: escribe solo en <repositorio>. Lo que sea de la plataforma se pide al chat de platform (si eres ese chat, las librerías son solo tuyas). No edites la documentación ni cambies de rama en vitacore-health, que comparten todos los chats: propone esos cambios al usuario. Nunca accedas a la base de otro servicio. Trabaja en una rama propia; sin commit ni push salvo que se pida. Las migraciones las aprueba el usuario antes de usarse. Comprobación: check con el wrapper; si cambias la plataforma, publishAll y check en los servicios que la usan.

Ahora: lee AGENTS.md, docs/tareas/fase-1.md, docs/pending.md, docs/arquitectura/servicios.md y <lee además>; revisa las ramas y el historial de tu repositorio. Responde en español, en menos de 15 líneas, qué te corresponde, qué está hecho, qué te bloquea y por dónde seguirías. No modifiques nada; espera instrucciones.
```
