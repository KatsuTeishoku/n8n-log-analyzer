#!/bin/sh
set -e
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
  DO \$\$
  BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'grafana_ro') THEN
      CREATE ROLE grafana_ro LOGIN PASSWORD '${GRAFANA_DB_PASSWORD}';
    ELSE
      ALTER ROLE grafana_ro WITH PASSWORD '${GRAFANA_DB_PASSWORD}';
    END IF;
  END
  \$\$;
  REVOKE ALL ON SCHEMA public FROM grafana_ro;
  REVOKE ALL ON SCHEMA loganalyzer FROM grafana_ro;
  GRANT USAGE ON SCHEMA loganalyzer TO grafana_ro;
  GRANT SELECT ON
    loganalyzer.v_log_events,
    loganalyzer.v_error_groups,
    loganalyzer.v_incidents,
    loganalyzer.v_incident_outbox,
    loganalyzer.v_file_checkpoints,
    loganalyzer.v_kpi_summary
  TO grafana_ro;
EOSQL
