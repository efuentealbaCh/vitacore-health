---
name: verify-vitacore-health
description: Verifica cambios en VitaCore con datos aislados, las comprobaciones existentes afectadas y los flujos de usuario relevantes.
---

# Verificar VitaCore

Úsala tras cambiar VitaCore o cuando pidan verificarlo. Lee [el mapa de cobertura](coverage.md), elige las rutas afectadas e informa qué se ejercitó y qué no.

> Hasta la fase 1 no existen `build.gradle.kts`, `./gradlew` ni `docker-compose.yml`. Si faltan, informa cada ruta como NO VERIFICADO con ese motivo; no los crees para verificar.

## Identificar el objetivo
Desde la raíz, registra `pwd`, `git rev-parse HEAD` y `git status --short`, y las versiones de `java -version`, `./gradlew --version`, `docker version` y `docker compose version` según la ruta elegida. Si faltan dependencias, ejecuta `./gradlew dependencies`. Las pruebas unitarias no usan servicios externos; las de integración (`*IT.java`) levantan PostgreSQL y Keycloak efímeros con Testcontainers, y el entorno completo se levanta con `docker compose up`. Usa siempre datos ficticios, nunca datos reales de pacientes. Antes de ejecutar algo que escribe datos, confirma que el entorno (servicios, puertos, volúmenes, `.env` y revisión) pertenece a este checkout y está aislado de otras personas y de producción. Una URL que responde no lo demuestra. Si no puedes confirmarlo, deja esa ruta como NO VERIFICADO.

## Ejecutar comprobaciones
Ejecuta las comprobaciones más pequeñas que cubran el cambio: `./gradlew test`, `./gradlew compileJava` y el archivo del mapa que corresponda. Si el cambio toca persistencia, migraciones Flyway, seguridad, auditoría o FHIR, ejecuta también `./gradlew check` (integración y umbral de cobertura del 70 % en dominio y servicios).
Para un cambio en autorización o en la ficha clínica, comprueba también el caso denegado (un usuario sin permiso no ve una ficha ajena) y que el intento queda en la auditoría, y revisa que ningún log de la ejecución contenga datos de salud ni identificadores de pacientes.
Para un cambio en el entorno local, levanta `docker compose up` con un nombre de proyecto propio (`-p`), comprueba la salud con Actuator y cierra con `docker compose -p <nombre> down` sin borrar volúmenes ajenos.

## Evidencia y limpieza
Guarda comandos, resultados, revisión y destino fuera del repositorio. Informa VERIFICADO, NO VERIFICADO o INCONCLUSO por cada ruta elegida. Cierra solo lo que arrancaste y conserva la evidencia.
