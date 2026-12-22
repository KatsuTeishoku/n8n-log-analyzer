-- Project 9: Base64-JSONB helpers for n8n Postgres nodes (avoids queryReplacement comma-splitting)

CREATE OR REPLACE FUNCTION loganalyzer.b64_to_jsonb(p_b64 TEXT)
RETURNS JSONB LANGUAGE sql IMMUTABLE AS $$
  SELECT convert_from(decode(p_b64, 'base64'), 'UTF8')::jsonb;
$$;

-- Ingest a batch of parsed & PII-redacted log items in a single round-trip
CREATE OR REPLACE FUNCTION loganalyzer.ingest_batch_b64(p_b64 TEXT)
RETURNS JSONB LANGUAGE plpgsql AS $$
DECLARE
  v_doc        JSONB := loganalyzer.b64_to_jsonb(p_b64);
  v_items      JSONB := COALESCE(v_doc->'items', '[]'::jsonb);
  v_batch_id   TEXT  := v_doc->>'batch_id';
  v_it         JSONB;
  v_rec        RECORD;
  v_total      INT := 0;
  v_errors     INT := 0;
  v_redacted   INT := 0;
  v_opened     INT := 0;
  v_escalated  INT := 0;
  v_deduped    INT := 0;
  v_capped     INT := 0;
  v_trigger_fps TEXT[] := ARRAY[]::TEXT[];
  v_t0         TIMESTAMPTZ := clock_timestamp();
BEGIN
  FOR v_it IN SELECT * FROM jsonb_array_elements(v_items) LOOP
    v_total := v_total + 1;
    IF COALESCE((v_it->>'redacted')::BOOLEAN, false) THEN
      v_redacted := v_redacted + 1;
    END IF;

    SELECT * INTO v_rec FROM loganalyzer.ingest_log_event(
      NULLIF(v_it->>'event_ts', '')::TIMESTAMPTZ,
      v_it->>'source',
      v_it->>'service',
      v_it->>'log_format',
      v_it->>'level',
      NULLIF(v_it->>'status_code', '')::INT,
      v_it->>'message',
      v_it->>'normalized_message',
      v_it->>'fingerprint',
      COALESCE((v_it->>'redacted')::BOOLEAN, false),
      COALESCE((v_it->>'redaction_count')::INT, 0),
      v_it->>'raw_line',
      v_batch_id
    );

    IF v_rec.is_error THEN
      v_errors := v_errors + 1;
      IF v_rec.action = 'open_incident' THEN
        v_opened := v_opened + 1;
        v_trigger_fps := array_append(v_trigger_fps, v_it->>'fingerprint');
      ELSIF v_rec.action = 'escalate' THEN
        v_escalated := v_escalated + 1;
        v_trigger_fps := array_append(v_trigger_fps, v_it->>'fingerprint');
      ELSIF v_rec.action = 'deduped' THEN
        v_deduped := v_deduped + 1;
      ELSIF v_rec.action = 'burst_capped' THEN
        v_capped := v_capped + 1;
      END IF;
    END IF;
  END LOOP;

  RETURN jsonb_build_object(
    'ok', true,
    'batch_id', v_batch_id,
    'ingested', v_total,
    'errors', v_errors,
    'redacted_events', v_redacted,
    'opened', v_opened,
    'escalated', v_escalated,
    'deduped', v_deduped,
    'burst_capped', v_capped,
    'trigger_fingerprints', to_jsonb(ARRAY(SELECT DISTINCT unnest(v_trigger_fps))),
    'db_ms', ROUND(EXTRACT(EPOCH FROM (clock_timestamp() - v_t0)) * 1000, 2)
  );
END;
$$;

-- Return error groups awaiting AI summarization + LLM config
CREATE OR REPLACE FUNCTION loganalyzer.claim_pending_groups(p_limit INT DEFAULT 10)
RETURNS TABLE (
  fingerprint        TEXT,
  service            TEXT,
  log_format         TEXT,
  severity           TEXT,
  sample_message     TEXT,
  normalized_message TEXT,
  occurrence_count   INT,
  summary_reason     TEXT,
  sample_lines       JSONB,
  llm_mode           TEXT,
  ollama_url         TEXT,
  ollama_model       TEXT,
  gemini_api_key     TEXT,
  mock_hub_url       TEXT
)
LANGUAGE sql AS $$
  SELECT
    g.fingerprint,
    g.service,
    g.log_format,
    g.severity,
    g.sample_message,
    g.normalized_message,
    g.occurrence_count,
    COALESCE(g.summary_reason, 'new_group'),
    COALESCE((
      SELECT jsonb_agg(sub.message)
      FROM (
        SELECT e.message FROM loganalyzer.log_events e
        WHERE e.fingerprint = g.fingerprint
        ORDER BY e.id DESC LIMIT 3
      ) sub
    ), '[]'::jsonb) AS sample_lines,
    loganalyzer.cfg('llm_mode', 'mock'),
    loganalyzer.cfg('ollama_url', 'http://host.docker.internal:11434'),
    loganalyzer.cfg('ollama_model', 'llama3.2:3b'),
    loganalyzer.cfg('gemini_api_key', ''),
    loganalyzer.cfg('mock_hub_url', 'http://log-mock-hub:8099')
  FROM loganalyzer.error_groups g
  WHERE g.needs_summary = true
    AND COALESCE(g.summary_reason, '') <> 'burst_capped'
  ORDER BY g.last_seen ASC
  LIMIT p_limit;
