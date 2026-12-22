#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
echo "Applying schema & helpers to log-postgres..."
psqlla < db/init/01-schema.sql
psqlla < db/init/03-n8n-helpers.sql
$DK exec -i log-postgres sh -c 'sh /docker-entrypoint-initdb.d/02-grafana-role.sh'
echo "Schema and grafana_ro role applied cleanly."
