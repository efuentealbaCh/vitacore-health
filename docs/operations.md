# Desarrollo y operación

> Hoy el repositorio no tiene `build.gradle.kts`, Gradle Wrapper ni `docker-compose.yml`: se crean en la fase 1. Los comandos de abajo son los previstos en [ADR-0002](adr/0002-gradle-como-herramienta-de-build.md) y no se pueden ejecutar todavía. La configuración de ejemplo irá en un `.env.example` en la raíz (fase 1).

## Desarrollo local
- Requisitos: JDK 21, Docker con Docker Compose v2. Gradle no hace falta instalado: se usa `./gradlew`.
- Instalar dependencias: `./gradlew dependencies`. Arrancar todo el entorno: `docker compose up` (aplicación, PostgreSQL, Keycloak y observabilidad, según la idea del proyecto).
- Compilar: `./gradlew compileJava`.
- Pruebas unitarias: `./gradlew test`. No necesitan Docker.
- Todo (unitarias, integración con Testcontainers y cobertura JaCoCo ≥ 70 % en dominio y servicios): `./gradlew check`. Necesita Docker en ejecución; Testcontainers crea PostgreSQL y Keycloak efímeros.
- Una sola clase de prueba: `./gradlew test --tests <Clase>` (unitaria) o `./gradlew integrationTest --tests <Clase>IT` (integración).
- Los secretos (contraseñas de base de datos, cliente de Keycloak, claves de cifrado) se leen de variables de entorno; nunca van al repositorio.

## Publicación y recuperación
- Antes de desplegar: CI en verde en GitHub Actions (build, pruebas y análisis estático) y `./gradlew check` local en verde.
- Pendiente: ver [observaciones pendientes](pending.md) (destino de la demo, respaldos y restauración).