$$;

-- Resolve channel delivery target URL & headers from analyzer_config
CREATE OR REPLACE FUNCTION loganalyzer.resolve_channel_target(p_channel TEXT)
RETURNS JSONB LANGUAGE sql STABLE AS $$
  SELECT CASE
    WHEN loganalyzer.cfg('incident_mode', 'mock') = 'live' AND p_channel = 'github' AND loganalyzer.cfg('github_repo', '') <> '' THEN
      jsonb_build_object(
        'url', 'https://api.github.com/repos/' || loganalyzer.cfg('github_repo', '') || '/issues',
        'auth_header', 'Bearer ' || loganalyzer.cfg('github_token', '')
      )
    WHEN loganalyzer.cfg('incident_mode', 'mock') = 'live' AND p_channel = 'slack' AND loganalyzer.cfg('slack_webhook', '') <> '' THEN
      jsonb_build_object('url', loganalyzer.cfg('slack_webhook', ''), 'auth_header', '')
    WHEN loganalyzer.cfg('incident_mode', 'mock') = 'live' AND p_channel = 'telegram' AND loganalyzer.cfg('telegram_token', '') <> '' THEN
      jsonb_build_object(
        'url', 'https://api.telegram.org/bot' || loganalyzer.cfg('telegram_token', '') || '/sendMessage',
        'auth_header', '',
        'chat_id', loganalyzer.cfg('telegram_chat_id', '')
      )
    ELSE
      jsonb_build_object(
        'url', loganalyzer.cfg('mock_hub_url', 'http://log-mock-hub:8099') ||
               CASE p_channel
                 WHEN 'github' THEN '/mock/github'
                 WHEN 'slack' THEN '/mock/slack'
                 ELSE '/mock/telegram/sendMessage'
               END,
        'auth_header', '',
        'chat_id', 'mock-chat'
      )
  END;
$$;

-- Record incident from base64 JSON and return its pending outbox rows
CREATE OR REPLACE FUNCTION loganalyzer.record_incident_b64(p_b64 TEXT)
RETURNS TABLE (
  outbox_id   BIGINT,
  incident_id BIGINT,
  channel     TEXT,
  payload     JSONB,
  target      JSONB
)
LANGUAGE plpgsql AS $$
DECLARE
  v_doc    JSONB;
  v_inc_id BIGINT;
BEGIN
  IF p_b64 IS NULL OR p_b64 = '' OR p_b64 = '__noop__' THEN
    RETURN;
  END IF;
  v_doc := loganalyzer.b64_to_jsonb(p_b64);
  v_inc_id := loganalyzer.record_incident(
    v_doc->>'fingerprint',
    v_doc->>'title',
    v_doc->>'service',
    v_doc->>'severity',
    COALESCE((v_doc->>'occurrence_count')::INT, 1),
    v_doc->>'ai_summary',
    v_doc->>'ai_root_cause',
    v_doc->>'ai_suggested_fix',
    COALESCE((v_doc->>'ai_confidence')::NUMERIC, 0.85),
    COALESCE(v_doc->>'llm_provider', 'mock'),
    COALESCE((v_doc->>'llm_latency_ms')::INT, 0),
    COALESCE((v_doc->>'ai_json_valid')::BOOLEAN, true),
    COALESCE((v_doc->>'is_escalation')::BOOLEAN, false)
  );

  RETURN QUERY
  SELECT o.id, o.incident_id, o.channel, o.payload, loganalyzer.resolve_channel_target(o.channel)
  FROM loganalyzer.incident_outbox o
  WHERE o.incident_id = v_inc_id AND o.status = 'pending'
  ORDER BY o.id;
END;
$$;

