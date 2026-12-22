# syntax=docker/dockerfile:1.7
# Imagen de un servicio de VitaCore. Cada servicio vive en su repositorio y usa las librerías y el
# plugin de build de vitacore-platform, así que la construcción los publica antes (contexto «platform»).
#   contexto principal: ../vitacore-<servicio>      contexto adicional: platform=../vitacore-platform

FROM eclipse-temurin:21-jdk AS build
COPY --from=platform . /src/platform
COPY . /src/service
# Los checkouts de Windows traen CRLF, que rompe el shebang de gradlew.
RUN --mount=type=cache,target=/root/.gradle,sharing=locked <<'SH'
set -eu
cd /src/platform
rm -rf .gradle build */build build-logic/.gradle build-logic/build
sed -i 's/\r$//' gradlew
sh gradlew --no-daemon -q publishAll
cd /src/service
rm -rf .gradle build
sed -i 's/\r$//' gradlew
sh gradlew --no-daemon -q bootJar
mkdir /app
java -Djarmode=tools -jar build/libs/*.jar extract --layers --destination /app/layers --application-filename app.jar
SH

FROM eclipse-temurin:21-jre-alpine
# La etiqueta base puede ir atrasada respecto de los parches de Alpine.
RUN apk upgrade --no-cache && addgroup -S vitacore && adduser -S -G vitacore -u 10001 vitacore
WORKDIR /app
COPY --from=build /app/layers/dependencies/ ./
COPY --from=build /app/layers/spring-boot-loader/ ./
COPY --from=build /app/layers/snapshot-dependencies/ ./
COPY --from=build /app/layers/application/ ./
USER 10001
EXPOSE 8080 8081
ENTRYPOINT ["java", "-XX:MaxRAMPercentage=75", "-jar", "app.jar"]
