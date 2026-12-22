-- Project 9: n8n Log Analyzer — PostgreSQL 16 Schema (v1.0.0)
CREATE SCHEMA IF NOT EXISTS loganalyzer;

-- 1. Runtime configuration (n8n blocks $env inside workflows)
CREATE TABLE IF NOT EXISTS loganalyzer.analyzer_config (
  key        TEXT PRIMARY KEY,
  value      TEXT NOT NULL DEFAULT '',
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Seed safe defaults (overwritten by scripts/apply-config.sh)
INSERT INTO loganalyzer.analyzer_config (key, value) VALUES
  ('llm_mode',            'mock'),
  ('ollama_url',          'http://host.docker.internal:11434'),
  ('ollama_model',        'llama3.2:3b'),
  ('gemini_api_key',      ''),
  ('incident_mode',       'mock'),
  ('mock_hub_url',        'http://log-mock-hub:8099'),
  ('file_source_url',     'http://log-mock-hub:8099'),
  ('github_repo',         ''),
  ('github_token',        ''),
  ('slack_webhook',       ''),
  ('telegram_token',      ''),
  ('telegram_chat_id',    ''),
  ('dedupe_window_min',   '15'),
  ('burst_cap',           '10'),
  ('escalate_threshold',  '5'),
  ('log_api_key',         '')
ON CONFLICT (key) DO NOTHING;

CREATE OR REPLACE FUNCTION loganalyzer.cfg(p_key TEXT, p_default TEXT DEFAULT '')
RETURNS TEXT LANGUAGE sql STABLE AS $$
  SELECT COALESCE((SELECT value FROM loganalyzer.analyzer_config WHERE key = p_key), p_default);
$$;

-- 2. Raw & parsed log events (already PII-redacted before insert)
CREATE TABLE IF NOT EXISTS loganalyzer.log_events (
  id                 BIGSERIAL PRIMARY KEY,
  event_ts           TIMESTAMPTZ NOT NULL DEFAULT now(),
  ingested_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  source             TEXT NOT NULL DEFAULT 'webhook',
  service            TEXT NOT NULL DEFAULT 'unknown',
  log_format         TEXT NOT NULL DEFAULT 'unknown'
                     CHECK (log_format IN ('nginx','caddy','json_app','stacktrace','syslog','unknown')),
  level              TEXT NOT NULL DEFAULT 'INFO',
  status_code        INT,
  message            TEXT NOT NULL,
  normalized_message TEXT NOT NULL,
  fingerprint        TEXT NOT NULL,
  redacted           BOOLEAN NOT NULL DEFAULT false,
  redaction_count    INT NOT NULL DEFAULT 0,
  raw_line           TEXT NOT NULL,
  batch_id           TEXT
);

CREATE INDEX IF NOT EXISTS idx_log_events_ingested_at ON loganalyzer.log_events (ingested_at DESC);
CREATE INDEX IF NOT EXISTS idx_log_events_fingerprint ON loganalyzer.log_events (fingerprint);
CREATE INDEX IF NOT EXISTS idx_log_events_service_level ON loganalyzer.log_events (service, level);

-- 3. Grouped recurring error fingerprints
CREATE TABLE IF NOT EXISTS loganalyzer.error_groups (
  fingerprint        TEXT PRIMARY KEY,
  service            TEXT NOT NULL,
  log_format         TEXT NOT NULL,
  severity           TEXT NOT NULL DEFAULT 'ERROR',
  sample_message     TEXT NOT NULL,
  normalized_message TEXT NOT NULL,
  occurrence_count   INT NOT NULL DEFAULT 1,
  first_seen         TIMESTAMPTZ NOT NULL DEFAULT now(),
  last_seen          TIMESTAMPTZ NOT NULL DEFAULT now(),
  incident_id        BIGINT,
  last_alerted_at    TIMESTAMPTZ,
  escalated          BOOLEAN NOT NULL DEFAULT false,
  suppressed_count   INT NOT NULL DEFAULT 0,
  needs_summary      BOOLEAN NOT NULL DEFAULT false,
  summary_reason     TEXT
);

CREATE INDEX IF NOT EXISTS idx_error_groups_last_seen ON loganalyzer.error_groups (last_seen DESC);
CREATE INDEX IF NOT EXISTS idx_error_groups_needs_summary ON loganalyzer.error_groups (needs_summary) WHERE needs_summary = true;

-- 4. Opened incidents with AI root-cause summary
CREATE TABLE IF NOT EXISTS loganalyzer.incidents (
  id                 BIGSERIAL PRIMARY KEY,
  fingerprint        TEXT NOT NULL REFERENCES loganalyzer.error_groups(fingerprint) ON DELETE CASCADE,
  title              TEXT NOT NULL,
  service            TEXT NOT NULL,
  severity           TEXT NOT NULL,
  status             TEXT NOT NULL DEFAULT 'open'
                     CHECK (status IN ('open','escalated','acknowledged','resolved')),
  occurrence_count   INT NOT NULL DEFAULT 1,
  ai_summary         TEXT,
  ai_root_cause      TEXT,
  ai_suggested_fix   TEXT,
  ai_confidence      NUMERIC(4,2),
  llm_provider       TEXT NOT NULL DEFAULT 'mock',
  llm_latency_ms     INT NOT NULL DEFAULT 0,
  ai_json_valid      BOOLEAN NOT NULL DEFAULT true,
  external_issue_ref TEXT,
  created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_incidents_created_at ON loganalyzer.incidents (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_incidents_fingerprint ON loganalyzer.incidents (fingerprint);

-- 5. Per-channel delivery outbox (UNIQUE ensures zero duplicate sends per incident/channel)
CREATE TABLE IF NOT EXISTS loganalyzer.incident_outbox (
  id            BIGSERIAL PRIMARY KEY,
  incident_id   BIGINT NOT NULL REFERENCES loganalyzer.incidents(id) ON DELETE CASCADE,
  channel       TEXT NOT NULL CHECK (channel IN ('github','slack','telegram')),
  payload       JSONB NOT NULL,
  status        TEXT NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending','delivered','failed','held')),
  tries         INT NOT NULL DEFAULT 0,
  next_retry_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  last_error    TEXT,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  delivered_at  TIMESTAMPTZ,
  UNIQUE (incident_id, channel)
);

CREATE INDEX IF NOT EXISTS idx_outbox_pending ON loganalyzer.incident_outbox (status, next_retry_at)
  WHERE status IN ('pending','held');

-- 6. Incremental file scanner checkpoints
CREATE TABLE IF NOT EXISTS loganalyzer.file_checkpoints (
  file_path   TEXT PRIMARY KEY,
  byte_offset BIGINT NOT NULL DEFAULT 0,
  last_inode  BIGINT NOT NULL DEFAULT 0,
  lines_read  BIGINT NOT NULL DEFAULT 0,
  updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Atomic ingestion + grouping + dedupe/burst-cap/escalation decision
CREATE OR REPLACE FUNCTION loganalyzer.ingest_log_event(
  p_event_ts           TIMESTAMPTZ,
  p_source             TEXT,
  p_service            TEXT,
  p_log_format         TEXT,
  p_level              TEXT,
  p_status_code        INT,
  p_message            TEXT,
  p_normalized_message TEXT,
  p_fingerprint        TEXT,
  p_redacted           BOOLEAN,
  p_redaction_count    INT,
  p_raw_line           TEXT,
  p_batch_id           TEXT DEFAULT NULL
)
RETURNS TABLE (
  event_id         BIGINT,
  is_error         BOOLEAN,
  action           TEXT,
  occurrence_count INT,
  incident_id      BIGINT
)
LANGUAGE plpgsql AS $$
DECLARE
  v_event_id       BIGINT;
  v_is_error       BOOLEAN;
  v_dedupe_min     INT := GREATEST(1, COALESCE(NULLIF(loganalyzer.cfg('dedupe_window_min', '15'), '')::INT, 15));
  v_burst_cap      INT := GREATEST(1, COALESCE(NULLIF(loganalyzer.cfg('burst_cap', '10'), '')::INT, 10));
  v_escalate_thr   INT := GREATEST(2, COALESCE(NULLIF(loganalyzer.cfg('escalate_threshold', '5'), '')::INT, 5));
  v_grp            loganalyzer.error_groups%ROWTYPE;
  v_recent_inc     INT;
  v_action         TEXT := 'ignored';
  v_sev            TEXT;
BEGIN
  INSERT INTO loganalyzer.log_events (
    event_ts, source, service, log_format, level, status_code,
    message, normalized_message, fingerprint, redacted, redaction_count, raw_line, batch_id
  ) VALUES (
    COALESCE(p_event_ts, now()),
    COALESCE(NULLIF(p_source, ''), 'webhook'),
    COALESCE(NULLIF(p_service, ''), 'unknown'),
    CASE WHEN p_log_format IN ('nginx','caddy','json_app','stacktrace','syslog','unknown') THEN p_log_format ELSE 'unknown' END,
    UPPER(COALESCE(NULLIF(p_level, ''), 'INFO')),
    p_status_code,
    COALESCE(p_message, ''),
    COALESCE(p_normalized_message, ''),
    COALESCE(p_fingerprint, ''),
    COALESCE(p_redacted, false),
    COALESCE(p_redaction_count, 0),
    COALESCE(p_raw_line, ''),
    p_batch_id
  ) RETURNING id INTO v_event_id;

  v_sev := UPPER(COALESCE(NULLIF(p_level, ''), 'INFO'));
  v_is_error := (v_sev IN ('ERROR','CRITICAL','FATAL')) OR (p_status_code IS NOT NULL AND p_status_code >= 500);

  IF NOT v_is_error THEN
    RETURN QUERY SELECT v_event_id, false, 'ignored'::TEXT, 0, NULL::BIGINT;
    RETURN;
  END IF;

  IF v_sev NOT IN ('CRITICAL','FATAL') THEN
    v_sev := CASE WHEN p_status_code IS NOT NULL AND p_status_code >= 502 THEN 'CRITICAL' ELSE 'ERROR' END;
  END IF;

  INSERT INTO loganalyzer.error_groups (
    fingerprint, service, log_format, severity, sample_message, normalized_message,
    occurrence_count, first_seen, last_seen
  ) VALUES (
    p_fingerprint,
    COALESCE(NULLIF(p_service, ''), 'unknown'),
    CASE WHEN p_log_format IN ('nginx','caddy','json_app','stacktrace','syslog','unknown') THEN p_log_format ELSE 'unknown' END,
    v_sev,
    LEFT(COALESCE(p_message, ''), 500),
    LEFT(COALESCE(p_normalized_message, ''), 500),
    1, now(), now()
  )
  ON CONFLICT (fingerprint) DO UPDATE SET
    occurrence_count = loganalyzer.error_groups.occurrence_count + 1,
    last_seen        = now(),
    severity         = CASE
                         WHEN EXCLUDED.severity IN ('CRITICAL','FATAL') THEN EXCLUDED.severity
                         ELSE loganalyzer.error_groups.severity
                       END
  RETURNING * INTO v_grp;

  -- Decide whether to open a new incident, escalate, dedupe, or burst-cap
  IF v_grp.incident_id IS NULL AND v_grp.last_alerted_at IS NULL THEN
    SELECT COUNT(*) INTO v_recent_inc
    FROM loganalyzer.incidents
    WHERE created_at >= now() - make_interval(mins => v_dedupe_min);

    IF v_recent_inc >= v_burst_cap THEN
      v_action := 'burst_capped';
      UPDATE loganalyzer.error_groups
      SET suppressed_count = suppressed_count + 1,
          needs_summary = true,
          summary_reason = 'burst_capped'
      WHERE fingerprint = p_fingerprint;
    ELSE
      v_action := 'open_incident';
      UPDATE loganalyzer.error_groups
      SET last_alerted_at = now(),
          needs_summary = true,
          summary_reason = 'new_group'
      WHERE fingerprint = p_fingerprint;
    END IF;
  ELSIF v_grp.occurrence_count >= v_escalate_thr AND NOT v_grp.escalated THEN
    v_action := 'escalate';
    UPDATE loganalyzer.error_groups
    SET escalated = true,
        severity = 'CRITICAL',
        last_alerted_at = now(),
        needs_summary = true,
        summary_reason = 'escalated'
    WHERE fingerprint = p_fingerprint;
  ELSIF v_grp.last_alerted_at IS NOT NULL AND v_grp.last_alerted_at < now() - make_interval(mins => v_dedupe_min) THEN
    v_action := 'open_incident';
    UPDATE loganalyzer.error_groups
    SET last_alerted_at = now(),
        needs_summary = true,
        summary_reason = 'reoccurred'
    WHERE fingerprint = p_fingerprint;
  ELSE
    v_action := 'deduped';
    UPDATE loganalyzer.error_groups
    SET suppressed_count = suppressed_count + 1
    WHERE fingerprint = p_fingerprint;
  END IF;

  RETURN QUERY SELECT v_event_id, true, v_action, v_grp.occurrence_count, v_grp.incident_id;
END;
$$;

-- Record AI-summarized incident & enqueue per-channel outbox rows atomically
CREATE OR REPLACE FUNCTION loganalyzer.record_incident(
  p_fingerprint      TEXT,
  p_title            TEXT,
  p_service          TEXT,
  p_severity         TEXT,
  p_occurrence_count INT,
  p_ai_summary       TEXT,
  p_ai_root_cause    TEXT,
  p_ai_suggested_fix TEXT,
  p_ai_confidence    NUMERIC,
  p_llm_provider     TEXT,
  p_llm_latency_ms   INT,
  p_ai_json_valid    BOOLEAN,
  p_is_escalation    BOOLEAN DEFAULT false
)
RETURNS BIGINT
LANGUAGE plpgsql AS $$
DECLARE
  v_inc_id  BIGINT;
  v_payload JSONB;
BEGIN
  SELECT incident_id INTO v_inc_id
  FROM loganalyzer.error_groups
  WHERE fingerprint = p_fingerprint;

  IF v_inc_id IS NOT NULL AND p_is_escalation THEN
    UPDATE loganalyzer.incidents
    SET severity         = 'CRITICAL',
        status           = 'escalated',
        occurrence_count = p_occurrence_count,
        ai_summary       = p_ai_summary,
        ai_root_cause    = p_ai_root_cause,
        ai_suggested_fix = p_ai_suggested_fix,
        ai_confidence    = p_ai_confidence,
        llm_provider     = p_llm_provider,
        llm_latency_ms   = p_llm_latency_ms,
        ai_json_valid    = p_ai_json_valid,
        updated_at       = now()
    WHERE id = v_inc_id;

    UPDATE loganalyzer.error_groups
    SET needs_summary = false,
        summary_reason = NULL
    WHERE fingerprint = p_fingerprint;
  ELSIF v_inc_id IS NULL THEN
    INSERT INTO loganalyzer.incidents (
      fingerprint, title, service, severity, status, occurrence_count,
      ai_summary, ai_root_cause, ai_suggested_fix, ai_confidence,
      llm_provider, llm_latency_ms, ai_json_valid
    ) VALUES (
      p_fingerprint, p_title, p_service, p_severity,
      CASE WHEN p_is_escalation THEN 'escalated' ELSE 'open' END,
      p_occurrence_count, p_ai_summary, p_ai_root_cause, p_ai_suggested_fix,
      p_ai_confidence, p_llm_provider, p_llm_latency_ms, p_ai_json_valid
    ) RETURNING id INTO v_inc_id;

    UPDATE loganalyzer.error_groups
    SET incident_id = v_inc_id,
        needs_summary = false,
        summary_reason = NULL
    WHERE fingerprint = p_fingerprint;
  ELSE
    UPDATE loganalyzer.error_groups
    SET needs_summary = false,
        summary_reason = NULL
    WHERE fingerprint = p_fingerprint;
  END IF;

  v_payload := jsonb_build_object(
    'incident_id',      v_inc_id,
    'fingerprint',      p_fingerprint,
    'title',            p_title,
    'service',          p_service,
    'severity',         p_severity,
    'occurrence_count', p_occurrence_count,
    'ai_summary',       p_ai_summary,
    'ai_root_cause',    p_ai_root_cause,
    'ai_suggested_fix', p_ai_suggested_fix,
    'ai_confidence',    p_ai_confidence,
    'llm_provider',     p_llm_provider
  );

  INSERT INTO loganalyzer.incident_outbox (incident_id, channel, payload, status)
  VALUES
    (v_inc_id, 'github',   v_payload, 'pending'),
    (v_inc_id, 'slack',    v_payload, 'pending'),
    (v_inc_id, 'telegram', v_payload, 'pending')
  ON CONFLICT (incident_id, channel) DO NOTHING;

  RETURN v_inc_id;
END;
$$;

-- Update outbox delivery status with exponential backoff
CREATE OR REPLACE FUNCTION loganalyzer.mark_outbox_result(
  p_id      BIGINT,
  p_ok      BOOLEAN,
  p_err     TEXT DEFAULT NULL,
  p_ext_ref TEXT DEFAULT NULL
)
RETURNS VOID
LANGUAGE plpgsql AS $$
DECLARE
  v_row loganalyzer.incident_outbox%ROWTYPE;
BEGIN
  SELECT * INTO v_row FROM loganalyzer.incident_outbox WHERE id = p_id FOR UPDATE;
  IF NOT FOUND THEN RETURN; END IF;

  IF p_ok THEN
    UPDATE loganalyzer.incident_outbox
    SET status = 'delivered',
        tries = tries + 1,
        last_error = NULL,
        delivered_at = now()
    WHERE id = p_id;

    IF v_row.channel = 'github' AND p_ext_ref IS NOT NULL AND p_ext_ref <> '' THEN
      UPDATE loganalyzer.incidents
      SET external_issue_ref = p_ext_ref, updated_at = now()
      WHERE id = v_row.incident_id;
    END IF;
  ELSE
    UPDATE loganalyzer.incident_outbox
    SET tries = tries + 1,
        last_error = LEFT(COALESCE(p_err, 'delivery error'), 400),
        status = CASE WHEN tries + 1 >= 40 THEN 'failed' ELSE 'pending' END,
        next_retry_at = now() + make_interval(secs => LEAST(300, 15 * POWER(2, LEAST(tries, 4))::INT))
    WHERE id = p_id;
  END IF;
END;
$$;

-- Read-only views for Grafana (never exposes analyzer_config)
CREATE OR REPLACE VIEW loganalyzer.v_log_events AS
  SELECT id, event_ts, ingested_at, source, service, log_format, level, status_code,
         message, normalized_message, fingerprint, redacted, redaction_count, batch_id
  FROM loganalyzer.log_events;

CREATE OR REPLACE VIEW loganalyzer.v_error_groups AS
  SELECT fingerprint, service, log_format, severity, sample_message, normalized_message,
         occurrence_count, first_seen, last_seen, incident_id, last_alerted_at,
         escalated, suppressed_count
  FROM loganalyzer.error_groups;

CREATE OR REPLACE VIEW loganalyzer.v_incidents AS
  SELECT id, fingerprint, title, service, severity, status, occurrence_count,
         ai_summary, ai_root_cause, ai_suggested_fix, ai_confidence,
         llm_provider, llm_latency_ms, ai_json_valid, external_issue_ref,
         created_at, updated_at
  FROM loganalyzer.incidents;

CREATE OR REPLACE VIEW loganalyzer.v_incident_outbox AS
  SELECT id, incident_id, channel, status, tries, next_retry_at, last_error, created_at, delivered_at
  FROM loganalyzer.incident_outbox;

CREATE OR REPLACE VIEW loganalyzer.v_file_checkpoints AS
  SELECT file_path, byte_offset, last_inode, lines_read, updated_at
  FROM loganalyzer.file_checkpoints;

CREATE OR REPLACE VIEW loganalyzer.v_kpi_summary AS
  SELECT
    (SELECT COUNT(*) FROM loganalyzer.log_events) AS total_logs,
    (SELECT COUNT(*) FROM loganalyzer.log_events WHERE level IN ('ERROR','CRITICAL','FATAL') OR status_code >= 500) AS total_errors,
    (SELECT COUNT(*) FROM loganalyzer.error_groups) AS active_groups,
    (SELECT COUNT(*) FROM loganalyzer.incidents WHERE status IN ('open','escalated')) AS open_incidents,
    (SELECT COUNT(*) FROM loganalyzer.log_events WHERE redacted = true) AS redacted_events,
    (SELECT COALESCE(ROUND(AVG(llm_latency_ms))::INT, 0) FROM loganalyzer.incidents) AS avg_ai_latency_ms,
    (SELECT COUNT(*) FROM loganalyzer.incident_outbox WHERE status = 'pending') AS pending_outbox,
    (SELECT COUNT(*) FROM loganalyzer.incident_outbox WHERE status = 'delivered') AS delivered_outbox;
