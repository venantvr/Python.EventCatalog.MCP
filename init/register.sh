#!/usr/bin/env bash
set -e
R="-X registry.hosts=redpanda:8081"
until (exec 3<>/dev/tcp/redpanda/8081) 2>/dev/null; do sleep 1; done # waits until the registry listens

# FULL: a new version must be readable by the old code AND must read the old messages.
rpk registry compatibility-level set --global --level FULL $R
for schema in /init/schemas/*.avsc; do
  rpk registry schema create "$(basename "$schema" .avsc)" --schema "$schema" --type avro $R
done
