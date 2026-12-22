#!/bin/bash
# Topics de la fase 1 según docs/arquitectura/eventos.md#topics. Se puede ejecutar varias veces.
set -euo pipefail

BOOTSTRAP="${BOOTSTRAP:-kafka:9092}"
DAY_MS=86400000

topic() {
  local name="$1" partitions="$2"
  shift 2
  local configs=()
  for config in "$@"; do configs+=(--config "$config"); done
  /opt/kafka/bin/kafka-topics.sh --bootstrap-server "$BOOTSTRAP" --create --if-not-exists \
    --topic "$name" --partitions "$partitions" --replication-factor 1 "${configs[@]}"
  # Cada .dlt tiene las mismas particiones que su topic y 30 días de retención.
  /opt/kafka/bin/kafka-topics.sh --bootstrap-server "$BOOTSTRAP" --create --if-not-exists \
    --topic "$name.dlt" --partitions "$partitions" --replication-factor 1 \
    --config cleanup.policy=delete --config "retention.ms=$((30 * DAY_MS))"
}

topic vitacore.identity.access.v1 1 cleanup.policy=compact min.compaction.lag.ms=3600000
topic vitacore.audit.access-event.v1 6 cleanup.policy=delete "retention.ms=$((30 * DAY_MS))"
topic vitacore.audit.source-checkpoint.v1 1 cleanup.policy=delete "retention.ms=$((90 * DAY_MS))"