-- Claim due outbox items for 15s watchdog retry
CREATE OR REPLACE FUNCTION loganalyzer.claim_due_outbox(p_limit INT DEFAULT 30)
RETURNS TABLE (
  outbox_id   BIGINT,
  incident_id BIGINT,
  channel     TEXT,
  payload     JSONB,
  target      JSONB
)
LANGUAGE plpgsql AS $$
BEGIN
  -- Also release any burst-capped groups older than dedupe window
  UPDATE loganalyzer.error_groups
  SET summary_reason = 'released_from_burst_cap'
  WHERE needs_summary = true
    AND summary_reason = 'burst_capped'
    AND last_seen < now() - make_interval(mins => GREATEST(1, COALESCE(NULLIF(loganalyzer.cfg('dedupe_window_min', '15'), '')::INT, 15)));

  RETURN QUERY
  SELECT o.id, o.incident_id, o.channel, o.payload, loganalyzer.resolve_channel_target(o.channel)
  FROM loganalyzer.incident_outbox o
  WHERE o.status = 'pending' AND o.next_retry_at <= now()
  ORDER BY o.next_retry_at ASC
  LIMIT p_limit;
END;
$$;

-- Mark one outbox result from base64 JSON
CREATE OR REPLACE FUNCTION loganalyzer.mark_outbox_b64(p_b64 TEXT)
RETURNS TEXT LANGUAGE plpgsql AS $$
DECLARE
  v_doc JSONB;
BEGIN
  IF p_b64 IS NULL OR p_b64 = '' OR p_b64 = '__noop__' THEN
    RETURN 'noop';
  END IF;
  v_doc := loganalyzer.b64_to_jsonb(p_b64);
  PERFORM loganalyzer.mark_outbox_result(
    (v_doc->>'outbox_id')::BIGINT,
    COALESCE((v_doc->>'ok')::BOOLEAN, false),
    v_doc->>'error',
    v_doc->>'ext_ref'
  );
  RETURN 'ok';
END;
$$;

-- File scanner helpers
CREATE OR REPLACE FUNCTION loganalyzer.get_file_scanner_state()
RETURNS JSONB LANGUAGE sql STABLE AS $$
  SELECT jsonb_build_object(
    'file_source_url', loganalyzer.cfg('file_source_url', 'http://log-mock-hub:8099'),
    'log_api_key', loganalyzer.cfg('log_api_key', ''),
    'checkpoints', COALESCE((
      SELECT jsonb_object_agg(file_path, jsonb_build_object('byte_offset', byte_offset, 'last_inode', last_inode, 'lines_read', lines_read))
      FROM loganalyzer.file_checkpoints
    ), '{}'::jsonb)
  );
$$;

CREATE OR REPLACE FUNCTION loganalyzer.upsert_checkpoint_b64(p_b64 TEXT)
RETURNS TEXT LANGUAGE plpgsql AS $$
DECLARE
  v_doc JSONB := loganalyzer.b64_to_jsonb(p_b64);
BEGIN
  INSERT INTO loganalyzer.file_checkpoints (file_path, byte_offset, last_inode, lines_read, updated_at)
  VALUES (
    v_doc->>'file_path',
    COALESCE((v_doc->>'byte_offset')::BIGINT, 0),
    COALESCE((v_doc->>'last_inode')::BIGINT, 0),
    COALESCE((v_doc->>'lines_read')::BIGINT, 0),
    now()
  )
  ON CONFLICT (file_path) DO UPDATE SET
    byte_offset = EXCLUDED.byte_offset,
    last_inode  = EXCLUDED.last_inode,
    lines_read  = loganalyzer.file_checkpoints.lines_read + EXCLUDED.lines_read,
    updated_at  = now();
  RETURN 'ok';
END;
$$;

-- Daily digest builder
CREATE OR REPLACE FUNCTION loganalyzer.build_daily_digest()
RETURNS JSONB LANGUAGE sql STABLE AS $$
  SELECT jsonb_build_object(
    'period', 'last_24h',
    'total_logs', (SELECT COUNT(*) FROM loganalyzer.log_events WHERE ingested_at >= now() - interval '24 hours'),
    'total_errors', (SELECT COUNT(*) FROM loganalyzer.log_events WHERE ingested_at >= now() - interval '24 hours' AND (level IN ('ERROR','CRITICAL','FATAL') OR status_code >= 500)),
    'redacted_events', (SELECT COUNT(*) FROM loganalyzer.log_events WHERE ingested_at >= now() - interval '24 hours' AND redacted = true),
    'active_groups', (SELECT COUNT(*) FROM loganalyzer.error_groups WHERE last_seen >= now() - interval '24 hours'),
    'open_incidents', (SELECT COUNT(*) FROM loganalyzer.incidents WHERE status IN ('open','escalated')),
    'top_groups', COALESCE((
      SELECT jsonb_agg(jsonb_build_object('service', service, 'severity', severity, 'hits', occurrence_count, 'sample', LEFT(sample_message, 80)))
      FROM (SELECT service, severity, occurrence_count, sample_message FROM loganalyzer.error_groups ORDER BY occurrence_count DESC LIMIT 5) t
    ), '[]'::jsonb),
    'slack_target', loganalyzer.resolve_channel_target('slack'),
    'telegram_target', loganalyzer.resolve_channel_target('telegram')
  );
$$;
