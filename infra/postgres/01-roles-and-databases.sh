#!/bin/bash
# Roles y bases del clúster (docs/arquitectura/modelo-datos.md, «Clúster: roles y bases»).
# PostgreSQL solo lo ejecuta al inicializar un volumen vacío. Las contraseñas vienen del entorno.
set -euo pipefail

sql() { psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres "$@"; }

create_role() {
  local role="$1" variable="${1^^}_DB_PASSWORD"
  # El SQL va por stdin porque psql no sustituye variables con -c; así la contraseña queda citada.
  echo "CREATE ROLE :\"role\" LOGIN PASSWORD :'password';" |
    sql -v role="$role" -v password="${!variable:?falta $variable}"
}

for role in identity_migrator identity_app identity_rekey \
  scheduling_migrator scheduling_app \
  clinicalrecord_migrator clinicalrecord_app clinicalrecord_rekey clinicalrecord_retention \
  audit_migrator audit_app keycloak; do
  create_role "$role"
done

for database in identity scheduling clinicalrecord audit; do
  sql -c "CREATE DATABASE $database OWNER ${database}_migrator"
done
sql -c "CREATE DATABASE keycloak OWNER keycloak"

# Nadie se conecta a una base que no es la suya.
sql <<'SQL'
REVOKE ALL ON DATABASE identity, scheduling, clinicalrecord, audit, keycloak FROM PUBLIC;
GRANT CONNECT ON DATABASE identity       TO identity_app, identity_rekey;
GRANT CONNECT ON DATABASE scheduling     TO scheduling_app;
GRANT CONNECT ON DATABASE clinicalrecord TO clinicalrecord_app, clinicalrecord_rekey, clinicalrecord_retention;
GRANT CONNECT ON DATABASE audit          TO audit_app;
SQL
