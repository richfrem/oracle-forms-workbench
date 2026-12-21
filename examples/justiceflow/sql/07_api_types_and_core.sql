-- JusticeFlow Wave 4 Domain Engine: JF_API types, internal handoff, session, queue, police, crown, review packages.
-- Run as DB_USER (admin) AFTER 06_enable_vpd.sql.
-- Strict invariants:
--   JF-SEC-001: Cross-schema grants ONLY to JF_API (zero grants to runtime roles/users here).
--   JF-SEC-002: Trusted caller identity derived exclusively from SESSION_USER.
--   JF-SEC-004: Uniform ORA-20100 public denial on unauthorized/cross-scope/nonexistent probes.
--   JF-TXN-001: NO COMMIT or ROLLBACK inside reusable API packages (SAVEPOINT/ROLLBACK TO only).
--   Pure ASCII only. No inline comments after semicolons.

-- =========================================================================
-- 1. Internal Cross-Schema Grants (JF_SEC / JF_DATA -> JF_API ONLY)
-- =========================================================================

GRANT EXECUTE ON jf_sec.jf_sec_pkg TO jf_api;

GRANT SELECT, UPDATE         ON jf_sec.jf_app_principal        TO jf_api;
GRANT SELECT                 ON jf_sec.jf_app_role             TO jf_api;
GRANT SELECT, INSERT, UPDATE ON jf_sec.jf_membership           TO jf_api;
GRANT SELECT, INSERT, UPDATE ON jf_sec.jf_case_assignment      TO jf_api;
GRANT SELECT, INSERT, UPDATE ON jf_sec.jf_access_request       TO jf_api;
GRANT SELECT, INSERT, UPDATE ON jf_sec.jf_case_access_grant    TO jf_api;
GRANT SELECT, INSERT         ON jf_sec.jf_role_change_event    TO jf_api;
GRANT SELECT                 ON jf_sec.jf_business_audit_event TO jf_api;
GRANT SELECT                 ON jf_sec.jf_access_audit_event   TO jf_api;
GRANT SELECT, INSERT         ON jf_sec.jf_workflow_event       TO jf_api;

GRANT SELECT                 ON jf_data.jf_region                    TO jf_api;
GRANT SELECT                 ON jf_data.jf_org_unit                  TO jf_api;
GRANT SELECT                 ON jf_data.jf_court_location            TO jf_api;
GRANT SELECT                 ON jf_data.jf_courtroom                 TO jf_api;
GRANT SELECT                 ON jf_data.jf_resource                  TO jf_api;
GRANT SELECT                 ON jf_data.jf_resource_availability     TO jf_api;
GRANT SELECT                 ON jf_data.jf_holiday_calendar          TO jf_api;
GRANT SELECT                 ON jf_data.jf_config_lookup             TO jf_api;
GRANT SELECT                 ON jf_data.jf_party                     TO jf_api;
GRANT SELECT                 ON jf_data.jf_party_contacts_restricted TO jf_api;
GRANT SELECT, INSERT         ON jf_data.jf_case_party                TO jf_api;
GRANT SELECT, INSERT, UPDATE ON jf_data.jf_document                  TO jf_api;
GRANT SELECT, INSERT         ON jf_data.jf_document_version          TO jf_api;
GRANT SELECT, INSERT         ON jf_data.jf_document_release          TO jf_api;
GRANT SELECT, INSERT, UPDATE ON jf_data.jf_police_investigation      TO jf_api;
GRANT SELECT, INSERT, UPDATE ON jf_data.jf_police_report             TO jf_api;
GRANT SELECT, INSERT, UPDATE ON jf_data.jf_police_report_version     TO jf_api;
GRANT SELECT, INSERT         ON jf_data.jf_report_allegation         TO jf_api;
GRANT SELECT, INSERT         ON jf_data.jf_report_doc_link           TO jf_api;
GRANT SELECT, INSERT, UPDATE ON jf_data.jf_prosecution_case          TO jf_api;
GRANT SELECT, INSERT, UPDATE ON jf_data.jf_crown_intake              TO jf_api;
GRANT SELECT, INSERT, UPDATE ON jf_data.jf_allegation                TO jf_api;
GRANT SELECT, INSERT, UPDATE ON jf_data.jf_assessment_version        TO jf_api;
GRANT SELECT, INSERT, UPDATE ON jf_data.jf_allegation_decision       TO jf_api;
GRANT SELECT, INSERT, UPDATE ON jf_data.jf_supervisory_review        TO jf_api;
GRANT SELECT, INSERT, UPDATE ON jf_data.jf_charging_release          TO jf_api;
GRANT SELECT, INSERT         ON jf_data.jf_referral_allegation       TO jf_api;
GRANT SELECT, INSERT         ON jf_data.jf_case_relation             TO jf_api;
GRANT SELECT, INSERT, UPDATE ON jf_data.jf_registry_receipt          TO jf_api;
GRANT SELECT, INSERT, UPDATE ON jf_data.jf_court_file                TO jf_api;
GRANT SELECT, INSERT         ON jf_data.jf_court_file_amendment      TO jf_api;
GRANT SELECT, INSERT, UPDATE ON jf_data.jf_court_case_charge         TO jf_api;
GRANT SELECT, INSERT, UPDATE ON jf_data.jf_hearing                   TO jf_api;
GRANT SELECT, INSERT, UPDATE ON jf_data.jf_hearing_booking           TO jf_api;
GRANT SELECT, INSERT, UPDATE ON jf_data.jf_booking_resource          TO jf_api;
GRANT SELECT, INSERT         ON jf_data.jf_hearing_schedule_history  TO jf_api;
GRANT SELECT, INSERT         ON jf_data.jf_hearing_outcome           TO jf_api;
GRANT SELECT, INSERT         ON jf_data.jf_case_disposition          TO jf_api;
GRANT SELECT, INSERT, UPDATE ON jf_data.jf_case_task                 TO jf_api;
GRANT SELECT, INSERT, UPDATE ON jf_data.jf_information_request       TO jf_api;
GRANT SELECT, INSERT         ON jf_data.jf_information_response      TO jf_api;
GRANT SELECT, INSERT         ON jf_data.jf_outbox_event              TO jf_api;
GRANT SELECT, INSERT, UPDATE ON jf_data.jf_inbox_receipt             TO jf_api;
GRANT SELECT, INSERT, UPDATE ON jf_data.jf_notification              TO jf_api;
GRANT SELECT, INSERT, UPDATE ON jf_data.jf_record_hold               TO jf_api;
GRANT SELECT                 ON jf_data.jf_retention_policy_version  TO jf_api;
GRANT SELECT, INSERT, UPDATE ON jf_data.jf_retention_review          TO jf_api;
GRANT SELECT, INSERT         ON jf_data.jf_closure_event             TO jf_api;
GRANT SELECT, INSERT         ON jf_data.jf_request_idempotency       TO jf_api;
GRANT SELECT, INSERT, UPDATE ON jf_data.jf_report_job                TO jf_api;
GRANT SELECT, INSERT         ON jf_data.jf_report_job_row            TO jf_api;

-- =========================================================================
-- 2. SQL-Level Report Row Types (for pipelined GET_CLAIMED_ROWS)
-- =========================================================================

CREATE OR REPLACE TYPE jf_api.jf_rpt_row_obj AS OBJECT (
  job_id       NUMBER(12),
  seq_no       NUMBER(10),
  ref_id       NUMBER(12),
  ref_code     VARCHAR2(60),
  summary_text VARCHAR2(400),
  scope_code   VARCHAR2(40),
  status_code  VARCHAR2(40),
  metric_num   NUMBER(12,2)
);
/

CREATE OR REPLACE TYPE jf_api.jf_rpt_row_tab AS TABLE OF jf_api.jf_rpt_row_obj;
/

-- =========================================================================
-- 3. JF_API.JF_TYPES (Forms-compatible PL/SQL index-by tables)
-- =========================================================================

CREATE OR REPLACE PACKAGE jf_api.jf_types AS
  TYPE t_num_tab IS TABLE OF NUMBER INDEX BY PLS_INTEGER;
  TYPE t_vc2_tab IS TABLE OF VARCHAR2(400) INDEX BY PLS_INTEGER;
END jf_types;
/

-- =========================================================================
-- 4. JF_API.JF_HANDOFF_INTERNAL (ACCESSIBLE BY whitelist ONLY; zero human grants)
-- =========================================================================

CREATE OR REPLACE PACKAGE jf_api.jf_handoff_internal AUTHID DEFINER
  ACCESSIBLE BY (
    PACKAGE jf_api.jf_police_api,
    PACKAGE jf_api.jf_crown_api,
    PACKAGE jf_api.jf_review_api,
    PACKAGE jf_api.jf_registry_api,
    PACKAGE jf_api.jf_hearing_api,
    PACKAGE jf_api.jf_records_api
  )
AS
  FUNCTION compute_sha256(
    p_payload IN VARCHAR2
  ) RETURN VARCHAR2;

  PROCEDURE emit_outbox_event(
    p_event_type        IN  VARCHAR2,
    p_correlation_id    IN  VARCHAR2,
    p_entity_id         IN  NUMBER,
    p_entity_version    IN  NUMBER,
    p_producer_context  IN  VARCHAR2,
    p_recipient_context IN  VARCHAR2,
    p_actor_pid         IN  NUMBER,
    p_idempotency_key   IN  VARCHAR2,
    p_payload_text      IN  VARCHAR2,
    p_release_class     IN  VARCHAR2,
    o_event_id          OUT NUMBER,
    o_dedup_hit         OUT VARCHAR2
  );

  PROCEDURE record_inbox_receipt(
    p_event_id          IN  NUMBER,
    p_recipient_context IN  VARCHAR2,
    p_expected_pred_ver IN  NUMBER DEFAULT NULL,
    o_receipt_event_id  OUT NUMBER
  );

  PROCEDURE apply_validated_receipt(
    p_event_id          IN  NUMBER,
    p_recipient_context IN  VARCHAR2,
    p_actor_pid         IN  NUMBER,
    p_correlation_id    IN  VARCHAR2,
    p_entity_id         IN  NUMBER,
    p_entity_version    IN  NUMBER,
    o_receipt_event_id  OUT NUMBER
  );

  PROCEDURE apply_validated_return(
    p_event_id          IN  NUMBER,
    p_correlation_id    IN  VARCHAR2,
    p_entity_id         IN  NUMBER,
    p_entity_version    IN  NUMBER,
    p_producer_context  IN  VARCHAR2,
    p_recipient_context IN  VARCHAR2,
    p_actor_pid         IN  NUMBER,
    p_idempotency_key   IN  VARCHAR2,
    p_reason_text       IN  VARCHAR2,
    o_outbox_event_id   OUT NUMBER
  );

  PROCEDURE apply_clarification_response(
    p_correlation_id    IN  VARCHAR2,
    p_request_id        IN  NUMBER,
    p_entity_version    IN  NUMBER,
    p_actor_pid         IN  NUMBER,
    p_idempotency_key   IN  VARCHAR2,
    p_payload_text      IN  VARCHAR2,
    o_event_id          OUT NUMBER
  );

  PROCEDURE supersede_with_amendment(
    p_correlation_id    IN  VARCHAR2,
    p_new_release_id    IN  NUMBER,
    p_new_version       IN  NUMBER,
    p_pred_release_id   IN  NUMBER,
    p_actor_pid         IN  NUMBER,
    p_idempotency_key   IN  VARCHAR2,
    p_snapshot_hash     IN  VARCHAR2,
    o_event_id          OUT NUMBER
  );

  PROCEDURE emit_released_milestone(
    p_event_type        IN  VARCHAR2,
    p_correlation_id    IN  VARCHAR2,
    p_entity_id         IN  NUMBER,
    p_entity_version    IN  NUMBER,
    p_producer_context  IN  VARCHAR2,
    p_recipient_context IN  VARCHAR2,
    p_actor_pid         IN  NUMBER,
    p_idempotency_key   IN  VARCHAR2,
    p_payload_text      IN  VARCHAR2,
    o_event_id          OUT NUMBER
  );
END jf_handoff_internal;
/

CREATE OR REPLACE PACKAGE BODY jf_api.jf_handoff_internal AS

  FUNCTION compute_sha256(
    p_payload IN VARCHAR2
  ) RETURN VARCHAR2 IS
    v_hex VARCHAR2(128);
  BEGIN
    SELECT STANDARD_HASH(NVL(p_payload, ''), 'SHA256') INTO v_hex FROM dual;
    RETURN LOWER(v_hex);
  END compute_sha256;

  -- JF-TXN-001, JF-TXN-003, JF-XCTX-005, JF-XCTX-006: 13-field envelope with canonical SHA-256 hash and idempotency guard.
  PROCEDURE emit_outbox_event(
    p_event_type        IN  VARCHAR2,
    p_correlation_id    IN  VARCHAR2,
    p_entity_id         IN  NUMBER,
    p_entity_version    IN  NUMBER,
    p_producer_context  IN  VARCHAR2,
    p_recipient_context IN  VARCHAR2,
    p_actor_pid         IN  NUMBER,
    p_idempotency_key   IN  VARCHAR2,
    p_payload_text      IN  VARCHAR2,
    p_release_class     IN  VARCHAR2,
    o_event_id          OUT NUMBER,
    o_dedup_hit         OUT VARCHAR2
  ) IS
    v_hash      VARCHAR2(64);
    v_ex_id     NUMBER;
    v_ex_hash   VARCHAR2(64);
    v_key       VARCHAR2(120);
  BEGIN
    o_dedup_hit := 'N';
    v_hash := compute_sha256(p_payload_text);
    v_key  := SUBSTR(TRIM(NVL(p_idempotency_key, p_event_type || ':' || p_correlation_id || ':' || p_entity_id || ':V' || p_entity_version)), 1, 120);

    BEGIN
      SELECT e.event_id, e.payload_hash
        INTO v_ex_id, v_ex_hash
        FROM jf_data.jf_outbox_event e
       WHERE e.producer_context = UPPER(p_producer_context)
         AND e.idempotency_key = v_key;

      -- JF-SEC-012, JF-TXN-003: same idempotency key with different payload must fail closed.
      IF v_ex_hash != v_hash THEN
        RAISE_APPLICATION_ERROR(-20136, 'JF-TXN-003: Idempotency key reused with mismatched payload hash');
      END IF;
      o_event_id  := v_ex_id;
      o_dedup_hit := 'Y';
      RETURN;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        NULL;
    END;

    INSERT INTO jf_data.jf_outbox_event (
      event_type, schema_version, correlation_id, entity_id, entity_version,
      producer_context, recipient_context, authenticated_actor_id, created_at,
      idempotency_key, payload_hash, release_class
    ) VALUES (
      UPPER(p_event_type), '1.0', p_correlation_id, p_entity_id, p_entity_version,
      UPPER(p_producer_context), UPPER(p_recipient_context), p_actor_pid, SYSTIMESTAMP,
      v_key, v_hash, UPPER(p_release_class)
    )
    RETURNING event_id INTO o_event_id;
  END emit_outbox_event;

  -- JF-XCTX-006: validates producer/recipient, deduplicates, checks optional predecessor version.
  PROCEDURE record_inbox_receipt(
    p_event_id          IN  NUMBER,
    p_recipient_context IN  VARCHAR2,
    p_expected_pred_ver IN  NUMBER DEFAULT NULL,
    o_receipt_event_id  OUT NUMBER
  ) IS
    v_ev_recip VARCHAR2(30);
    v_ev_ver   NUMBER;
    v_ex_id    NUMBER;
  BEGIN
    BEGIN
      SELECT e.recipient_context, e.entity_version
        INTO v_ev_recip, v_ev_ver
        FROM jf_data.jf_outbox_event e
       WHERE e.event_id = p_event_id;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        RAISE_APPLICATION_ERROR(-20150, 'JF-XCTX-005: Referenced handoff event not found');
    END;

    IF UPPER(v_ev_recip) != UPPER(p_recipient_context) THEN
      RAISE_APPLICATION_ERROR(-20150, 'JF-XCTX-005: Handoff event recipient context mismatch');
    END IF;

    IF p_expected_pred_ver IS NOT NULL AND v_ev_ver <= p_expected_pred_ver THEN
      RAISE_APPLICATION_ERROR(-20151, 'JF-XCTX-006: Out-of-order or stale handoff event version');
    END IF;

    BEGIN
      SELECT r.receipt_event_id
        INTO v_ex_id
        FROM jf_data.jf_inbox_receipt r
       WHERE r.event_id = p_event_id
         AND r.recipient_context = UPPER(p_recipient_context);
      o_receipt_event_id := v_ex_id;
      RETURN;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        NULL;
    END;

    INSERT INTO jf_data.jf_inbox_receipt (
      event_id, recipient_context, status, processed_at
    ) VALUES (
      p_event_id, UPPER(p_recipient_context), 'PROCESSED', SYSTIMESTAMP
    )
    RETURNING receipt_event_id INTO o_receipt_event_id;
  END record_inbox_receipt;

  PROCEDURE apply_validated_receipt(
    p_event_id          IN  NUMBER,
    p_recipient_context IN  VARCHAR2,
    p_actor_pid         IN  NUMBER,
    p_correlation_id    IN  VARCHAR2,
    p_entity_id         IN  NUMBER,
    p_entity_version    IN  NUMBER,
    o_receipt_event_id  OUT NUMBER
  ) IS
  BEGIN
    record_inbox_receipt(p_event_id, p_recipient_context, NULL, o_receipt_event_id);

    INSERT INTO jf_sec.jf_workflow_event (
      correlation_id, aggregate_name, entity_id, from_status, to_status,
      command_code, entity_version, actor_principal_id
    ) VALUES (
      p_correlation_id, UPPER(p_recipient_context), p_entity_id, 'PENDING', 'RECEIVED',
      'apply_validated_receipt', p_entity_version, p_actor_pid
    );
  END apply_validated_receipt;

  PROCEDURE apply_validated_return(
    p_event_id          IN  NUMBER,
    p_correlation_id    IN  VARCHAR2,
    p_entity_id         IN  NUMBER,
    p_entity_version    IN  NUMBER,
    p_producer_context  IN  VARCHAR2,
    p_recipient_context IN  VARCHAR2,
    p_actor_pid         IN  NUMBER,
    p_idempotency_key   IN  VARCHAR2,
    p_reason_text       IN  VARCHAR2,
    o_outbox_event_id   OUT NUMBER
  ) IS
    v_dedup VARCHAR2(1);
    v_rcpt  NUMBER;
  BEGIN
    IF p_event_id IS NOT NULL THEN
      record_inbox_receipt(p_event_id, p_producer_context, NULL, v_rcpt);
    END IF;

    emit_outbox_event(
      p_event_type        => 'HANDOFF_RETURNED',
      p_correlation_id    => p_correlation_id,
      p_entity_id         => p_entity_id,
      p_entity_version    => p_entity_version,
      p_producer_context  => p_producer_context,
      p_recipient_context => p_recipient_context,
      p_actor_pid         => p_actor_pid,
      p_idempotency_key   => p_idempotency_key,
      p_payload_text      => p_correlation_id || '|' || p_entity_id || '|RETURN|' || p_reason_text,
      p_release_class     => 'RETURN_NOTICE',
      o_event_id          => o_outbox_event_id,
      o_dedup_hit         => v_dedup
    );
  END apply_validated_return;

  PROCEDURE apply_clarification_response(
    p_correlation_id    IN  VARCHAR2,
    p_request_id        IN  NUMBER,
    p_entity_version    IN  NUMBER,
    p_actor_pid         IN  NUMBER,
    p_idempotency_key   IN  VARCHAR2,
    p_payload_text      IN  VARCHAR2,
    o_event_id          OUT NUMBER
  ) IS
    v_dedup VARCHAR2(1);
  BEGIN
    emit_outbox_event(
      p_event_type        => 'INFORMATION_RESPONSE',
      p_correlation_id    => p_correlation_id,
      p_entity_id         => p_request_id,
      p_entity_version    => p_entity_version,
      p_producer_context  => 'POLICE',
      p_recipient_context => 'CROWN',
      p_actor_pid         => p_actor_pid,
      p_idempotency_key   => p_idempotency_key,
      p_payload_text      => p_payload_text,
      p_release_class     => 'SUPPLEMENT',
      o_event_id          => o_event_id,
      o_dedup_hit         => v_dedup
    );
  END apply_clarification_response;

  PROCEDURE supersede_with_amendment(
    p_correlation_id    IN  VARCHAR2,
    p_new_release_id    IN  NUMBER,
    p_new_version       IN  NUMBER,
    p_pred_release_id   IN  NUMBER,
    p_actor_pid         IN  NUMBER,
    p_idempotency_key   IN  VARCHAR2,
    p_snapshot_hash     IN  VARCHAR2,
    o_event_id          OUT NUMBER
  ) IS
    v_dedup VARCHAR2(1);
  BEGIN
    IF p_pred_release_id IS NOT NULL THEN
      UPDATE jf_data.jf_charging_release
         SET status      = 'SUPERSEDED',
             row_version = row_version + 1
       WHERE release_id = p_pred_release_id
         AND status IN ('RELEASED', 'AMENDMENT_PENDING');
    END IF;

    emit_outbox_event(
      p_event_type        => 'REFERRAL_AMENDMENT_RELEASED',
      p_correlation_id    => p_correlation_id,
      p_entity_id         => p_new_release_id,
      p_entity_version    => p_new_version,
      p_producer_context  => 'CROWN',
      p_recipient_context => 'COURT_REGISTRY',
      p_actor_pid         => p_actor_pid,
      p_idempotency_key   => p_idempotency_key,
      p_payload_text      => p_snapshot_hash,
      p_release_class     => 'RELEASED_SUBSET',
      o_event_id          => o_event_id,
      o_dedup_hit         => v_dedup
    );
  END supersede_with_amendment;

  PROCEDURE emit_released_milestone(
    p_event_type        IN  VARCHAR2,
    p_correlation_id    IN  VARCHAR2,
    p_entity_id         IN  NUMBER,
    p_entity_version    IN  NUMBER,
    p_producer_context  IN  VARCHAR2,
    p_recipient_context IN  VARCHAR2,
    p_actor_pid         IN  NUMBER,
    p_idempotency_key   IN  VARCHAR2,
    p_payload_text      IN  VARCHAR2,
    o_event_id          OUT NUMBER
  ) IS
    v_dedup VARCHAR2(1);
  BEGIN
    emit_outbox_event(
      p_event_type        => p_event_type,
      p_correlation_id    => p_correlation_id,
      p_entity_id         => p_entity_id,
      p_entity_version    => p_entity_version,
      p_producer_context  => p_producer_context,
      p_recipient_context => p_recipient_context,
      p_actor_pid         => p_actor_pid,
      p_idempotency_key   => p_idempotency_key,
      p_payload_text      => p_payload_text,
      p_release_class     => 'MILESTONE',
      o_event_id          => o_event_id,
      o_dedup_hit         => v_dedup
    );
  END emit_released_milestone;

END jf_handoff_internal;
/

-- =========================================================================
-- 5. JF_API.JF_SESSION_API (zero actor parameter; reads SESSION_USER only)
-- =========================================================================

CREATE OR REPLACE PACKAGE jf_api.jf_session_api AUTHID DEFINER AS
  PROCEDURE get_session_context(
    o_display_name  OUT VARCHAR2,
    o_roles         OUT VARCHAR2,
    o_region_code   OUT VARCHAR2,
    o_unit_code     OUT VARCHAR2,
    o_location_code OUT VARCHAR2,
    o_nav_targets   OUT VARCHAR2
  );
END jf_session_api;
/

CREATE OR REPLACE PACKAGE BODY jf_api.jf_session_api AS

  -- JF-SEC-002: identity comes strictly from SESSION_USER; never accepts actor/username parameter.
  PROCEDURE get_session_context(
    o_display_name  OUT VARCHAR2,
    o_roles         OUT VARCHAR2,
    o_region_code   OUT VARCHAR2,
    o_unit_code     OUT VARCHAR2,
    o_location_code OUT VARCHAR2,
    o_nav_targets   OUT VARCHAR2
  ) IS
    v_user VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid  NUMBER;
    v_nav  VARCHAR2(500) := '';
  BEGIN
    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-002', 'SESSION_PRINCIPAL_INACTIVE', 'SESSION', 'GET_SESSION_CONTEXT', v_user);
    END IF;

    SELECT p.display_name
      INTO o_display_name
      FROM jf_sec.jf_app_principal p
     WHERE p.principal_id = v_pid
       AND p.active_flag = 'Y';

    SELECT LISTAGG(m.role_code, ',') WITHIN GROUP (ORDER BY m.role_code)
      INTO o_roles
      FROM jf_sec.jf_membership m
     WHERE m.principal_id = v_pid
       AND m.active_flag = 'Y'
       AND m.effective_from <= SYSTIMESTAMP
       AND (m.effective_to IS NULL OR m.effective_to > SYSTIMESTAMP);

    IF o_roles IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-006', 'SESSION_NO_ACTIVE_ROLE', 'SESSION', 'GET_SESSION_CONTEXT', v_user);
    END IF;

    o_region_code   := jf_sec.jf_sec_pkg.get_principal_region(v_pid);
    o_unit_code     := jf_sec.jf_sec_pkg.get_principal_unit(v_pid);
    o_location_code := jf_sec.jf_sec_pkg.get_principal_location(v_pid);

    -- Server-derived navigation allowlist (presentation only; DB still enforces every rule).
    IF INSTR(o_roles, 'JFR_POLICE') > 0 THEN
      v_nav := v_nav || 'WORK_QUEUE,POLICE_RCC,DOCUMENTS,TASKS,REPORTS';
    ELSIF INSTR(o_roles, 'JFR_INTAKE') > 0 THEN
      v_nav := v_nav || 'WORK_QUEUE,CROWN_INTAKE,REPORTS';
    ELSIF INSTR(o_roles, 'JFR_COUNSEL') > 0 THEN
      v_nav := v_nav || 'WORK_QUEUE,MY_CASES,CROWN_ASSESS,DOCUMENTS,TASKS,REPORTS';
    ELSIF INSTR(o_roles, 'JFR_CROWN_SUP') > 0 THEN
      v_nav := v_nav || 'WORK_QUEUE,CROWN_REVIEW,REASSIGN,REPORTS';
    ELSIF INSTR(o_roles, 'JFR_REGISTRY') > 0 THEN
      v_nav := v_nav || 'WORK_QUEUE,REGISTRY_FILE,DOCUMENTS,REPORTS';
    ELSIF INSTR(o_roles, 'JFR_SCHED') > 0 THEN
      v_nav := v_nav || 'WORK_QUEUE,SCHEDULER,REPORTS';
    ELSIF INSTR(o_roles, 'JFR_COURT_CLERK') > 0 THEN
      v_nav := v_nav || 'WORK_QUEUE,HEARING_OUTCOME,REPORTS';
    ELSIF INSTR(o_roles, 'JFR_RECORDS') > 0 OR INSTR(o_roles, 'JFR_RECORDS_APPROVER') > 0 THEN
      v_nav := v_nav || 'WORK_QUEUE,RECORDS_HOLDS,REPORTS';
    ELSIF INSTR(o_roles, 'JFR_AUDIT') > 0 THEN
      v_nav := v_nav || 'AUDIT_LOG,REPORTS';
    ELSIF INSTR(o_roles, 'JFR_ACCESS_ADMIN') > 0 THEN
      v_nav := v_nav || 'ACCESS_ADMIN';
    END IF;

    o_nav_targets := v_nav;
  END get_session_context;

END jf_session_api;
/

-- =========================================================================
-- 6. JF_API.JF_QUEUE_API (role-scoped queues, KPIs, case workspace, UI action allowlist)
-- =========================================================================

CREATE OR REPLACE PACKAGE jf_api.jf_queue_api AUTHID DEFINER AS
  PROCEDURE list_work_queue_page(
    p_page        IN  NUMBER,
    p_page_size   IN  NUMBER,
    o_total_count OUT NUMBER,
    o_row_count   OUT NUMBER,
    o_item_ids    OUT jf_api.jf_types.t_num_tab,
    o_corr_ids    OUT jf_api.jf_types.t_vc2_tab,
    o_titles      OUT jf_api.jf_types.t_vc2_tab,
    o_statuses    OUT jf_api.jf_types.t_vc2_tab,
    o_tiers       OUT jf_api.jf_types.t_vc2_tab,
    o_versions    OUT jf_api.jf_types.t_num_tab
  );

  PROCEDURE list_my_cases_page(
    p_page        IN  NUMBER,
    p_page_size   IN  NUMBER,
    o_total_count OUT NUMBER,
    o_row_count   OUT NUMBER,
    o_case_ids    OUT jf_api.jf_types.t_num_tab,
    o_corr_ids    OUT jf_api.jf_types.t_vc2_tab,
    o_astatuses   OUT jf_api.jf_types.t_vc2_tab,
    o_pstatuses   OUT jf_api.jf_types.t_vc2_tab,
    o_tiers       OUT jf_api.jf_types.t_vc2_tab,
    o_versions    OUT jf_api.jf_types.t_num_tab
  );

  PROCEDURE get_dashboard_metrics(
    o_queue_count  OUT NUMBER,
    o_active_count OUT NUMBER,
    o_waiting_cnt  OUT NUMBER,
    o_review_cnt   OUT NUMBER
  );

  PROCEDURE get_case_workspace(
    p_correlation_id IN  VARCHAR2,
    o_context_code   OUT VARCHAR2,
    o_stages         OUT VARCHAR2,
    o_states         OUT VARCHAR2,
    o_kpi_summary    OUT VARCHAR2,
    o_timeline_str   OUT VARCHAR2,
    o_allowed_acts   OUT VARCHAR2
  );

  PROCEDURE handle_ui_action(
    p_target_id   IN  VARCHAR2,
    p_action_code IN  VARCHAR2,
    p_item_id     IN  NUMBER DEFAULT NULL,
    o_message     OUT VARCHAR2
  );
END jf_queue_api;
/

CREATE OR REPLACE PACKAGE BODY jf_api.jf_queue_api AS

  FUNCTION clean_tok(p_text IN VARCHAR2, p_max_len IN PLS_INTEGER) RETURN VARCHAR2 IS
  BEGIN
    RETURN SUBSTR(REPLACE(REPLACE(REPLACE(REPLACE(NVL(p_text, ''), '|', ' '), '~', ' '), CHR(10), ' '), CHR(13), ' '), 1, p_max_len);
  END clean_tok;

  -- JF-SEC-003, JF-SEC-004, JF-UI-001: SQL-pushed role/region/unit/location scoping.
  PROCEDURE list_work_queue_page(
    p_page        IN  NUMBER,
    p_page_size   IN  NUMBER,
    o_total_count OUT NUMBER,
    o_row_count   OUT NUMBER,
    o_item_ids    OUT jf_api.jf_types.t_num_tab,
    o_corr_ids    OUT jf_api.jf_types.t_vc2_tab,
    o_titles      OUT jf_api.jf_types.t_vc2_tab,
    o_statuses    OUT jf_api.jf_types.t_vc2_tab,
    o_tiers       OUT jf_api.jf_types.t_vc2_tab,
    o_versions    OUT jf_api.jf_types.t_num_tab
  ) IS
    v_user   VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid    NUMBER;
    v_page   PLS_INTEGER := GREATEST(TRUNC(NVL(p_page, 1)), 1);
    v_size   PLS_INTEGER := LEAST(GREATEST(TRUNC(NVL(p_page_size, 25)), 1), 100);
    v_offset PLS_INTEGER;
    v_idx    PLS_INTEGER := 0;
  BEGIN
    o_total_count := 0;
    o_row_count   := 0;
    v_offset      := (v_page - 1) * v_size;

    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL THEN
      RETURN;
    END IF;

    IF jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_POLICE') = 'Y'
       OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_POLICE_SUP') = 'Y' THEN
      SELECT COUNT(*) INTO o_total_count FROM jf_data.jf_police_report;
      FOR r IN (
        SELECT report_id, correlation_id, agency_ref, status, sensitivity_tier, row_version
          FROM jf_data.jf_police_report
         ORDER BY report_id DESC
        OFFSET v_offset ROWS FETCH NEXT v_size ROWS ONLY
      ) LOOP
        v_idx := v_idx + 1;
        o_item_ids(v_idx) := r.report_id;
        o_corr_ids(v_idx) := r.correlation_id;
        o_titles(v_idx)   := r.agency_ref;
        o_statuses(v_idx) := r.status;
        o_tiers(v_idx)    := r.sensitivity_tier;
        o_versions(v_idx) := r.row_version;
      END LOOP;

    ELSIF jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_COUNSEL') = 'Y'
       OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_CROWN_SUP') = 'Y'
       OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_INTAKE') = 'Y' THEN
      SELECT COUNT(*) INTO o_total_count FROM jf_data.jf_prosecution_case;
      FOR r IN (
        SELECT case_id, correlation_id, assessment_status, prosecution_status, sensitivity_tier, row_version
          FROM jf_data.jf_prosecution_case
         ORDER BY case_id DESC
        OFFSET v_offset ROWS FETCH NEXT v_size ROWS ONLY
      ) LOOP
        v_idx := v_idx + 1;
        o_item_ids(v_idx) := r.case_id;
        o_corr_ids(v_idx) := r.correlation_id;
        o_titles(v_idx)   := r.correlation_id || ' (' || r.prosecution_status || ')';
        o_statuses(v_idx) := r.assessment_status;
        o_tiers(v_idx)    := r.sensitivity_tier;
        o_versions(v_idx) := r.row_version;
      END LOOP;

    ELSIF jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_REGISTRY') = 'Y'
       OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_SCHED') = 'Y'
       OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_COURT_CLERK') = 'Y' THEN
      SELECT COUNT(*) INTO o_total_count FROM jf_data.jf_court_file;
      FOR r IN (
        SELECT court_file_id, correlation_id, court_file_ref, status, sensitivity_tier, row_version
          FROM jf_data.jf_court_file
         ORDER BY court_file_id DESC
        OFFSET v_offset ROWS FETCH NEXT v_size ROWS ONLY
      ) LOOP
        v_idx := v_idx + 1;
        o_item_ids(v_idx) := r.court_file_id;
        o_corr_ids(v_idx) := r.correlation_id;
        o_titles(v_idx)   := r.court_file_ref;
        o_statuses(v_idx) := r.status;
        o_tiers(v_idx)    := r.sensitivity_tier;
        o_versions(v_idx) := r.row_version;
      END LOOP;

    ELSIF jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_RECORDS') = 'Y'
       OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_RECORDS_APPROVER') = 'Y' THEN
      SELECT COUNT(*) INTO o_total_count FROM jf_data.jf_record_hold;
      FOR r IN (
        SELECT hold_id, correlation_id, domain_entity_ref, status, row_version
          FROM jf_data.jf_record_hold
         ORDER BY hold_id DESC
        OFFSET v_offset ROWS FETCH NEXT v_size ROWS ONLY
      ) LOOP
        v_idx := v_idx + 1;
        o_item_ids(v_idx) := r.hold_id;
        o_corr_ids(v_idx) := r.correlation_id;
        o_titles(v_idx)   := r.domain_entity_ref;
        o_statuses(v_idx) := r.status;
        o_tiers(v_idx)    := 'P2';
        o_versions(v_idx) := r.row_version;
      END LOOP;
    END IF;

    o_row_count := v_idx;
  END list_work_queue_page;

  PROCEDURE list_my_cases_page(
    p_page        IN  NUMBER,
    p_page_size   IN  NUMBER,
    o_total_count OUT NUMBER,
    o_row_count   OUT NUMBER,
    o_case_ids    OUT jf_api.jf_types.t_num_tab,
    o_corr_ids    OUT jf_api.jf_types.t_vc2_tab,
    o_astatuses   OUT jf_api.jf_types.t_vc2_tab,
    o_pstatuses   OUT jf_api.jf_types.t_vc2_tab,
    o_tiers       OUT jf_api.jf_types.t_vc2_tab,
    o_versions    OUT jf_api.jf_types.t_num_tab
  ) IS
    v_user   VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid    NUMBER;
    v_page   PLS_INTEGER := GREATEST(TRUNC(NVL(p_page, 1)), 1);
    v_size   PLS_INTEGER := LEAST(GREATEST(TRUNC(NVL(p_page_size, 25)), 1), 100);
    v_offset PLS_INTEGER;
    v_idx    PLS_INTEGER := 0;
  BEGIN
    o_total_count := 0;
    o_row_count   := 0;
    v_offset      := (v_page - 1) * v_size;

    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL THEN
      RETURN;
    END IF;

    SELECT COUNT(*)
      INTO o_total_count
      FROM jf_data.jf_prosecution_case c
     WHERE jf_sec.jf_sec_pkg.has_active_assignment(v_pid, c.case_id) = 'Y';

    FOR r IN (
      SELECT c.case_id, c.correlation_id, c.assessment_status, c.prosecution_status,
             c.sensitivity_tier, c.row_version
        FROM jf_data.jf_prosecution_case c
       WHERE jf_sec.jf_sec_pkg.has_active_assignment(v_pid, c.case_id) = 'Y'
       ORDER BY c.case_id DESC
      OFFSET v_offset ROWS FETCH NEXT v_size ROWS ONLY
    ) LOOP
      v_idx := v_idx + 1;
      o_case_ids(v_idx)  := r.case_id;
      o_corr_ids(v_idx)  := r.correlation_id;
      o_astatuses(v_idx) := r.assessment_status;
      o_pstatuses(v_idx) := r.prosecution_status;
      o_tiers(v_idx)     := r.sensitivity_tier;
      o_versions(v_idx)  := r.row_version;
    END LOOP;

    o_row_count := v_idx;
  END list_my_cases_page;

  -- JF-SEC-011: KPI counts use the exact same VPD-filtered base predicates as list queries.
  PROCEDURE get_dashboard_metrics(
    o_queue_count  OUT NUMBER,
    o_active_count OUT NUMBER,
    o_waiting_cnt  OUT NUMBER,
    o_review_cnt   OUT NUMBER
  ) IS
    v_user VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid  NUMBER;
  BEGIN
    o_queue_count  := 0;
    o_active_count := 0;
    o_waiting_cnt  := 0;
    o_review_cnt   := 0;

    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL THEN
      RETURN;
    END IF;

    IF jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_POLICE') = 'Y'
       OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_POLICE_SUP') = 'Y' THEN
      SELECT COUNT(*),
             NVL(SUM(CASE WHEN status IN ('DRAFT','UNIT_REVIEW') THEN 1 ELSE 0 END), 0),
             NVL(SUM(CASE WHEN status = 'RETURNED' THEN 1 ELSE 0 END), 0),
             NVL(SUM(CASE WHEN status = 'UNIT_REVIEW' THEN 1 ELSE 0 END), 0)
        INTO o_queue_count, o_active_count, o_waiting_cnt, o_review_cnt
        FROM jf_data.jf_police_report;

    ELSIF jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_COUNSEL') = 'Y'
       OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_CROWN_SUP') = 'Y'
       OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_INTAKE') = 'Y' THEN
      SELECT COUNT(*),
             NVL(SUM(CASE WHEN assessment_status IN ('ASSIGNED','ASSESSING') THEN 1 ELSE 0 END), 0),
             NVL(SUM(CASE WHEN assessment_status = 'WAITING_INFORMATION' THEN 1 ELSE 0 END), 0),
             NVL(SUM(CASE WHEN assessment_status = 'REVIEW_REQUIRED' THEN 1 ELSE 0 END), 0)
        INTO o_queue_count, o_active_count, o_waiting_cnt, o_review_cnt
        FROM jf_data.jf_prosecution_case;

    ELSIF jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_REGISTRY') = 'Y'
       OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_SCHED') = 'Y'
       OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_COURT_CLERK') = 'Y' THEN
      SELECT COUNT(*),
             NVL(SUM(CASE WHEN status IN ('REGISTERED','PRE_HEARING','ACTIVE') THEN 1 ELSE 0 END), 0),
             NVL(SUM(CASE WHEN status = 'REGISTERED' THEN 1 ELSE 0 END), 0),
             0
        INTO o_queue_count, o_active_count, o_waiting_cnt, o_review_cnt
        FROM jf_data.jf_court_file;
    END IF;
  END get_dashboard_metrics;

  -- JF-XCTX-008: context-specific derived chevron states (done/current/waiting/unknown/todo); never leaks hidden domain statuses.
  PROCEDURE get_case_workspace(
    p_correlation_id IN  VARCHAR2,
    o_context_code   OUT VARCHAR2,
    o_stages         OUT VARCHAR2,
    o_states         OUT VARCHAR2,
    o_kpi_summary    OUT VARCHAR2,
    o_timeline_str   OUT VARCHAR2,
    o_allowed_acts   OUT VARCHAR2
  ) IS
    v_user     VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid      NUMBER;
    v_found    PLS_INTEGER := 0;
    v_status   VARCHAR2(40);
    v_doc_cnt  NUMBER := 0;
    v_buf      VARCHAR2(32000) := '';
    v_entry    VARCHAR2(600);
    v_cnt      PLS_INTEGER := 0;
  BEGIN
    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-002', 'WORKSPACE_NO_PRINCIPAL', 'WORKSPACE', 'GET_CASE_WORKSPACE', p_correlation_id);
    END IF;

    IF jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_POLICE') = 'Y'
       OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_POLICE_SUP') = 'Y' THEN
      o_context_code := 'POLICE';
      BEGIN
        SELECT r.status INTO v_status
          FROM jf_data.jf_police_report r
         WHERE r.correlation_id = p_correlation_id
         FETCH FIRST 1 ROWS ONLY;
        v_found := 1;
      EXCEPTION
        WHEN NO_DATA_FOUND THEN v_found := 0;
      END;
      IF v_found = 0 THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'WORKSPACE_POL_DENIED', 'WORKSPACE', 'GET_CASE_WORKSPACE', p_correlation_id);
      END IF;
      o_stages := 'Investigation|RCC Draft|Unit Review|Submitted|Crown Status|Court Status';
      o_states := CASE v_status
        WHEN 'DRAFT'        THEN 'done|current|todo|todo|unknown|unknown'
        WHEN 'UNIT_REVIEW'  THEN 'done|done|current|todo|unknown|unknown'
        WHEN 'RETURNED'     THEN 'done|current|waiting|todo|unknown|unknown'
        WHEN 'SUBMITTED'    THEN 'done|done|done|current|waiting|unknown'
        WHEN 'ACKNOWLEDGED' THEN 'done|done|done|done|unknown|unknown'
        ELSE                     'done|done|done|done|unknown|unknown'
      END;
      o_allowed_acts := 'REVISE_DRAFT,SUBMIT_REVIEW,RESPOND_INFO';

    ELSIF jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_COUNSEL') = 'Y'
       OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_CROWN_SUP') = 'Y'
       OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_INTAKE') = 'Y' THEN
      o_context_code := 'CROWN';
      BEGIN
        SELECT c.assessment_status INTO v_status
          FROM jf_data.jf_prosecution_case c
         WHERE c.correlation_id = p_correlation_id;
        v_found := 1;
      EXCEPTION
        WHEN NO_DATA_FOUND THEN v_found := 0;
      END;
      IF v_found = 0 THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-004', 'WORKSPACE_CWN_DENIED', 'WORKSPACE', 'GET_CASE_WORKSPACE', p_correlation_id);
      END IF;
      o_stages := 'Intake|Assessment|Waiting Info|Sup Review|Release|Court';
      o_states := CASE v_status
        WHEN 'ASSIGNED'            THEN 'done|current|todo|todo|todo|unknown'
        WHEN 'ASSESSING'           THEN 'done|current|todo|todo|todo|unknown'
        WHEN 'WAITING_INFORMATION' THEN 'done|done|waiting|todo|todo|unknown'
        WHEN 'REVIEW_REQUIRED'     THEN 'done|done|done|current|todo|unknown'
        WHEN 'REVISION_REQUIRED'   THEN 'done|current|done|waiting|todo|unknown'
        WHEN 'FINALIZED'           THEN 'done|done|done|done|current|unknown'
        ELSE                            'done|current|todo|todo|todo|unknown'
      END;
      o_allowed_acts := 'SAVE_ASSESSMENT,PROPOSE_DECISION,REQUEST_INFO,SUBMIT_REVIEW';

    ELSIF jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_REGISTRY') = 'Y'
       OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_SCHED') = 'Y'
       OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_COURT_CLERK') = 'Y' THEN
      o_context_code := 'COURT';
      BEGIN
        SELECT f.status INTO v_status
          FROM jf_data.jf_court_file f
         WHERE f.correlation_id = p_correlation_id;
        v_found := 1;
      EXCEPTION
        WHEN NO_DATA_FOUND THEN v_found := 0;
      END;
      IF v_found = 0 THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'WORKSPACE_CRT_DENIED', 'WORKSPACE', 'GET_CASE_WORKSPACE', p_correlation_id);
      END IF;
      o_stages := 'Receipt|Registered|Scheduled|Hearing|Disposition|Closed';
      o_states := CASE v_status
        WHEN 'REGISTERED'           THEN 'done|current|todo|todo|todo|todo'
        WHEN 'PRE_HEARING'          THEN 'done|done|current|todo|todo|todo'
        WHEN 'ACTIVE'               THEN 'done|done|done|current|todo|todo'
        WHEN 'DISPOSITION_RECORDED' THEN 'done|done|done|done|current|todo'
        WHEN 'ADMIN_CLOSED'         THEN 'done|done|done|done|done|done'
        ELSE                             'done|current|todo|todo|todo|todo'
      END;
      o_allowed_acts := 'SCHEDULE,RECORD_OUTCOME,CLOSE_FILE';

    ELSE
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'WORKSPACE_ROLE_DENIED', 'WORKSPACE', 'GET_CASE_WORKSPACE', p_correlation_id);
    END IF;

    SELECT COUNT(*) INTO v_doc_cnt
      FROM jf_data.jf_document d
     WHERE d.correlation_id = p_correlation_id;

    o_kpi_summary := 'DOCS=' || v_doc_cnt || '|STATUS=' || v_status;

    FOR e IN (
      SELECT w.wf_event_id,
             TO_CHAR(w.created_at, 'YYYY-MM-DD HH24:MI:SS') AS ts_str,
             NVL(p.display_name, 'SYSTEM') AS actor_name,
             w.aggregate_name,
             w.command_code || ' -> ' || w.to_status AS summary_txt
        FROM jf_sec.jf_workflow_event w
        LEFT JOIN jf_sec.jf_app_principal p ON p.principal_id = w.actor_principal_id
       WHERE w.correlation_id = p_correlation_id
       ORDER BY w.created_at DESC, w.wf_event_id DESC
       FETCH FIRST 40 ROWS ONLY
    ) LOOP
      v_entry := e.wf_event_id || '~'
                 || clean_tok(e.ts_str, 20) || '~'
                 || clean_tok(e.actor_name, 40) || '~'
                 || clean_tok(e.aggregate_name, 20) || '~'
                 || clean_tok(e.summary_txt, 120);
      IF v_cnt = 0 THEN
        v_buf := v_entry;
      ELSIF LENGTH(v_buf) + 1 + LENGTH(v_entry) <= 31500 THEN
        v_buf := v_buf || '|' || v_entry;
      ELSE
        EXIT;
      END IF;
      v_cnt := v_cnt + 1;
    END LOOP;

    o_timeline_str := v_buf;
  END get_case_workspace;

  -- JF-SEC-013: strict allowlist for Java PJC / Forms UI events.
  PROCEDURE handle_ui_action(
    p_target_id   IN  VARCHAR2,
    p_action_code IN  VARCHAR2,
    p_item_id     IN  NUMBER DEFAULT NULL,
    o_message     OUT VARCHAR2
  ) IS
    v_user VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid  NUMBER;
    v_act  VARCHAR2(40) := UPPER(TRIM(p_action_code));
  BEGIN
    IF v_act IS NULL OR v_act NOT IN ('OPEN_STAGE', 'SELECT_EVENT', 'SELECT_SLOT', 'OPEN_WORKSPACE', 'REFRESH') THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-013', 'UI_ACTION_NOT_ALLOWLISTED', 'UI_ACTION', v_act, p_target_id);
    END IF;

    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-002', 'UI_ACTION_NO_PRINCIPAL', 'UI_ACTION', v_act, p_target_id);
    END IF;

    o_message := 'OK:' || v_act || ':' || clean_tok(p_target_id, 60);
  END handle_ui_action;

END jf_queue_api;
/

-- =========================================================================
-- 7. JF_API.JF_POLICE_API
-- =========================================================================

CREATE OR REPLACE PACKAGE jf_api.jf_police_api AUTHID DEFINER AS
  PROCEDURE start_investigation(
    p_external_ref   IN  VARCHAR2,
    p_title_summary  IN  VARCHAR2,
    p_sensitivity    IN  VARCHAR2 DEFAULT 'P2',
    o_inv_id         OUT NUMBER,
    o_correlation_id OUT VARCHAR2
  );

  PROCEDURE prepare_report(
    p_inv_id         IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    o_new_version    OUT NUMBER
  );

  PROCEDURE close_investigation(
    p_inv_id         IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    p_reason_text    IN  VARCHAR2,
    o_new_version    OUT NUMBER
  );

  PROCEDURE reopen_investigation(
    p_inv_id         IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    p_reason_text    IN  VARCHAR2,
    o_new_version    OUT NUMBER
  );

  PROCEDURE create_rcc_draft(
    p_inv_id         IN  NUMBER,
    p_agency_ref     IN  VARCHAR2,
    p_narrative_text IN  VARCHAR2,
    o_report_id      OUT NUMBER,
    o_report_ver_id  OUT NUMBER
  );

  PROCEDURE revise_rcc_draft(
    p_report_id      IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    p_narrative_text IN  VARCHAR2,
    o_new_version    OUT NUMBER
  );

  PROCEDURE add_report_allegation(
    p_report_ver_id  IN  NUMBER,
    p_party_id       IN  NUMBER,
    p_allegation_cd  IN  VARCHAR2,
    p_desc_text      IN  VARCHAR2,
    o_ralleg_id      OUT NUMBER
  );

  PROCEDURE submit_unit_review(
    p_report_id      IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    o_new_version    OUT NUMBER
  );

  PROCEDURE return_draft(
    p_report_id      IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    p_reason_text    IN  VARCHAR2,
    o_new_version    OUT NUMBER
  );

  PROCEDURE certify_submit(
    p_report_id       IN  NUMBER,
    p_expected_ver    IN  NUMBER,
    p_idempotency_key IN  VARCHAR2,
    o_event_id        OUT NUMBER,
    o_new_version     OUT NUMBER
  );

  PROCEDURE supersede_with_new_revision(
    p_report_id       IN  NUMBER,
    p_expected_ver    IN  NUMBER,
    p_narrative_text  IN  VARCHAR2,
    o_new_ver_id      OUT NUMBER,
    o_new_version     OUT NUMBER
  );

  PROCEDURE respond_info_request(
    p_request_id      IN  NUMBER,
    p_response_text   IN  VARCHAR2,
    p_doc_ver_id      IN  NUMBER DEFAULT NULL,
    p_idempotency_key IN  VARCHAR2 DEFAULT NULL,
    o_response_id     OUT NUMBER,
    o_event_id        OUT NUMBER
  );

  PROCEDURE get_released_receipts(
    p_correlation_id IN  VARCHAR2,
    o_receipt_count  OUT NUMBER,
    o_latest_event   OUT VARCHAR2
  );
END jf_police_api;
/

CREATE OR REPLACE PACKAGE BODY jf_api.jf_police_api AS

  FUNCTION sha256_text(p_text IN VARCHAR2) RETURN VARCHAR2 IS
  BEGIN
    RETURN jf_api.jf_handoff_internal.compute_sha256(p_text);
  END sha256_text;

  -- Lock order helper: (1) principal -> (2) target unit/row validation
  FUNCTION require_police_principal(
    p_require_sup IN BOOLEAN,
    p_action      IN VARCHAR2,
    p_ref         IN VARCHAR2,
    o_user        OUT VARCHAR2,
    o_unit_id     OUT NUMBER,
    o_region_id   OUT NUMBER
  ) RETURN NUMBER IS
    v_pid    NUMBER;
    v_active CHAR(1);
    v_unit   VARCHAR2(40);
  BEGIN
    o_user := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    BEGIN
      SELECT p.principal_id, p.active_flag
        INTO v_pid, v_active
        FROM jf_sec.jf_app_principal p
       WHERE p.db_username = o_user
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(o_user, 'JF-SEC-002', 'POL_NO_PRINCIPAL', 'POLICE', p_action, p_ref);
    END;

    IF v_active != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(o_user, 'JF-SEC-006', 'POL_PRINCIPAL_INACTIVE', 'POLICE', p_action, p_ref);
    END IF;

    IF p_require_sup THEN
      IF jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_POLICE_SUP') != 'Y' THEN
        jf_sec.jf_sec_pkg.raise_public_denial(o_user, 'JF-SEC-003', 'POL_SUP_REQUIRED', 'POLICE', p_action, p_ref);
      END IF;
    ELSE
      IF jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_POLICE') != 'Y'
         AND jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_POLICE_SUP') != 'Y' THEN
        jf_sec.jf_sec_pkg.raise_public_denial(o_user, 'JF-SEC-003', 'POL_ROLE_REQUIRED', 'POLICE', p_action, p_ref);
      END IF;
    END IF;

    v_unit := jf_sec.jf_sec_pkg.get_principal_unit(v_pid);
    IF v_unit IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(o_user, 'JF-SEC-003', 'POL_NO_UNIT', 'POLICE', p_action, p_ref);
    END IF;

    SELECT u.org_unit_id, u.region_id
      INTO o_unit_id, o_region_id
      FROM jf_data.jf_org_unit u
     WHERE u.unit_code = v_unit;

    RETURN v_pid;
  END require_police_principal;

  PROCEDURE start_investigation(
    p_external_ref   IN  VARCHAR2,
    p_title_summary  IN  VARCHAR2,
    p_sensitivity    IN  VARCHAR2 DEFAULT 'P2',
    o_inv_id         OUT NUMBER,
    o_correlation_id OUT VARCHAR2
  ) IS
    v_user   VARCHAR2(128);
    v_pid    NUMBER;
    v_uid    NUMBER;
    v_rid    NUMBER;
    v_tier   VARCHAR2(4) := UPPER(TRIM(NVL(p_sensitivity, 'P2')));
  BEGIN
    SAVEPOINT sp_start_inv;
    v_pid := require_police_principal(FALSE, 'START_INVESTIGATION', p_external_ref, v_user, v_uid, v_rid);

    IF TRIM(p_external_ref) IS NULL OR TRIM(p_title_summary) IS NULL THEN
      RAISE_APPLICATION_ERROR(-20117, 'JF-POL-001: External reference and title summary are required');
    END IF;
    IF v_tier NOT IN ('P2', 'P3', 'P4') THEN
      RAISE_APPLICATION_ERROR(-20117, 'JF-POL-001: Invalid sensitivity tier');
    END IF;

    o_correlation_id := 'JF-' || SUBSTR(RAWTOHEX(SYS_GUID()), 1, 12);

    INSERT INTO jf_data.jf_police_investigation (
      correlation_id, region_id, org_unit_id, external_ref, title_summary, status, sensitivity_tier
    ) VALUES (
      o_correlation_id, v_rid, v_uid, TRIM(p_external_ref), TRIM(p_title_summary), 'OPEN', v_tier
    )
    RETURNING investigation_id INTO o_inv_id;

    INSERT INTO jf_sec.jf_workflow_event (
      correlation_id, aggregate_name, entity_id, from_status, to_status, command_code, entity_version, actor_principal_id
    ) VALUES (
      o_correlation_id, 'POLICE_INVESTIGATION', o_inv_id, NULL, 'OPEN', 'start_investigation', 1, v_pid
    );
  EXCEPTION
    WHEN DUP_VAL_ON_INDEX THEN
      ROLLBACK TO sp_start_inv;
      RAISE_APPLICATION_ERROR(-20117, 'JF-POL-001: Duplicate investigation external reference');
    WHEN OTHERS THEN
      ROLLBACK TO sp_start_inv;
      RAISE;
  END start_investigation;

  PROCEDURE prepare_report(
    p_inv_id         IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    o_new_version    OUT NUMBER
  ) IS
    v_user VARCHAR2(128);
    v_pid  NUMBER;
    v_uid  NUMBER;
    v_rid  NUMBER;
    v_ver  NUMBER;
    v_corr VARCHAR2(60);
    v_st   VARCHAR2(30);
  BEGIN
    SAVEPOINT sp_prep_rpt;
    v_pid := require_police_principal(FALSE, 'PREPARE_REPORT', TO_CHAR(p_inv_id), v_user, v_uid, v_rid);

    BEGIN
      SELECT i.row_version, i.correlation_id, i.status
        INTO v_ver, v_corr, v_st
        FROM jf_data.jf_police_investigation i
       WHERE i.investigation_id = p_inv_id
         AND i.org_unit_id = v_uid
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'INV_NOT_IN_UNIT', 'INVESTIGATION', 'PREPARE_REPORT', TO_CHAR(p_inv_id));
    END;

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale investigation version');
    END IF;

    UPDATE jf_data.jf_police_investigation
       SET status = 'REPORT_PREPARATION',
           row_version = row_version + 1
     WHERE investigation_id = p_inv_id
     RETURNING row_version INTO o_new_version;

    INSERT INTO jf_sec.jf_workflow_event (
      correlation_id, aggregate_name, entity_id, from_status, to_status, command_code, entity_version, actor_principal_id
    ) VALUES (
      v_corr, 'POLICE_INVESTIGATION', p_inv_id, v_st, 'REPORT_PREPARATION', 'prepare_report', o_new_version, v_pid
    );
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_prep_rpt;
      RAISE;
  END prepare_report;

  PROCEDURE close_investigation(
    p_inv_id         IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    p_reason_text    IN  VARCHAR2,
    o_new_version    OUT NUMBER
  ) IS
    v_user VARCHAR2(128);
    v_pid  NUMBER;
    v_uid  NUMBER;
    v_rid  NUMBER;
    v_ver  NUMBER;
    v_corr VARCHAR2(60);
    v_st   VARCHAR2(30);
  BEGIN
    SAVEPOINT sp_close_inv;
    v_pid := require_police_principal(TRUE, 'CLOSE_INVESTIGATION', TO_CHAR(p_inv_id), v_user, v_uid, v_rid);

    BEGIN
      SELECT i.row_version, i.correlation_id, i.status
        INTO v_ver, v_corr, v_st
        FROM jf_data.jf_police_investigation i
       WHERE i.investigation_id = p_inv_id
         AND i.org_unit_id = v_uid
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'INV_NOT_IN_UNIT', 'INVESTIGATION', 'CLOSE_INVESTIGATION', TO_CHAR(p_inv_id));
    END;

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale investigation version');
    END IF;
    IF TRIM(p_reason_text) IS NULL THEN
      RAISE_APPLICATION_ERROR(-20132, 'JF-REC-001: Closure reason is required');
    END IF;

    UPDATE jf_data.jf_police_investigation
       SET status = 'CLOSED',
           row_version = row_version + 1
     WHERE investigation_id = p_inv_id
     RETURNING row_version INTO o_new_version;

    -- JF-XCTX-002: independent domain closure (police only).
    INSERT INTO jf_data.jf_closure_event (
      correlation_id, owner_context, action_code, reason_text, actor_principal_id
    ) VALUES (
      v_corr, 'POLICE', 'CLOSE_INVESTIGATION', TRIM(p_reason_text), v_pid
    );

    INSERT INTO jf_sec.jf_workflow_event (
      correlation_id, aggregate_name, entity_id, from_status, to_status, command_code, entity_version, actor_principal_id
    ) VALUES (
      v_corr, 'POLICE_INVESTIGATION', p_inv_id, v_st, 'CLOSED', 'close_investigation', o_new_version, v_pid
    );
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_close_inv;
      RAISE;
  END close_investigation;

  PROCEDURE reopen_investigation(
    p_inv_id         IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    p_reason_text    IN  VARCHAR2,
    o_new_version    OUT NUMBER
  ) IS
    v_user VARCHAR2(128);
    v_pid  NUMBER;
    v_uid  NUMBER;
    v_rid  NUMBER;
    v_ver  NUMBER;
    v_corr VARCHAR2(60);
    v_st   VARCHAR2(30);
  BEGIN
    SAVEPOINT sp_reopen_inv;
    v_pid := require_police_principal(TRUE, 'REOPEN_INVESTIGATION', TO_CHAR(p_inv_id), v_user, v_uid, v_rid);

    BEGIN
      SELECT i.row_version, i.correlation_id, i.status
        INTO v_ver, v_corr, v_st
        FROM jf_data.jf_police_investigation i
       WHERE i.investigation_id = p_inv_id
         AND i.org_unit_id = v_uid
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'INV_NOT_IN_UNIT', 'INVESTIGATION', 'REOPEN_INVESTIGATION', TO_CHAR(p_inv_id));
    END;

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale investigation version');
    END IF;
    IF TRIM(p_reason_text) IS NULL THEN
      RAISE_APPLICATION_ERROR(-20132, 'JF-REC-001: Reopen reason is required');
    END IF;

    UPDATE jf_data.jf_police_investigation
       SET status = 'INVESTIGATING',
           row_version = row_version + 1
     WHERE investigation_id = p_inv_id
     RETURNING row_version INTO o_new_version;

    INSERT INTO jf_data.jf_closure_event (
      correlation_id, owner_context, action_code, reason_text, actor_principal_id
    ) VALUES (
      v_corr, 'POLICE', 'REOPEN_INVESTIGATION', TRIM(p_reason_text), v_pid
    );
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_reopen_inv;
      RAISE;
  END reopen_investigation;

  -- JF-POL-001: creates RCC draft; duplicate agency_ref per detachment rejected.
  PROCEDURE create_rcc_draft(
    p_inv_id         IN  NUMBER,
    p_agency_ref     IN  VARCHAR2,
    p_narrative_text IN  VARCHAR2,
    o_report_id      OUT NUMBER,
    o_report_ver_id  OUT NUMBER
  ) IS
    v_user VARCHAR2(128);
    v_pid  NUMBER;
    v_uid  NUMBER;
    v_rid  NUMBER;
    v_corr VARCHAR2(60);
    v_tier VARCHAR2(4);
    v_chk  VARCHAR2(64);
  BEGIN
    SAVEPOINT sp_create_rcc;
    v_pid := require_police_principal(FALSE, 'CREATE_RCC_DRAFT', p_agency_ref, v_user, v_uid, v_rid);

    IF TRIM(p_agency_ref) IS NULL OR TRIM(p_narrative_text) IS NULL THEN
      RAISE_APPLICATION_ERROR(-20117, 'JF-POL-001: Agency reference and narrative are required');
    END IF;

    BEGIN
      SELECT i.correlation_id, i.sensitivity_tier
        INTO v_corr, v_tier
        FROM jf_data.jf_police_investigation i
       WHERE i.investigation_id = p_inv_id
         AND i.org_unit_id = v_uid
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'INV_NOT_IN_UNIT', 'RCC_DRAFT', 'CREATE_RCC_DRAFT', TO_CHAR(p_inv_id));
    END;

    v_chk := sha256_text(TRIM(p_narrative_text));

    INSERT INTO jf_data.jf_police_report (
      investigation_id, correlation_id, region_id, org_unit_id, agency_ref, current_version, status, sensitivity_tier
    ) VALUES (
      p_inv_id, v_corr, v_rid, v_uid, TRIM(p_agency_ref), 1, 'DRAFT', v_tier
    )
    RETURNING report_id INTO o_report_id;

    INSERT INTO jf_data.jf_police_report_version (
      report_id, version_no, version_status, narrative_text, payload_checksum
    ) VALUES (
      o_report_id, 1, 'DRAFT', TRIM(p_narrative_text), v_chk
    )
    RETURNING report_version_id INTO o_report_ver_id;
  EXCEPTION
    WHEN DUP_VAL_ON_INDEX THEN
      ROLLBACK TO sp_create_rcc;
      RAISE_APPLICATION_ERROR(-20117, 'JF-POL-001: Duplicate agency reference in this unit');
    WHEN OTHERS THEN
      ROLLBACK TO sp_create_rcc;
      RAISE;
  END create_rcc_draft;

  -- JF-POL-002: only DRAFT versions may be edited.
  PROCEDURE revise_rcc_draft(
    p_report_id      IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    p_narrative_text IN  VARCHAR2,
    o_new_version    OUT NUMBER
  ) IS
    v_user VARCHAR2(128);
    v_pid  NUMBER;
    v_uid  NUMBER;
    v_rid  NUMBER;
    v_ver  NUMBER;
    v_cver NUMBER;
    v_st   VARCHAR2(30);
    v_chk  VARCHAR2(64);
  BEGIN
    SAVEPOINT sp_revise_rcc;
    v_pid := require_police_principal(FALSE, 'REVISE_RCC_DRAFT', TO_CHAR(p_report_id), v_user, v_uid, v_rid);

    BEGIN
      SELECT r.row_version, r.current_version, r.status
        INTO v_ver, v_cver, v_st
        FROM jf_data.jf_police_report r
       WHERE r.report_id = p_report_id
         AND r.org_unit_id = v_uid
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'RPT_NOT_IN_UNIT', 'RCC', 'REVISE_RCC_DRAFT', TO_CHAR(p_report_id));
    END;

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale report version');
    END IF;
    IF v_st NOT IN ('DRAFT', 'RETURNED') THEN
      RAISE_APPLICATION_ERROR(-20118, 'JF-POL-002: Submitted report version is immutable; create a new revision');
    END IF;

    v_chk := sha256_text(TRIM(p_narrative_text));

    UPDATE jf_data.jf_police_report_version
       SET narrative_text   = TRIM(p_narrative_text),
           payload_checksum = v_chk
     WHERE report_id = p_report_id
       AND version_no = v_cver
       AND version_status = 'DRAFT';

    IF SQL%ROWCOUNT = 0 THEN
      RAISE_APPLICATION_ERROR(-20118, 'JF-POL-002: Current report version is not editable');
    END IF;

    UPDATE jf_data.jf_police_report
       SET row_version = row_version + 1
     WHERE report_id = p_report_id
     RETURNING row_version INTO o_new_version;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_revise_rcc;
      RAISE;
  END revise_rcc_draft;

  PROCEDURE add_report_allegation(
    p_report_ver_id  IN  NUMBER,
    p_party_id       IN  NUMBER,
    p_allegation_cd  IN  VARCHAR2,
    p_desc_text      IN  VARCHAR2,
    o_ralleg_id      OUT NUMBER
  ) IS
    v_user VARCHAR2(128);
    v_pid  NUMBER;
    v_uid  NUMBER;
    v_rid  NUMBER;
    v_vst  VARCHAR2(30);
    v_rpt  NUMBER;
  BEGIN
    SAVEPOINT sp_add_ralleg;
    v_pid := require_police_principal(FALSE, 'ADD_REPORT_ALLEGATION', TO_CHAR(p_report_ver_id), v_user, v_uid, v_rid);

    BEGIN
      SELECT v.version_status, v.report_id
        INTO v_vst, v_rpt
        FROM jf_data.jf_police_report_version v
        JOIN jf_data.jf_police_report r ON r.report_id = v.report_id
       WHERE v.report_version_id = p_report_ver_id
         AND r.org_unit_id = v_uid;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-008', 'RVER_NOT_IN_UNIT', 'REPORT_VERSION', 'ADD_REPORT_ALLEGATION', TO_CHAR(p_report_ver_id));
    END;

    IF v_vst != 'DRAFT' THEN
      RAISE_APPLICATION_ERROR(-20118, 'JF-POL-002: Cannot add allegation to non-draft report version');
    END IF;

    INSERT INTO jf_data.jf_report_allegation (
      report_version_id, party_id, allegation_code, description_text
    ) VALUES (
      p_report_ver_id, p_party_id, UPPER(TRIM(p_allegation_cd)), TRIM(p_desc_text)
    )
    RETURNING report_allegation_id INTO o_ralleg_id;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_add_ralleg;
      RAISE;
  END add_report_allegation;

  PROCEDURE submit_unit_review(
    p_report_id      IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    o_new_version    OUT NUMBER
  ) IS
    v_user VARCHAR2(128);
    v_pid  NUMBER;
    v_uid  NUMBER;
    v_rid  NUMBER;
    v_ver  NUMBER;
    v_cver NUMBER;
    v_corr VARCHAR2(60);
    v_st   VARCHAR2(30);
  BEGIN
    SAVEPOINT sp_unit_rev;
    v_pid := require_police_principal(FALSE, 'SUBMIT_UNIT_REVIEW', TO_CHAR(p_report_id), v_user, v_uid, v_rid);

    BEGIN
      SELECT r.row_version, r.current_version, r.correlation_id, r.status
        INTO v_ver, v_cver, v_corr, v_st
        FROM jf_data.jf_police_report r
       WHERE r.report_id = p_report_id
         AND r.org_unit_id = v_uid
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'RPT_NOT_IN_UNIT', 'RCC', 'SUBMIT_UNIT_REVIEW', TO_CHAR(p_report_id));
    END;

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale report version');
    END IF;
    IF v_st NOT IN ('DRAFT', 'RETURNED') THEN
      RAISE_APPLICATION_ERROR(-20117, 'JF-POL-001: Report is not in DRAFT or RETURNED status');
    END IF;

    UPDATE jf_data.jf_police_report_version
       SET version_status = 'UNIT_REVIEW'
     WHERE report_id = p_report_id
       AND version_no = v_cver;

    UPDATE jf_data.jf_police_report
       SET status = 'UNIT_REVIEW',
           row_version = row_version + 1
     WHERE report_id = p_report_id
     RETURNING row_version INTO o_new_version;

    INSERT INTO jf_sec.jf_workflow_event (
      correlation_id, aggregate_name, entity_id, from_status, to_status, command_code, entity_version, actor_principal_id
    ) VALUES (
      v_corr, 'POLICE_REPORT', p_report_id, v_st, 'UNIT_REVIEW', 'submit_unit_review', o_new_version, v_pid
    );
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_unit_rev;
      RAISE;
  END submit_unit_review;

  PROCEDURE return_draft(
    p_report_id      IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    p_reason_text    IN  VARCHAR2,
    o_new_version    OUT NUMBER
  ) IS
    v_user VARCHAR2(128);
    v_pid  NUMBER;
    v_uid  NUMBER;
    v_rid  NUMBER;
    v_ver  NUMBER;
    v_cver NUMBER;
    v_corr VARCHAR2(60);
    v_st   VARCHAR2(30);
  BEGIN
    SAVEPOINT sp_ret_draft;
    v_pid := require_police_principal(TRUE, 'RETURN_DRAFT', TO_CHAR(p_report_id), v_user, v_uid, v_rid);

    BEGIN
      SELECT r.row_version, r.current_version, r.correlation_id, r.status
        INTO v_ver, v_cver, v_corr, v_st
        FROM jf_data.jf_police_report r
       WHERE r.report_id = p_report_id
         AND r.org_unit_id = v_uid
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'RPT_NOT_IN_UNIT', 'RCC', 'RETURN_DRAFT', TO_CHAR(p_report_id));
    END;

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale report version');
    END IF;
    IF TRIM(p_reason_text) IS NULL THEN
      RAISE_APPLICATION_ERROR(-20117, 'JF-POL-001: Return reason is required');
    END IF;

    UPDATE jf_data.jf_police_report_version
       SET version_status = 'RETURNED'
     WHERE report_id = p_report_id
       AND version_no = v_cver;

    UPDATE jf_data.jf_police_report
       SET status = 'RETURNED',
           row_version = row_version + 1
     WHERE report_id = p_report_id
     RETURNING row_version INTO o_new_version;

    INSERT INTO jf_sec.jf_workflow_event (
      correlation_id, aggregate_name, entity_id, from_status, to_status, command_code, entity_version, actor_principal_id
    ) VALUES (
      v_corr, 'POLICE_REPORT', p_report_id, v_st, 'RETURNED', 'return_draft', o_new_version, v_pid
    );
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_ret_draft;
      RAISE;
  END return_draft;

  -- JF-POL-001, JF-POL-002, JF-TXN-001, JF-TXN-003: JFR_POLICE_SUP certifies and emits RCC_SUBMITTED.
  PROCEDURE certify_submit(
    p_report_id       IN  NUMBER,
    p_expected_ver    IN  NUMBER,
    p_idempotency_key IN  VARCHAR2,
    o_event_id        OUT NUMBER,
    o_new_version     OUT NUMBER
  ) IS
    v_user   VARCHAR2(128);
    v_pid    NUMBER;
    v_uid    NUMBER;
    v_rid    NUMBER;
    v_ver    NUMBER;
    v_cver   NUMBER;
    v_corr   VARCHAR2(60);
    v_st     VARCHAR2(30);
    v_rverid NUMBER;
    v_chk    VARCHAR2(64);
    v_acnt   PLS_INTEGER;
    v_dedup  VARCHAR2(1);
  BEGIN
    SAVEPOINT sp_cert_sub;
    v_pid := require_police_principal(TRUE, 'CERTIFY_SUBMIT', TO_CHAR(p_report_id), v_user, v_uid, v_rid);

    BEGIN
      SELECT r.row_version, r.current_version, r.correlation_id, r.status
        INTO v_ver, v_cver, v_corr, v_st
        FROM jf_data.jf_police_report r
       WHERE r.report_id = p_report_id
         AND r.org_unit_id = v_uid
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'RPT_NOT_IN_UNIT', 'RCC', 'CERTIFY_SUBMIT', TO_CHAR(p_report_id));
    END;

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale report version');
    END IF;
    IF v_st NOT IN ('DRAFT', 'UNIT_REVIEW') THEN
      RAISE_APPLICATION_ERROR(-20118, 'JF-POL-002: Report version is already submitted or closed');
    END IF;

    SELECT v.report_version_id, v.payload_checksum
      INTO v_rverid, v_chk
      FROM jf_data.jf_police_report_version v
     WHERE v.report_id = p_report_id
       AND v.version_no = v_cver;

    SELECT COUNT(*) INTO v_acnt
      FROM jf_data.jf_report_allegation a
     WHERE a.report_version_id = v_rverid;

    IF v_acnt = 0 THEN
      RAISE_APPLICATION_ERROR(-20117, 'JF-POL-001: At least one allegation is required before certification');
    END IF;

    UPDATE jf_data.jf_police_report_version
       SET version_status = 'SUBMITTED',
           submitted_by   = v_pid,
           submitted_at   = SYSTIMESTAMP
     WHERE report_version_id = v_rverid;

    UPDATE jf_data.jf_police_report
       SET status      = 'SUBMITTED',
           row_version = row_version + 1
     WHERE report_id = p_report_id
     RETURNING row_version INTO o_new_version;

    jf_api.jf_handoff_internal.emit_outbox_event(
      p_event_type        => 'RCC_SUBMITTED',
      p_correlation_id    => v_corr,
      p_entity_id         => p_report_id,
      p_entity_version    => v_cver,
      p_producer_context  => 'POLICE',
      p_recipient_context => 'CROWN',
      p_actor_pid         => v_pid,
      p_idempotency_key   => NVL(p_idempotency_key, 'RCC-SUB-' || p_report_id || '-V' || v_cver),
      p_payload_text      => v_corr || '|' || p_report_id || '|V' || v_cver || '|' || v_chk,
      p_release_class     => 'RCC_SUBMISSION',
      o_event_id          => o_event_id,
      o_dedup_hit         => v_dedup
    );

    INSERT INTO jf_sec.jf_workflow_event (
      correlation_id, aggregate_name, entity_id, from_status, to_status, command_code, entity_version, actor_principal_id
    ) VALUES (
      v_corr, 'POLICE_REPORT', p_report_id, v_st, 'SUBMITTED', 'certify_submit', o_new_version, v_pid
    );
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_cert_sub;
      RAISE;
  END certify_submit;

  -- JF-POL-002: supersedes prior submitted version by creating a brand-new DRAFT version_no+1.
  PROCEDURE supersede_with_new_revision(
    p_report_id       IN  NUMBER,
    p_expected_ver    IN  NUMBER,
    p_narrative_text  IN  VARCHAR2,
    o_new_ver_id      OUT NUMBER,
    o_new_version     OUT NUMBER
  ) IS
    v_user VARCHAR2(128);
    v_pid  NUMBER;
    v_uid  NUMBER;
    v_rid  NUMBER;
    v_ver  NUMBER;
    v_cver NUMBER;
    v_corr VARCHAR2(60);
    v_nver NUMBER;
    v_chk  VARCHAR2(64);
  BEGIN
    SAVEPOINT sp_sup_rev;
    v_pid := require_police_principal(FALSE, 'SUPERSEDE_REVISION', TO_CHAR(p_report_id), v_user, v_uid, v_rid);

    BEGIN
      SELECT r.row_version, r.current_version, r.correlation_id
        INTO v_ver, v_cver, v_corr
        FROM jf_data.jf_police_report r
       WHERE r.report_id = p_report_id
         AND r.org_unit_id = v_uid
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'RPT_NOT_IN_UNIT', 'RCC', 'SUPERSEDE_REVISION', TO_CHAR(p_report_id));
    END;

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale report version');
    END IF;

    UPDATE jf_data.jf_police_report_version
       SET version_status = 'SUPERSEDED'
     WHERE report_id = p_report_id
       AND version_no = v_cver
       AND version_status IN ('SUBMITTED', 'RETURNED', 'ACKNOWLEDGED');

    v_nver := v_cver + 1;
    v_chk  := sha256_text(TRIM(p_narrative_text));
    INSERT INTO jf_data.jf_police_report_version (
      report_id, version_no, version_status, narrative_text, payload_checksum
    ) VALUES (
      p_report_id, v_nver, 'DRAFT', TRIM(p_narrative_text), v_chk
    )
    RETURNING report_version_id INTO o_new_ver_id;

    UPDATE jf_data.jf_police_report
       SET current_version = v_nver,
           status          = 'DRAFT',
           row_version     = row_version + 1
     WHERE report_id = p_report_id
     RETURNING row_version INTO o_new_version;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_sup_rev;
      RAISE;
  END supersede_with_new_revision;

  -- JF-CWN-002: police respond to open info request and emit INFORMATION_RESPONSE (cannot close request).
  PROCEDURE respond_info_request(
    p_request_id      IN  NUMBER,
    p_response_text   IN  VARCHAR2,
    p_doc_ver_id      IN  NUMBER DEFAULT NULL,
    p_idempotency_key IN  VARCHAR2 DEFAULT NULL,
    o_response_id     OUT NUMBER,
    o_event_id        OUT NUMBER
  ) IS
    v_user VARCHAR2(128);
    v_pid  NUMBER;
    v_uid  NUMBER;
    v_rid  NUMBER;
    v_corr VARCHAR2(60);
    v_st   VARCHAR2(24);
  BEGIN
    SAVEPOINT sp_resp_info;
    v_pid := require_police_principal(FALSE, 'RESPOND_INFO_REQUEST', TO_CHAR(p_request_id), v_user, v_uid, v_rid);

    BEGIN
      SELECT q.correlation_id, q.status
        INTO v_corr, v_st
        FROM jf_data.jf_information_request q
        JOIN jf_data.jf_police_report_version v ON v.report_version_id = q.report_version_id
        JOIN jf_data.jf_police_report r ON r.report_id = v.report_id
       WHERE q.request_id = p_request_id
         AND r.org_unit_id = v_uid
       FOR UPDATE OF q.status WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-008', 'INFO_REQ_NOT_IN_UNIT', 'INFO_REQUEST', 'RESPOND_INFO_REQUEST', TO_CHAR(p_request_id));
    END;

    IF v_st = 'CLOSED' THEN
      RAISE_APPLICATION_ERROR(-20121, 'JF-CWN-002: Information request is already closed');
    END IF;

    INSERT INTO jf_data.jf_information_response (
      request_id, response_text, document_version_id, responded_by
    ) VALUES (
      p_request_id, TRIM(p_response_text), p_doc_ver_id, v_pid
    )
    RETURNING response_id INTO o_response_id;

    UPDATE jf_data.jf_information_request
       SET status      = 'ANSWER_RECEIVED',
           row_version = row_version + 1
     WHERE request_id = p_request_id;

    jf_api.jf_handoff_internal.apply_clarification_response(
      p_correlation_id  => v_corr,
      p_request_id      => p_request_id,
      p_entity_version  => o_response_id,
      p_actor_pid       => v_pid,
      p_idempotency_key => NVL(p_idempotency_key, 'INFO-RESP-' || o_response_id),
      p_payload_text    => v_corr || '|' || p_request_id || '|' || TRIM(p_response_text),
      o_event_id        => o_event_id
    );
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_resp_info;
      RAISE;
  END respond_info_request;

  PROCEDURE get_released_receipts(
    p_correlation_id IN  VARCHAR2,
    o_receipt_count  OUT NUMBER,
    o_latest_event   OUT VARCHAR2
  ) IS
    v_user VARCHAR2(128);
    v_pid  NUMBER;
    v_uid  NUMBER;
    v_rid  NUMBER;
    v_chk  PLS_INTEGER;
  BEGIN
    v_pid := require_police_principal(FALSE, 'GET_RELEASED_RECEIPTS', p_correlation_id, v_user, v_uid, v_rid);

    SELECT COUNT(*) INTO v_chk
      FROM jf_data.jf_police_report r
     WHERE r.correlation_id = p_correlation_id
       AND r.org_unit_id = v_uid;
    IF v_chk = 0 THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'RECEIPT_NOT_IN_UNIT', 'RECEIPT', 'GET_RELEASED_RECEIPTS', p_correlation_id);
    END IF;

    SELECT COUNT(*) INTO o_receipt_count
      FROM jf_data.jf_outbox_event e
     WHERE e.correlation_id = p_correlation_id
       AND e.recipient_context = 'POLICE';

    BEGIN
      SELECT e.event_type INTO o_latest_event
        FROM jf_data.jf_outbox_event e
       WHERE e.correlation_id = p_correlation_id
         AND e.recipient_context = 'POLICE'
       ORDER BY e.created_at DESC, e.event_id DESC
       FETCH FIRST 1 ROWS ONLY;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        o_latest_event := 'NONE';
    END;
  END get_released_receipts;

END jf_police_api;
/

-- =========================================================================
-- 8. JF_API.JF_CROWN_API
-- =========================================================================

CREATE OR REPLACE PACKAGE jf_api.jf_crown_api AUTHID DEFINER AS
  PROCEDURE begin_triage(
    p_case_id        IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    o_new_version    OUT NUMBER
  );

  PROCEDURE return_for_correction(
    p_case_id         IN  NUMBER,
    p_expected_ver    IN  NUMBER,
    p_reason_text     IN  VARCHAR2,
    p_idempotency_key IN  VARCHAR2 DEFAULT NULL,
    o_event_id        OUT NUMBER,
    o_new_version     OUT NUMBER
  );

  PROCEDURE accept_and_route(
    p_case_id            IN  NUMBER,
    p_expected_ver       IN  NUMBER,
    p_target_counsel_pid IN  NUMBER,
    p_reason_text        IN  VARCHAR2,
    o_assignment_id      OUT NUMBER,
    o_new_version        OUT NUMBER
  );

  PROCEDURE start_assessment(
    p_case_id        IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    o_new_version    OUT NUMBER
  );

  PROCEDURE save_assessment_version(
    p_case_id          IN  NUMBER,
    p_expected_ver     IN  NUMBER,
    p_restricted_notes IN  VARCHAR2,
    o_aver_id          OUT NUMBER,
    o_new_version      OUT NUMBER
  );

  PROCEDURE propose_allegation_decision(
    p_allegation_id    IN  NUMBER,
    p_aver_id          IN  NUMBER,
    p_decision_status  IN  VARCHAR2,
    p_reason_code      IN  VARCHAR2,
    p_reason_text      IN  VARCHAR2,
    p_review_required  IN  VARCHAR2 DEFAULT 'N',
    o_decision_id      OUT NUMBER
  );

  PROCEDURE request_information(
    p_case_id          IN  NUMBER,
    p_report_ver_id    IN  NUMBER,
    p_prompt_text      IN  VARCHAR2,
    p_due_at           IN  TIMESTAMP DEFAULT NULL,
    o_request_id       OUT NUMBER
  );

  PROCEDURE review_and_close_info_request(
    p_request_id       IN  NUMBER,
    o_status           OUT VARCHAR2
  );

  PROCEDURE submit_for_review(
    p_case_id          IN  NUMBER,
    p_expected_ver     IN  NUMBER,
    o_new_version      OUT NUMBER
  );

  PROCEDURE finalize_if_no_review_required(
    p_case_id          IN  NUMBER,
    p_expected_ver     IN  NUMBER,
    o_new_version      OUT NUMBER
  );

  PROCEDURE record_alternative_task(
    p_case_id          IN  NUMBER,
    p_title_summary    IN  VARCHAR2,
    o_task_id          OUT NUMBER
  );

  PROCEDURE complete_alternative_task(
    p_task_id          IN  NUMBER,
    p_expected_ver     IN  NUMBER,
    o_new_version      OUT NUMBER
  );

  PROCEDURE begin_prosecution(
    p_case_id          IN  NUMBER,
    p_expected_ver     IN  NUMBER,
    o_new_version      OUT NUMBER
  );

  PROCEDURE start_prosecution_work(
    p_case_id          IN  NUMBER,
    p_expected_ver     IN  NUMBER,
    o_new_version      OUT NUMBER
  );

  PROCEDURE initiate_reassessment(
    p_case_id          IN  NUMBER,
    p_expected_ver     IN  NUMBER,
    p_reason_text      IN  VARCHAR2,
    o_new_aver_id      OUT NUMBER,
    o_new_version      OUT NUMBER
  );

  PROCEDURE close_prosecution(
    p_case_id          IN  NUMBER,
    p_expected_ver     IN  NUMBER,
    p_reason_text      IN  VARCHAR2,
    o_new_version      OUT NUMBER
  );

  PROCEDURE get_assessment_view(
    p_case_id          IN  NUMBER,
    o_corr_id          OUT VARCHAR2,
    o_astatus          OUT VARCHAR2,
    o_pstatus          OUT VARCHAR2,
    o_tier             OUT VARCHAR2,
    o_restricted_notes OUT VARCHAR2,
    o_version          OUT NUMBER
  );
END jf_crown_api;
/

CREATE OR REPLACE PACKAGE BODY jf_api.jf_crown_api AS

  FUNCTION lock_caller(p_action IN VARCHAR2, p_ref IN VARCHAR2, o_user OUT VARCHAR2) RETURN NUMBER IS
    v_pid    NUMBER;
    v_active CHAR(1);
  BEGIN
    o_user := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    BEGIN
      SELECT p.principal_id, p.active_flag
        INTO v_pid, v_active
        FROM jf_sec.jf_app_principal p
       WHERE p.db_username = o_user
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(o_user, 'JF-SEC-002', 'CWN_NO_PRINCIPAL', 'CROWN', p_action, p_ref);
    END;
    IF v_active != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(o_user, 'JF-SEC-006', 'CWN_PRINCIPAL_INACTIVE', 'CROWN', p_action, p_ref);
    END IF;
    RETURN v_pid;
  END lock_caller;

  -- ADR-006: lock (1) principal -> (2) assignment -> (3) case
  PROCEDURE lock_assigned_case(
    p_pid      IN  NUMBER,
    p_user     IN  VARCHAR2,
    p_case_id  IN  NUMBER,
    p_action   IN  VARCHAR2,
    o_corr     OUT VARCHAR2,
    o_tier     OUT VARCHAR2,
    o_ver      OUT NUMBER,
    o_astat    OUT VARCHAR2,
    o_pstat    OUT VARCHAR2
  ) IS
    v_a_active CHAR(1);
  BEGIN
    IF jf_sec.jf_sec_pkg.has_role(p_pid, 'JFR_COUNSEL') != 'Y'
       AND jf_sec.jf_sec_pkg.has_role(p_pid, 'JFR_CROWN_SUP') != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(p_user, 'JF-SEC-003', 'CWN_ROLE_REQUIRED', 'CASE', p_action, TO_CHAR(p_case_id));
    END IF;

    BEGIN
      SELECT a.active_flag
        INTO v_a_active
        FROM jf_sec.jf_case_assignment a
       WHERE a.case_id = p_case_id
         AND a.assignee_id = p_pid
         AND a.active_flag = 'Y'
         AND (a.valid_to IS NULL OR a.valid_to > SYSTIMESTAMP)
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        IF jf_sec.jf_sec_pkg.has_role(p_pid, 'JFR_CROWN_SUP') != 'Y' THEN
          jf_sec.jf_sec_pkg.raise_public_denial(p_user, 'JF-SEC-004', 'CWN_NOT_ASSIGNED', 'CASE', p_action, TO_CHAR(p_case_id));
        END IF;
    END;

    BEGIN
      SELECT c.correlation_id, c.sensitivity_tier, c.row_version, c.assessment_status, c.prosecution_status
        INTO o_corr, o_tier, o_ver, o_astat, o_pstat
        FROM jf_data.jf_prosecution_case c
       WHERE c.case_id = p_case_id
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(p_user, 'JF-SEC-004', 'CWN_CASE_NOT_VISIBLE', 'CASE', p_action, TO_CHAR(p_case_id));
    END;

    -- JF-SEC-005: P4 sealed always requires explicit grant.
    IF o_tier = 'P4' AND jf_sec.jf_sec_pkg.can_access_p4_sealed(p_pid, o_corr) != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(p_user, 'JF-SEC-005', 'CWN_P4_GRANT_REQUIRED', 'CASE', p_action, o_corr);
    END IF;
  END lock_assigned_case;

  -- JF-INT-001: intake clerk triage
  PROCEDURE begin_triage(
    p_case_id        IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    o_new_version    OUT NUMBER
  ) IS
    v_user VARCHAR2(128);
    v_pid  NUMBER;
    v_ver  NUMBER;
    v_corr VARCHAR2(60);
  BEGIN
    SAVEPOINT sp_triage;
    v_pid := lock_caller('BEGIN_TRIAGE', TO_CHAR(p_case_id), v_user);
    IF jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_INTAKE') != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'INTAKE_REQUIRED', 'INTAKE', 'BEGIN_TRIAGE', TO_CHAR(p_case_id));
    END IF;

    BEGIN
      SELECT i.row_version, c.correlation_id
        INTO v_ver, v_corr
        FROM jf_data.jf_crown_intake i
        JOIN jf_data.jf_prosecution_case c ON c.case_id = i.case_id
       WHERE i.case_id = p_case_id
       FOR UPDATE OF i.status WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'INTAKE_NOT_IN_REGION', 'INTAKE', 'BEGIN_TRIAGE', TO_CHAR(p_case_id));
    END;

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale intake version');
    END IF;

    UPDATE jf_data.jf_crown_intake
       SET status = 'TRIAGE', decided_by = v_pid, decided_at = SYSTIMESTAMP, row_version = row_version + 1
     WHERE case_id = p_case_id
     RETURNING row_version INTO o_new_version;

    INSERT INTO jf_sec.jf_workflow_event (
      correlation_id, aggregate_name, entity_id, from_status, to_status, command_code, entity_version, actor_principal_id
    ) VALUES (
      v_corr, 'CROWN_INTAKE', p_case_id, 'RECEIVED', 'TRIAGE', 'begin_triage', o_new_version, v_pid
    );
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_triage;
      RAISE;
  END begin_triage;

  PROCEDURE return_for_correction(
    p_case_id         IN  NUMBER,
    p_expected_ver    IN  NUMBER,
    p_reason_text     IN  VARCHAR2,
    p_idempotency_key IN  VARCHAR2 DEFAULT NULL,
    o_event_id        OUT NUMBER,
    o_new_version     OUT NUMBER
  ) IS
    v_user VARCHAR2(128);
    v_pid  NUMBER;
    v_ver  NUMBER;
    v_corr VARCHAR2(60);
  BEGIN
    SAVEPOINT sp_int_ret;
    v_pid := lock_caller('RETURN_FOR_CORRECTION', TO_CHAR(p_case_id), v_user);
    IF jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_INTAKE') != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'INTAKE_REQUIRED', 'INTAKE', 'RETURN_FOR_CORRECTION', TO_CHAR(p_case_id));
    END IF;
    IF TRIM(p_reason_text) IS NULL THEN
      RAISE_APPLICATION_ERROR(-20119, 'JF-INT-001: Return reason is required');
    END IF;

    BEGIN
      SELECT i.row_version, c.correlation_id
        INTO v_ver, v_corr
        FROM jf_data.jf_crown_intake i
        JOIN jf_data.jf_prosecution_case c ON c.case_id = i.case_id
       WHERE i.case_id = p_case_id
       FOR UPDATE OF i.status WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'INTAKE_NOT_IN_REGION', 'INTAKE', 'RETURN_FOR_CORRECTION', TO_CHAR(p_case_id));
    END;

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale intake version');
    END IF;

    UPDATE jf_data.jf_crown_intake
       SET status = 'RETURNED', reason_text = TRIM(p_reason_text),
           decided_by = v_pid, decided_at = SYSTIMESTAMP, row_version = row_version + 1
     WHERE case_id = p_case_id
     RETURNING row_version INTO o_new_version;

    jf_api.jf_handoff_internal.apply_validated_return(
      p_event_id          => NULL,
      p_correlation_id    => v_corr,
      p_entity_id         => p_case_id,
      p_entity_version    => o_new_version,
      p_producer_context  => 'CROWN',
      p_recipient_context => 'POLICE',
      p_actor_pid         => v_pid,
      p_idempotency_key   => NVL(p_idempotency_key, 'INT-RET-' || p_case_id || '-V' || o_new_version),
      p_reason_text       => TRIM(p_reason_text),
      o_outbox_event_id   => o_event_id
    );
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_int_ret;
      RAISE;
  END return_for_correction;

  -- JF-INT-001: mandatory reason and target must be active JFR_COUNSEL in the same region.
  PROCEDURE accept_and_route(
    p_case_id            IN  NUMBER,
    p_expected_ver       IN  NUMBER,
    p_target_counsel_pid IN  NUMBER,
    p_reason_text        IN  VARCHAR2,
    o_assignment_id      OUT NUMBER,
    o_new_version        OUT NUMBER
  ) IS
    v_user   VARCHAR2(128);
    v_pid    NUMBER;
    v_ver    NUMBER;
    v_corr   VARCHAR2(60);
    v_reg_id NUMBER;
    v_reg_cd VARCHAR2(30);
    v_treg   VARCHAR2(30);
  BEGIN
    SAVEPOINT sp_int_route;
    v_pid := lock_caller('ACCEPT_AND_ROUTE', TO_CHAR(p_case_id), v_user);
    IF jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_INTAKE') != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'INTAKE_REQUIRED', 'INTAKE', 'ACCEPT_AND_ROUTE', TO_CHAR(p_case_id));
    END IF;
    IF TRIM(p_reason_text) IS NULL THEN
      RAISE_APPLICATION_ERROR(-20119, 'JF-INT-001: Routing reason is required');
    END IF;

    BEGIN
      SELECT i.row_version, c.correlation_id, c.region_id, r.region_code
        INTO v_ver, v_corr, v_reg_id, v_reg_cd
        FROM jf_data.jf_crown_intake i
        JOIN jf_data.jf_prosecution_case c ON c.case_id = i.case_id
        JOIN jf_data.jf_region r ON r.region_id = c.region_id
       WHERE i.case_id = p_case_id
       FOR UPDATE OF i.status WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'INTAKE_NOT_IN_REGION', 'INTAKE', 'ACCEPT_AND_ROUTE', TO_CHAR(p_case_id));
    END;

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale intake version');
    END IF;

    v_treg := jf_sec.jf_sec_pkg.get_principal_region(p_target_counsel_pid);
    IF jf_sec.jf_sec_pkg.has_role(p_target_counsel_pid, 'JFR_COUNSEL') != 'Y'
       OR v_treg IS NULL OR v_treg != v_reg_cd THEN
      RAISE_APPLICATION_ERROR(-20119, 'JF-INT-001: Target must be an active JFR_COUNSEL in the same region');
    END IF;

    UPDATE jf_data.jf_crown_intake
       SET status = 'ROUTED', reason_text = TRIM(p_reason_text),
           decided_by = v_pid, decided_at = SYSTIMESTAMP, row_version = row_version + 1
     WHERE case_id = p_case_id
     RETURNING row_version INTO o_new_version;

    INSERT INTO jf_sec.jf_case_assignment (
      case_id, assignee_id, assigned_by, assignment_role, active_flag
    ) VALUES (
      p_case_id, p_target_counsel_pid, v_pid, 'PRIMARY_COUNSEL', 'Y'
    )
    RETURNING assignment_id INTO o_assignment_id;

    INSERT INTO jf_sec.jf_workflow_event (
      correlation_id, aggregate_name, entity_id, from_status, to_status, command_code, entity_version, actor_principal_id
    ) VALUES (
      v_corr, 'CROWN_INTAKE', p_case_id, 'TRIAGE', 'ROUTED', 'accept_and_route', o_new_version, v_pid
    );
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_int_route;
      RAISE;
  END accept_and_route;

  PROCEDURE start_assessment(
    p_case_id        IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    o_new_version    OUT NUMBER
  ) IS
    v_user  VARCHAR2(128);
    v_pid   NUMBER;
    v_corr  VARCHAR2(60);
    v_tier  VARCHAR2(4);
    v_ver   NUMBER;
    v_astat VARCHAR2(30);
    v_pstat VARCHAR2(30);
  BEGIN
    SAVEPOINT sp_start_assess;
    v_pid := lock_caller('START_ASSESSMENT', TO_CHAR(p_case_id), v_user);
    lock_assigned_case(v_pid, v_user, p_case_id, 'START_ASSESSMENT', v_corr, v_tier, v_ver, v_astat, v_pstat);

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale case version');
    END IF;

    UPDATE jf_data.jf_prosecution_case
       SET assessment_status = 'ASSESSING', row_version = row_version + 1
     WHERE case_id = p_case_id
     RETURNING row_version INTO o_new_version;

    INSERT INTO jf_sec.jf_workflow_event (
      correlation_id, aggregate_name, entity_id, from_status, to_status, command_code, entity_version, actor_principal_id
    ) VALUES (
      v_corr, 'PROSECUTION_CASE', p_case_id, v_astat, 'ASSESSING', 'start_assessment', o_new_version, v_pid
    );
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_start_assess;
      RAISE;
  END start_assessment;

  -- JF-TXN-002: optimistic locking on case row_version + new assessment version row.
  PROCEDURE save_assessment_version(
    p_case_id          IN  NUMBER,
    p_expected_ver     IN  NUMBER,
    p_restricted_notes IN  VARCHAR2,
    o_aver_id          OUT NUMBER,
    o_new_version      OUT NUMBER
  ) IS
    v_user  VARCHAR2(128);
    v_pid   NUMBER;
    v_corr  VARCHAR2(60);
    v_tier  VARCHAR2(4);
    v_ver   NUMBER;
    v_astat VARCHAR2(30);
    v_pstat VARCHAR2(30);
    v_vno   NUMBER;
  BEGIN
    SAVEPOINT sp_save_aver;
    v_pid := lock_caller('SAVE_ASSESSMENT_VERSION', TO_CHAR(p_case_id), v_user);
    lock_assigned_case(v_pid, v_user, p_case_id, 'SAVE_ASSESSMENT_VERSION', v_corr, v_tier, v_ver, v_astat, v_pstat);

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale case version; refresh and retry');
    END IF;

    SELECT NVL(MAX(v.version_no), 0) + 1
      INTO v_vno
      FROM jf_data.jf_assessment_version v
     WHERE v.case_id = p_case_id;

    INSERT INTO jf_data.jf_assessment_version (
      case_id, version_no, status, restricted_notes, created_by
    ) VALUES (
      p_case_id, v_vno, v_astat, SUBSTR(p_restricted_notes, 1, 1000), v_pid
    )
    RETURNING assessment_version_id INTO o_aver_id;

    UPDATE jf_data.jf_prosecution_case
       SET current_version_id = o_aver_id,
           row_version        = row_version + 1
     WHERE case_id = p_case_id
     RETURNING row_version INTO o_new_version;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_save_aver;
      RAISE;
  END save_assessment_version;

  -- JF-CWN-001: mandatory reason code and text per allegation decision.
  PROCEDURE propose_allegation_decision(
    p_allegation_id    IN  NUMBER,
    p_aver_id          IN  NUMBER,
    p_decision_status  IN  VARCHAR2,
    p_reason_code      IN  VARCHAR2,
    p_reason_text      IN  VARCHAR2,
    p_review_required  IN  VARCHAR2 DEFAULT 'N',
    o_decision_id      OUT NUMBER
  ) IS
    v_user    VARCHAR2(128);
    v_pid     NUMBER;
    v_case_id NUMBER;
    v_corr    VARCHAR2(60);
    v_tier    VARCHAR2(4);
    v_ver     NUMBER;
    v_astat   VARCHAR2(30);
    v_pstat   VARCHAR2(30);
    v_dstat   VARCHAR2(30) := UPPER(TRIM(p_decision_status));
  BEGIN
    SAVEPOINT sp_prop_dec;
    v_pid := lock_caller('PROPOSE_ALLEGATION_DECISION', TO_CHAR(p_allegation_id), v_user);

    IF TRIM(p_reason_code) IS NULL OR TRIM(p_reason_text) IS NULL THEN
      RAISE_APPLICATION_ERROR(-20120, 'JF-CWN-001: Decision reason code and reason text are required');
    END IF;
    IF v_dstat NOT IN ('PROPOSED_APPROVE', 'PROPOSED_DECLINE', 'PROPOSED_ALTERNATIVE', 'DEFERRED') THEN
      RAISE_APPLICATION_ERROR(-20120, 'JF-CWN-001: Invalid proposed decision status');
    END IF;

    BEGIN
      SELECT a.case_id INTO v_case_id
        FROM jf_data.jf_allegation a
       WHERE a.allegation_id = p_allegation_id;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-008', 'ALLEG_NOT_FOUND', 'ALLEGATION', 'PROPOSE_DECISION', TO_CHAR(p_allegation_id));
    END;

    lock_assigned_case(v_pid, v_user, v_case_id, 'PROPOSE_DECISION', v_corr, v_tier, v_ver, v_astat, v_pstat);

    INSERT INTO jf_data.jf_allegation_decision (
      allegation_id, assessment_version_id, decision_status, reason_code, reason_text, review_required_flag, decided_by
    ) VALUES (
      p_allegation_id, p_aver_id, v_dstat, UPPER(TRIM(p_reason_code)), TRIM(p_reason_text),
      CASE WHEN UPPER(NVL(p_review_required, 'N')) = 'Y' THEN 'Y' ELSE 'N' END, v_pid
    )
    RETURNING decision_id INTO o_decision_id;

    UPDATE jf_data.jf_allegation
       SET latest_decision_status = v_dstat
     WHERE allegation_id = p_allegation_id;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_prop_dec;
      RAISE;
  END propose_allegation_decision;

  -- JF-CWN-002: Crown requests supplemental info without destroying assessment history.
  PROCEDURE request_information(
    p_case_id          IN  NUMBER,
    p_report_ver_id    IN  NUMBER,
    p_prompt_text      IN  VARCHAR2,
    p_due_at           IN  TIMESTAMP DEFAULT NULL,
    o_request_id       OUT NUMBER
  ) IS
    v_user  VARCHAR2(128);
    v_pid   NUMBER;
    v_corr  VARCHAR2(60);
    v_tier  VARCHAR2(4);
    v_ver   NUMBER;
    v_astat VARCHAR2(30);
    v_pstat VARCHAR2(30);
  BEGIN
    SAVEPOINT sp_req_info;
    v_pid := lock_caller('REQUEST_INFORMATION', TO_CHAR(p_case_id), v_user);
    lock_assigned_case(v_pid, v_user, p_case_id, 'REQUEST_INFORMATION', v_corr, v_tier, v_ver, v_astat, v_pstat);

    IF TRIM(p_prompt_text) IS NULL THEN
      RAISE_APPLICATION_ERROR(-20121, 'JF-CWN-002: Information request prompt is required');
    END IF;

    INSERT INTO jf_data.jf_information_request (
      correlation_id, report_version_id, prompt_text, status, due_at, requested_by
    ) VALUES (
      v_corr, p_report_ver_id, TRIM(p_prompt_text), 'OPEN', NVL(p_due_at, SYSTIMESTAMP + INTERVAL '7' DAY), v_pid
    )
    RETURNING request_id INTO o_request_id;

    UPDATE jf_data.jf_prosecution_case
       SET assessment_status = 'WAITING_INFORMATION', row_version = row_version + 1
     WHERE case_id = p_case_id;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_req_info;
      RAISE;
  END request_information;

  -- JF-CWN-002: Crown-owned closure; police roles denied.
  PROCEDURE review_and_close_info_request(
    p_request_id       IN  NUMBER,
    o_status           OUT VARCHAR2
  ) IS
    v_user VARCHAR2(128);
    v_pid  NUMBER;
    v_corr VARCHAR2(60);
    v_cid  NUMBER;
    v_tier VARCHAR2(4);
    v_ver  NUMBER;
    v_ast  VARCHAR2(30);
    v_pst  VARCHAR2(30);
  BEGIN
    SAVEPOINT sp_close_info;
    v_pid := lock_caller('CLOSE_INFO_REQUEST', TO_CHAR(p_request_id), v_user);

    IF jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_COUNSEL') != 'Y'
       AND jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_CROWN_SUP') != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-CWN-002', 'ONLY_CROWN_CLOSES_INFO_REQ', 'INFO_REQUEST', 'CLOSE_INFO_REQUEST', TO_CHAR(p_request_id));
    END IF;

    BEGIN
      SELECT q.correlation_id INTO v_corr
        FROM jf_data.jf_information_request q
       WHERE q.request_id = p_request_id
       FOR UPDATE WAIT 5;
      SELECT c.case_id INTO v_cid
        FROM jf_data.jf_prosecution_case c
       WHERE c.correlation_id = v_corr;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-004', 'INFO_REQ_NOT_FOUND', 'INFO_REQUEST', 'CLOSE_INFO_REQUEST', TO_CHAR(p_request_id));
    END;

    lock_assigned_case(v_pid, v_user, v_cid, 'CLOSE_INFO_REQUEST', v_corr, v_tier, v_ver, v_ast, v_pst);

    UPDATE jf_data.jf_information_request
       SET status = 'CLOSED', row_version = row_version + 1
     WHERE request_id = p_request_id
     RETURNING status INTO o_status;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_close_info;
      RAISE;
  END review_and_close_info_request;

  PROCEDURE submit_for_review(
    p_case_id          IN  NUMBER,
    p_expected_ver     IN  NUMBER,
    o_new_version      OUT NUMBER
  ) IS
    v_user  VARCHAR2(128);
    v_pid   NUMBER;
    v_corr  VARCHAR2(60);
    v_tier  VARCHAR2(4);
    v_ver   NUMBER;
    v_astat VARCHAR2(30);
    v_pstat VARCHAR2(30);
  BEGIN
    SAVEPOINT sp_sub_rev;
    v_pid := lock_caller('SUBMIT_FOR_REVIEW', TO_CHAR(p_case_id), v_user);
    lock_assigned_case(v_pid, v_user, p_case_id, 'SUBMIT_FOR_REVIEW', v_corr, v_tier, v_ver, v_astat, v_pstat);

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale case version');
    END IF;

    UPDATE jf_data.jf_prosecution_case
       SET assessment_status = 'REVIEW_REQUIRED', row_version = row_version + 1
     WHERE case_id = p_case_id
     RETURNING row_version INTO o_new_version;

    INSERT INTO jf_sec.jf_workflow_event (
      correlation_id, aggregate_name, entity_id, from_status, to_status, command_code, entity_version, actor_principal_id
    ) VALUES (
      v_corr, 'PROSECUTION_CASE', p_case_id, v_astat, 'REVIEW_REQUIRED', 'submit_for_review', o_new_version, v_pid
    );
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_sub_rev;
      RAISE;
  END submit_for_review;

  PROCEDURE finalize_if_no_review_required(
    p_case_id          IN  NUMBER,
    p_expected_ver     IN  NUMBER,
    o_new_version      OUT NUMBER
  ) IS
    v_user  VARCHAR2(128);
    v_pid   NUMBER;
    v_corr  VARCHAR2(60);
    v_tier  VARCHAR2(4);
    v_ver   NUMBER;
    v_astat VARCHAR2(30);
    v_pstat VARCHAR2(30);
    v_rcnt  PLS_INTEGER;
  BEGIN
    SAVEPOINT sp_fin_norev;
    v_pid := lock_caller('FINALIZE_ASSESSMENT', TO_CHAR(p_case_id), v_user);
    lock_assigned_case(v_pid, v_user, p_case_id, 'FINALIZE_ASSESSMENT', v_corr, v_tier, v_ver, v_astat, v_pstat);

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale case version');
    END IF;

    SELECT COUNT(*) INTO v_rcnt
      FROM jf_data.jf_allegation_decision d
      JOIN jf_data.jf_allegation a ON a.allegation_id = d.allegation_id
     WHERE a.case_id = p_case_id
       AND d.review_required_flag = 'Y';

    IF v_rcnt > 0 THEN
      RAISE_APPLICATION_ERROR(-20122, 'JF-CWN-003: Supervisory review is required before finalizing');
    END IF;

    UPDATE jf_data.jf_prosecution_case
       SET assessment_status = 'FINALIZED', row_version = row_version + 1
     WHERE case_id = p_case_id
     RETURNING row_version INTO o_new_version;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_fin_norev;
      RAISE;
  END finalize_if_no_review_required;

  -- JF-XCTX-009: alternative measures branch creates human task; never auto-refers to court.
  PROCEDURE record_alternative_task(
    p_case_id          IN  NUMBER,
    p_title_summary    IN  VARCHAR2,
    o_task_id          OUT NUMBER
  ) IS
    v_user  VARCHAR2(128);
    v_pid   NUMBER;
    v_corr  VARCHAR2(60);
    v_tier  VARCHAR2(4);
    v_ver   NUMBER;
    v_astat VARCHAR2(30);
    v_pstat VARCHAR2(30);
  BEGIN
    SAVEPOINT sp_alt_task;
    v_pid := lock_caller('RECORD_ALT_TASK', TO_CHAR(p_case_id), v_user);
    lock_assigned_case(v_pid, v_user, p_case_id, 'RECORD_ALT_TASK', v_corr, v_tier, v_ver, v_astat, v_pstat);

    INSERT INTO jf_data.jf_case_task (
      correlation_id, owner_context, task_type, title_summary, assignee_id, status
    ) VALUES (
      v_corr, 'CROWN', 'ALTERNATIVE_MEASURES', TRIM(p_title_summary), v_pid, 'OPEN'
    )
    RETURNING task_id INTO o_task_id;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_alt_task;
      RAISE;
  END record_alternative_task;

  PROCEDURE complete_alternative_task(
    p_task_id          IN  NUMBER,
    p_expected_ver     IN  NUMBER,
    o_new_version      OUT NUMBER
  ) IS
    v_user VARCHAR2(128);
    v_pid  NUMBER;
    v_ver  NUMBER;
  BEGIN
    SAVEPOINT sp_comp_alt;
    v_pid := lock_caller('COMPLETE_ALT_TASK', TO_CHAR(p_task_id), v_user);

    BEGIN
      SELECT t.row_version INTO v_ver
        FROM jf_data.jf_case_task t
       WHERE t.task_id = p_task_id
         AND t.owner_context = 'CROWN'
         AND t.assignee_id = v_pid
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-004', 'ALT_TASK_NOT_ASSIGNED', 'TASK', 'COMPLETE_ALT_TASK', TO_CHAR(p_task_id));
    END;

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale task version');
    END IF;

    UPDATE jf_data.jf_case_task
       SET status = 'COMPLETED', row_version = row_version + 1
     WHERE task_id = p_task_id
     RETURNING row_version INTO o_new_version;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_comp_alt;
      RAISE;
  END complete_alternative_task;

  -- JF-XCTX-004: Crown prosecution lifecycle independent of assessment finalization.
  PROCEDURE begin_prosecution(
    p_case_id          IN  NUMBER,
    p_expected_ver     IN  NUMBER,
    o_new_version      OUT NUMBER
  ) IS
    v_user  VARCHAR2(128);
    v_pid   NUMBER;
    v_corr  VARCHAR2(60);
    v_tier  VARCHAR2(4);
    v_ver   NUMBER;
    v_astat VARCHAR2(30);
    v_pstat VARCHAR2(30);
  BEGIN
    SAVEPOINT sp_beg_pros;
    v_pid := lock_caller('BEGIN_PROSECUTION', TO_CHAR(p_case_id), v_user);
    lock_assigned_case(v_pid, v_user, p_case_id, 'BEGIN_PROSECUTION', v_corr, v_tier, v_ver, v_astat, v_pstat);

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale case version');
    END IF;

    UPDATE jf_data.jf_prosecution_case
       SET prosecution_status = 'PREPARATION', row_version = row_version + 1
     WHERE case_id = p_case_id
     RETURNING row_version INTO o_new_version;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_beg_pros;
      RAISE;
  END begin_prosecution;

  PROCEDURE start_prosecution_work(
    p_case_id          IN  NUMBER,
    p_expected_ver     IN  NUMBER,
    o_new_version      OUT NUMBER
  ) IS
    v_user  VARCHAR2(128);
    v_pid   NUMBER;
    v_corr  VARCHAR2(60);
    v_tier  VARCHAR2(4);
    v_ver   NUMBER;
    v_astat VARCHAR2(30);
    v_pstat VARCHAR2(30);
  BEGIN
    SAVEPOINT sp_start_pros;
    v_pid := lock_caller('START_PROSECUTION_WORK', TO_CHAR(p_case_id), v_user);
    lock_assigned_case(v_pid, v_user, p_case_id, 'START_PROSECUTION_WORK', v_corr, v_tier, v_ver, v_astat, v_pstat);

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale case version');
    END IF;

    UPDATE jf_data.jf_prosecution_case
       SET prosecution_status = 'ACTIVE_PROSECUTION', row_version = row_version + 1
     WHERE case_id = p_case_id
     RETURNING row_version INTO o_new_version;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_start_pros;
      RAISE;
  END start_prosecution_work;

  PROCEDURE initiate_reassessment(
    p_case_id          IN  NUMBER,
    p_expected_ver     IN  NUMBER,
    p_reason_text      IN  VARCHAR2,
    o_new_aver_id      OUT NUMBER,
    o_new_version      OUT NUMBER
  ) IS
    v_user  VARCHAR2(128);
    v_pid   NUMBER;
    v_corr  VARCHAR2(60);
    v_tier  VARCHAR2(4);
    v_ver   NUMBER;
    v_astat VARCHAR2(30);
    v_pstat VARCHAR2(30);
    v_vno   NUMBER;
  BEGIN
    SAVEPOINT sp_reassess;
    v_pid := lock_caller('INITIATE_REASSESSMENT', TO_CHAR(p_case_id), v_user);
    lock_assigned_case(v_pid, v_user, p_case_id, 'INITIATE_REASSESSMENT', v_corr, v_tier, v_ver, v_astat, v_pstat);

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale case version');
    END IF;

    SELECT NVL(MAX(version_no), 0) + 1 INTO v_vno
      FROM jf_data.jf_assessment_version
     WHERE case_id = p_case_id;

    INSERT INTO jf_data.jf_assessment_version (
      case_id, version_no, status, restricted_notes, created_by
    ) VALUES (
      p_case_id, v_vno, 'ASSESSING', SUBSTR('Reassessment: ' || p_reason_text, 1, 1000), v_pid
    )
    RETURNING assessment_version_id INTO o_new_aver_id;

    UPDATE jf_data.jf_prosecution_case
       SET assessment_status  = 'ASSESSING',
           prosecution_status = 'REVIEW_PENDING',
           current_version_id = o_new_aver_id,
           row_version        = row_version + 1
     WHERE case_id = p_case_id
     RETURNING row_version INTO o_new_version;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_reassess;
      RAISE;
  END initiate_reassessment;

  PROCEDURE close_prosecution(
    p_case_id          IN  NUMBER,
    p_expected_ver     IN  NUMBER,
    p_reason_text      IN  VARCHAR2,
    o_new_version      OUT NUMBER
  ) IS
    v_user  VARCHAR2(128);
    v_pid   NUMBER;
    v_corr  VARCHAR2(60);
    v_tier  VARCHAR2(4);
    v_ver   NUMBER;
    v_astat VARCHAR2(30);
    v_pstat VARCHAR2(30);
  BEGIN
    SAVEPOINT sp_close_pros;
    v_pid := lock_caller('CLOSE_PROSECUTION', TO_CHAR(p_case_id), v_user);
    lock_assigned_case(v_pid, v_user, p_case_id, 'CLOSE_PROSECUTION', v_corr, v_tier, v_ver, v_astat, v_pstat);

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale case version');
    END IF;
    IF TRIM(p_reason_text) IS NULL THEN
      RAISE_APPLICATION_ERROR(-20132, 'JF-REC-001: Prosecution closure reason is required');
    END IF;

    UPDATE jf_data.jf_prosecution_case
       SET prosecution_status = 'CLOSED', row_version = row_version + 1
     WHERE case_id = p_case_id
     RETURNING row_version INTO o_new_version;

    INSERT INTO jf_data.jf_closure_event (
      correlation_id, owner_context, action_code, reason_text, actor_principal_id
    ) VALUES (
      v_corr, 'CROWN', 'CLOSE_PROSECUTION', TRIM(p_reason_text), v_pid
    );
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_close_pros;
      RAISE;
  END close_prosecution;

  -- JF-SEC-004, JF-SEC-005: returns restricted notes only to authorized counsel/sup/grant holder.
  PROCEDURE get_assessment_view(
    p_case_id          IN  NUMBER,
    o_corr_id          OUT VARCHAR2,
    o_astatus          OUT VARCHAR2,
    o_pstatus          OUT VARCHAR2,
    o_tier             OUT VARCHAR2,
    o_restricted_notes OUT VARCHAR2,
    o_version          OUT NUMBER
  ) IS
    v_user   VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid    NUMBER;
    v_aver   NUMBER;
  BEGIN
    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-002', 'VIEW_NO_PRINCIPAL', 'CASE', 'GET_ASSESSMENT_VIEW', TO_CHAR(p_case_id));
    END IF;

    BEGIN
      SELECT c.correlation_id, c.assessment_status, c.prosecution_status,
             c.sensitivity_tier, c.current_version_id, c.row_version
        INTO o_corr_id, o_astatus, o_pstatus, o_tier, v_aver, o_version
        FROM jf_data.jf_prosecution_case c
       WHERE c.case_id = p_case_id;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-004', 'VIEW_CASE_DENIED', 'CASE', 'GET_ASSESSMENT_VIEW', TO_CHAR(p_case_id));
    END;

    IF o_tier = 'P4' AND jf_sec.jf_sec_pkg.can_access_p4_sealed(v_pid, o_corr_id) != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-005', 'VIEW_P4_DENIED', 'CASE', 'GET_ASSESSMENT_VIEW', o_corr_id);
    END IF;

    IF o_tier = 'P3'
       AND jf_sec.jf_sec_pkg.can_access_p3_crown(v_pid, p_case_id) != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-004', 'VIEW_P3_DENIED', 'CASE', 'GET_ASSESSMENT_VIEW', o_corr_id);
    END IF;

    IF v_aver IS NOT NULL THEN
      BEGIN
        SELECT v.restricted_notes INTO o_restricted_notes
          FROM jf_data.jf_assessment_version v
         WHERE v.assessment_version_id = v_aver;
      EXCEPTION
        WHEN NO_DATA_FOUND THEN
          o_restricted_notes := NULL;
      END;
    END IF;
  END get_assessment_view;

END jf_crown_api;
/

-- =========================================================================
-- 9. JF_API.JF_REVIEW_API (supervisory review, exact snapshot release, reassignment)
-- =========================================================================

CREATE OR REPLACE PACKAGE jf_api.jf_review_api AUTHID DEFINER AS
  PROCEDURE approve_decision_version(
    p_aver_id        IN  NUMBER,
    p_comment        IN  VARCHAR2,
    o_srev_id        OUT NUMBER
  );

  PROCEDURE return_for_revision(
    p_aver_id        IN  NUMBER,
    p_comment        IN  VARCHAR2,
    o_srev_id        OUT NUMBER
  );

  PROCEDURE approve_exact_snapshot(
    p_case_id        IN  NUMBER,
    p_aver_id        IN  NUMBER,
    p_srev_id        IN  NUMBER DEFAULT NULL,
    o_release_id     OUT NUMBER,
    o_snapshot_hash  OUT VARCHAR2
  );

  PROCEDURE confirm_instrument_and_release(
    p_release_id      IN  NUMBER,
    p_instrument_ref  IN  VARCHAR2,
    p_idempotency_key IN  VARCHAR2,
    o_event_id        OUT NUMBER
  );

  PROCEDURE request_amendment(
    p_release_id     IN  NUMBER,
    p_reason_text    IN  VARCHAR2,
    o_new_release_id OUT NUMBER
  );

  PROCEDURE supersede_with_approved_release(
    p_new_release_id  IN  NUMBER,
    p_instrument_ref  IN  VARCHAR2,
    p_idempotency_key IN  VARCHAR2,
    o_event_id        OUT NUMBER
  );

  PROCEDURE reassign_case(
    p_case_id        IN  NUMBER,
    p_old_counsel_id IN  NUMBER,
    p_new_counsel_id IN  NUMBER,
    p_reason_text    IN  VARCHAR2
  );

  PROCEDURE approve_reopen(
    p_case_id        IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    p_reason_text    IN  VARCHAR2,
    o_new_version    OUT NUMBER
  );
END jf_review_api;
/

CREATE OR REPLACE PACKAGE BODY jf_api.jf_review_api AS

  FUNCTION require_crown_sup(p_action IN VARCHAR2, p_ref IN VARCHAR2, o_user OUT VARCHAR2) RETURN NUMBER IS
    v_pid    NUMBER;
    v_active CHAR(1);
  BEGIN
    o_user := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    BEGIN
      SELECT p.principal_id, p.active_flag
        INTO v_pid, v_active
        FROM jf_sec.jf_app_principal p
       WHERE p.db_username = o_user
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(o_user, 'JF-SEC-002', 'SUP_NO_PRINCIPAL', 'REVIEW', p_action, p_ref);
    END;
    IF v_active != 'Y' OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_CROWN_SUP') != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(o_user, 'JF-SEC-003', 'CROWN_SUP_REQUIRED', 'REVIEW', p_action, p_ref);
    END IF;
    RETURN v_pid;
  END require_crown_sup;

  FUNCTION compute_case_snapshot_hash(p_case_id IN NUMBER, p_aver_id IN NUMBER) RETURN VARCHAR2 IS
    v_buf VARCHAR2(32000) := 'CASE=' || p_case_id || '|AVER=' || p_aver_id;
  BEGIN
    FOR r IN (
      SELECT d.allegation_id, a.allegation_code, d.decision_status, d.reason_code
        FROM jf_data.jf_allegation_decision d
        JOIN jf_data.jf_allegation a ON a.allegation_id = d.allegation_id
       WHERE d.assessment_version_id = p_aver_id
       ORDER BY d.allegation_id
    ) LOOP
      v_buf := SUBSTR(v_buf || '|' || r.allegation_id || ':' || r.allegation_code || ':' || r.decision_status, 1, 31500);
    END LOOP;
    RETURN jf_api.jf_handoff_internal.compute_sha256(v_buf);
  END compute_case_snapshot_hash;

  -- JF-SEC-009, JF-CWN-003: supervisor cannot self-approve exact assessment version.
  PROCEDURE approve_decision_version(
    p_aver_id        IN  NUMBER,
    p_comment        IN  VARCHAR2,
    o_srev_id        OUT NUMBER
  ) IS
    v_user     VARCHAR2(128);
    v_pid      NUMBER;
    v_case_id  NUMBER;
    v_proposer NUMBER;
  BEGIN
    SAVEPOINT sp_app_dec;
    v_pid := require_crown_sup('APPROVE_DECISION_VERSION', TO_CHAR(p_aver_id), v_user);

    BEGIN
      SELECT v.case_id, v.created_by
        INTO v_case_id, v_proposer
        FROM jf_data.jf_assessment_version v
        JOIN jf_data.jf_prosecution_case c ON c.case_id = v.case_id
       WHERE v.assessment_version_id = p_aver_id;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'AVER_NOT_IN_REGION', 'REVIEW', 'APPROVE_DECISION_VERSION', TO_CHAR(p_aver_id));
    END;

    IF v_proposer = v_pid THEN
      RAISE_APPLICATION_ERROR(-20109, 'JF-SEC-009: Reviewer cannot approve their own proposed decision version');
    END IF;

    INSERT INTO jf_data.jf_supervisory_review (
      assessment_version_id, proposed_by_principal_id, reviewer_principal_id, review_outcome, review_comment
    ) VALUES (
      p_aver_id, v_proposer, v_pid, 'APPROVED', SUBSTR(p_comment, 1, 500)
    )
    RETURNING supervisory_review_id INTO o_srev_id;

    UPDATE jf_data.jf_prosecution_case
       SET assessment_status = 'FINALIZED', row_version = row_version + 1
     WHERE case_id = v_case_id;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_app_dec;
      RAISE;
  END approve_decision_version;

  PROCEDURE return_for_revision(
    p_aver_id        IN  NUMBER,
    p_comment        IN  VARCHAR2,
    o_srev_id        OUT NUMBER
  ) IS
    v_user     VARCHAR2(128);
    v_pid      NUMBER;
    v_case_id  NUMBER;
    v_proposer NUMBER;
  BEGIN
    SAVEPOINT sp_ret_rev;
    v_pid := require_crown_sup('RETURN_FOR_REVISION', TO_CHAR(p_aver_id), v_user);

    BEGIN
      SELECT v.case_id, v.created_by
        INTO v_case_id, v_proposer
        FROM jf_data.jf_assessment_version v
        JOIN jf_data.jf_prosecution_case c ON c.case_id = v.case_id
       WHERE v.assessment_version_id = p_aver_id;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'AVER_NOT_IN_REGION', 'REVIEW', 'RETURN_FOR_REVISION', TO_CHAR(p_aver_id));
    END;

    IF v_proposer = v_pid THEN
      RAISE_APPLICATION_ERROR(-20109, 'JF-SEC-009: Reviewer cannot review their own proposed decision version');
    END IF;

    INSERT INTO jf_data.jf_supervisory_review (
      assessment_version_id, proposed_by_principal_id, reviewer_principal_id, review_outcome, review_comment
    ) VALUES (
      p_aver_id, v_proposer, v_pid, 'RETURNED_FOR_REVISION', SUBSTR(p_comment, 1, 500)
    )
    RETURNING supervisory_review_id INTO o_srev_id;

    UPDATE jf_data.jf_prosecution_case
       SET assessment_status = 'REVISION_REQUIRED', row_version = row_version + 1
     WHERE case_id = v_case_id;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_ret_rev;
      RAISE;
  END return_for_revision;

  -- JF-CWN-004, JF-CWN-005: freezes canonical snapshot_hash + approved subset only; blocks DEFERRED or 0 approved.
  PROCEDURE approve_exact_snapshot(
    p_case_id        IN  NUMBER,
    p_aver_id        IN  NUMBER,
    p_srev_id        IN  NUMBER DEFAULT NULL,
    o_release_id     OUT NUMBER,
    o_snapshot_hash  OUT VARCHAR2
  ) IS
    v_user      VARCHAR2(128);
    v_pid       NUMBER;
    v_def_cnt   PLS_INTEGER;
    v_app_cnt   PLS_INTEGER;
    v_rver      NUMBER;
    v_cur_aver  NUMBER;
  BEGIN
    SAVEPOINT sp_app_snap;
    v_pid := require_crown_sup('APPROVE_EXACT_SNAPSHOT', TO_CHAR(p_case_id), v_user);

    BEGIN
      SELECT c.current_version_id INTO v_cur_aver
        FROM jf_data.jf_prosecution_case c
       WHERE c.case_id = p_case_id
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'CASE_NOT_IN_REGION', 'RELEASE', 'APPROVE_EXACT_SNAPSHOT', TO_CHAR(p_case_id));
    END;

    IF v_cur_aver != p_aver_id THEN
      RAISE_APPLICATION_ERROR(-20122, 'JF-CWN-003: Assessment version is no longer current');
    END IF;

    SELECT COUNT(*) INTO v_def_cnt
      FROM jf_data.jf_allegation_decision d
     WHERE d.assessment_version_id = p_aver_id
       AND d.decision_status = 'DEFERRED';
    IF v_def_cnt > 0 THEN
      RAISE_APPLICATION_ERROR(-20123, 'JF-CWN-004: Cannot release snapshot containing DEFERRED allegations');
    END IF;

    SELECT COUNT(*) INTO v_app_cnt
      FROM jf_data.jf_allegation_decision d
     WHERE d.assessment_version_id = p_aver_id
       AND d.decision_status IN ('PROPOSED_APPROVE', 'FINAL_APPROVE');
    IF v_app_cnt = 0 THEN
      RAISE_APPLICATION_ERROR(-20124, 'JF-CWN-005: At least one approved allegation is required for court referral');
    END IF;

    o_snapshot_hash := compute_case_snapshot_hash(p_case_id, p_aver_id);

    SELECT NVL(MAX(release_version), 0) + 1 INTO v_rver
      FROM jf_data.jf_charging_release
     WHERE case_id = p_case_id;

    INSERT INTO jf_data.jf_charging_release (
      case_id, release_version, assessment_version_id, supervisory_review_id, snapshot_hash, status
    ) VALUES (
      p_case_id, v_rver, p_aver_id, p_srev_id, o_snapshot_hash, 'APPROVED'
    )
    RETURNING release_id INTO o_release_id;

    FOR r IN (
      SELECT a.allegation_id, a.party_id, a.allegation_code, a.summary_text
        FROM jf_data.jf_allegation_decision d
        JOIN jf_data.jf_allegation a ON a.allegation_id = d.allegation_id
       WHERE d.assessment_version_id = p_aver_id
         AND d.decision_status IN ('PROPOSED_APPROVE', 'FINAL_APPROVE')
    ) LOOP
      INSERT INTO jf_data.jf_referral_allegation (
        release_id, allegation_id, party_id, approved_charge_code, released_summary
      ) VALUES (
        o_release_id, r.allegation_id, r.party_id, r.allegation_code, r.summary_text
      );
      UPDATE jf_data.jf_allegation
         SET latest_decision_status = 'FINAL_APPROVE'
       WHERE allegation_id = r.allegation_id;
    END LOOP;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_app_snap;
      RAISE;
  END approve_exact_snapshot;

  -- JF-XCTX-003: re-verifies current version + recomputed snapshot hash + confirmed instrument_ref before releasing.
  PROCEDURE confirm_instrument_and_release(
    p_release_id      IN  NUMBER,
    p_instrument_ref  IN  VARCHAR2,
    p_idempotency_key IN  VARCHAR2,
    o_event_id        OUT NUMBER
  ) IS
    v_user      VARCHAR2(128);
    v_pid       NUMBER;
    v_case_id   NUMBER;
    v_corr      VARCHAR2(60);
    v_aver_id   NUMBER;
    v_cur_aver  NUMBER;
    v_rver      NUMBER;
    v_stored_h  VARCHAR2(64);
    v_recomp_h  VARCHAR2(64);
    v_st        VARCHAR2(30);
    v_dedup     VARCHAR2(1);
  BEGIN
    SAVEPOINT sp_conf_rel;
    v_pid := require_crown_sup('CONFIRM_INSTRUMENT_RELEASE', TO_CHAR(p_release_id), v_user);

    IF TRIM(p_instrument_ref) IS NULL THEN
      RAISE_APPLICATION_ERROR(-20148, 'JF-XCTX-003: Confirmed charging instrument reference is required');
    END IF;

    BEGIN
      SELECT r.case_id, c.correlation_id, r.assessment_version_id, c.current_version_id,
             r.release_version, r.snapshot_hash, r.status
        INTO v_case_id, v_corr, v_aver_id, v_cur_aver, v_rver, v_stored_h, v_st
        FROM jf_data.jf_charging_release r
        JOIN jf_data.jf_prosecution_case c ON c.case_id = r.case_id
       WHERE r.release_id = p_release_id
       FOR UPDATE OF r.status WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'REL_NOT_IN_REGION', 'RELEASE', 'CONFIRM_INSTRUMENT_RELEASE', TO_CHAR(p_release_id));
    END;

    IF v_st != 'APPROVED' THEN
      RAISE_APPLICATION_ERROR(-20148, 'JF-XCTX-003: Release must be in APPROVED status');
    END IF;
    IF v_cur_aver != v_aver_id THEN
      RAISE_APPLICATION_ERROR(-20122, 'JF-CWN-003: Bound assessment version is stale');
    END IF;

    v_recomp_h := compute_case_snapshot_hash(v_case_id, v_aver_id);
    IF v_recomp_h != v_stored_h THEN
      RAISE_APPLICATION_ERROR(-20148, 'JF-XCTX-003: Recomputed snapshot hash does not match approved snapshot');
    END IF;

    UPDATE jf_data.jf_charging_release
       SET instrument_ref          = TRIM(p_instrument_ref),
           instrument_confirmed_at = SYSTIMESTAMP,
           instrument_confirmed_by = v_pid,
           status                  = 'RELEASED',
           row_version             = row_version + 1
     WHERE release_id = p_release_id;

    jf_api.jf_handoff_internal.emit_outbox_event(
      p_event_type        => 'REFERRAL_RELEASED',
      p_correlation_id    => v_corr,
      p_entity_id         => p_release_id,
      p_entity_version    => v_rver,
      p_producer_context  => 'CROWN',
      p_recipient_context => 'COURT_REGISTRY',
      p_actor_pid         => v_pid,
      p_idempotency_key   => NVL(p_idempotency_key, 'REL-' || p_release_id || '-V' || v_rver),
      p_payload_text      => v_stored_h,
      p_release_class     => 'RELEASED_SUBSET',
      o_event_id          => o_event_id,
      o_dedup_hit         => v_dedup
    );
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_conf_rel;
      RAISE;
  END confirm_instrument_and_release;

  PROCEDURE request_amendment(
    p_release_id     IN  NUMBER,
    p_reason_text    IN  VARCHAR2,
    o_new_release_id OUT NUMBER
  ) IS
    v_user   VARCHAR2(128);
    v_pid    NUMBER;
    v_case   NUMBER;
    v_aver   NUMBER;
    v_rver   NUMBER;
    v_hash   VARCHAR2(64);
  BEGIN
    SAVEPOINT sp_req_amd;
    v_pid := require_crown_sup('REQUEST_AMENDMENT', TO_CHAR(p_release_id), v_user);

    BEGIN
      SELECT r.case_id, r.assessment_version_id, r.snapshot_hash
        INTO v_case, v_aver, v_hash
        FROM jf_data.jf_charging_release r
        JOIN jf_data.jf_prosecution_case c ON c.case_id = r.case_id
       WHERE r.release_id = p_release_id
         AND r.status = 'RELEASED'
       FOR UPDATE OF r.status WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'REL_NOT_FOUND_OR_STATUS', 'RELEASE', 'REQUEST_AMENDMENT', TO_CHAR(p_release_id));
    END;

    UPDATE jf_data.jf_charging_release
       SET status = 'AMENDMENT_PENDING', row_version = row_version + 1
     WHERE release_id = p_release_id;

    SELECT NVL(MAX(release_version), 0) + 1 INTO v_rver
      FROM jf_data.jf_charging_release
     WHERE case_id = v_case;

    INSERT INTO jf_data.jf_charging_release (
      case_id, release_version, predecessor_release_id, assessment_version_id, snapshot_hash, status
    ) VALUES (
      v_case, v_rver, p_release_id, v_aver, v_hash, 'APPROVED'
    )
    RETURNING release_id INTO o_new_release_id;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_req_amd;
      RAISE;
  END request_amendment;

  PROCEDURE supersede_with_approved_release(
    p_new_release_id  IN  NUMBER,
    p_instrument_ref  IN  VARCHAR2,
    p_idempotency_key IN  VARCHAR2,
    o_event_id        OUT NUMBER
  ) IS
    v_user   VARCHAR2(128);
    v_pid    NUMBER;
    v_corr   VARCHAR2(60);
    v_rver   NUMBER;
    v_pred   NUMBER;
    v_hash   VARCHAR2(64);
  BEGIN
    SAVEPOINT sp_sup_rel;
    v_pid := require_crown_sup('SUPERSEDE_RELEASE', TO_CHAR(p_new_release_id), v_user);

    IF TRIM(p_instrument_ref) IS NULL THEN
      RAISE_APPLICATION_ERROR(-20148, 'JF-XCTX-003: Instrument reference required for amendment release');
    END IF;

    BEGIN
      SELECT c.correlation_id, r.release_version, r.predecessor_release_id, r.snapshot_hash
        INTO v_corr, v_rver, v_pred, v_hash
        FROM jf_data.jf_charging_release r
        JOIN jf_data.jf_prosecution_case c ON c.case_id = r.case_id
       WHERE r.release_id = p_new_release_id
         AND r.status = 'APPROVED'
       FOR UPDATE OF r.status WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'AMD_REL_NOT_FOUND', 'RELEASE', 'SUPERSEDE_RELEASE', TO_CHAR(p_new_release_id));
    END;

    UPDATE jf_data.jf_charging_release
       SET instrument_ref          = TRIM(p_instrument_ref),
           instrument_confirmed_at = SYSTIMESTAMP,
           instrument_confirmed_by = v_pid,
           status                  = 'RELEASED',
           row_version             = row_version + 1
     WHERE release_id = p_new_release_id;

    jf_api.jf_handoff_internal.supersede_with_amendment(
      p_correlation_id  => v_corr,
      p_new_release_id  => p_new_release_id,
      p_new_version     => v_rver,
      p_pred_release_id => v_pred,
      p_actor_pid       => v_pid,
      p_idempotency_key => NVL(p_idempotency_key, 'AMD-REL-' || p_new_release_id || '-V' || v_rver),
      p_snapshot_hash   => v_hash,
      o_event_id        => o_event_id
    );
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_sup_rel;
      RAISE;
  END supersede_with_approved_release;

  -- JF-SEC-006 / ADR-006: locks AFFECTED principal -> assignment -> case.
  PROCEDURE reassign_case(
    p_case_id        IN  NUMBER,
    p_old_counsel_id IN  NUMBER,
    p_new_counsel_id IN  NUMBER,
    p_reason_text    IN  VARCHAR2
  ) IS
    v_user   VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_sup    NUMBER;
    v_dummy  NUMBER;
    v_cid    NUMBER;
    v_corr   VARCHAR2(60);
    v_reg_cd VARCHAR2(30);
    v_treg   VARCHAR2(30);
  BEGIN
    SAVEPOINT sp_reassign;
    v_sup := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_sup IS NULL OR jf_sec.jf_sec_pkg.has_role(v_sup, 'JFR_CROWN_SUP') != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'REASSIGN_SUP_REQUIRED', 'ASSIGNMENT', 'REASSIGN_CASE', TO_CHAR(p_case_id));
    END IF;

    -- Lock (1): affected principal row (new counsel first, then old if distinct).
    BEGIN
      SELECT p.principal_id INTO v_dummy
        FROM jf_sec.jf_app_principal p
       WHERE p.principal_id = LEAST(p_old_counsel_id, p_new_counsel_id)
       FOR UPDATE WAIT 5;
      IF p_old_counsel_id != p_new_counsel_id THEN
        SELECT p.principal_id INTO v_dummy
          FROM jf_sec.jf_app_principal p
         WHERE p.principal_id = GREATEST(p_old_counsel_id, p_new_counsel_id)
         FOR UPDATE WAIT 5;
      END IF;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-004', 'REASSIGN_PRINCIPAL_MISSING', 'ASSIGNMENT', 'REASSIGN_CASE', TO_CHAR(p_case_id));
    END;

    -- Lock (2): affected assignment row(s).
    UPDATE jf_sec.jf_case_assignment a
       SET a.active_flag = 'N',
           a.valid_to    = SYSTIMESTAMP,
           a.row_version = a.row_version + 1
     WHERE a.case_id = p_case_id
       AND a.assignee_id = p_old_counsel_id
       AND a.active_flag = 'Y';

    -- Lock (3): target case row.
    BEGIN
      SELECT c.case_id, c.correlation_id, r.region_code
        INTO v_cid, v_corr, v_reg_cd
        FROM jf_data.jf_prosecution_case c
        JOIN jf_data.jf_region r ON r.region_id = c.region_id
       WHERE c.case_id = p_case_id
       FOR UPDATE OF c.row_version WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'REASSIGN_CASE_NOT_IN_REGION', 'ASSIGNMENT', 'REASSIGN_CASE', TO_CHAR(p_case_id));
    END;

    v_treg := jf_sec.jf_sec_pkg.get_principal_region(p_new_counsel_id);
    IF jf_sec.jf_sec_pkg.has_role(p_new_counsel_id, 'JFR_COUNSEL') != 'Y'
       OR v_treg IS NULL OR v_treg != v_reg_cd THEN
      RAISE_APPLICATION_ERROR(-20106, 'JF-SEC-006: Target counsel must be active in same region');
    END IF;

    INSERT INTO jf_sec.jf_case_assignment (
      case_id, assignee_id, assigned_by, assignment_role, active_flag
    ) VALUES (
      p_case_id, p_new_counsel_id, v_sup, 'PRIMARY_COUNSEL', 'Y'
    );

    jf_sec.jf_sec_pkg.log_business_audit(
      v_corr, v_sup, v_user, 'REASSIGN_CASE', 'ALLOW', 'JF-SEC-006',
      'Reassigned from ' || p_old_counsel_id || ' to ' || p_new_counsel_id
    );
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_reassign;
      RAISE;
  END reassign_case;

  PROCEDURE approve_reopen(
    p_case_id        IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    p_reason_text    IN  VARCHAR2,
    o_new_version    OUT NUMBER
  ) IS
    v_user VARCHAR2(128);
    v_pid  NUMBER;
    v_ver  NUMBER;
    v_corr VARCHAR2(60);
  BEGIN
    SAVEPOINT sp_app_reopen;
    v_pid := require_crown_sup('APPROVE_REOPEN', TO_CHAR(p_case_id), v_user);

    BEGIN
      SELECT c.row_version, c.correlation_id
        INTO v_ver, v_corr
        FROM jf_data.jf_prosecution_case c
       WHERE c.case_id = p_case_id
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'REOPEN_CASE_NOT_IN_REGION', 'CASE', 'APPROVE_REOPEN', TO_CHAR(p_case_id));
    END;

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale case version');
    END IF;

    UPDATE jf_data.jf_prosecution_case
       SET prosecution_status = 'REOPENED', row_version = row_version + 1
     WHERE case_id = p_case_id
     RETURNING row_version INTO o_new_version;

    INSERT INTO jf_data.jf_closure_event (
      correlation_id, owner_context, action_code, reason_text, actor_principal_id
    ) VALUES (
      v_corr, 'CROWN', 'APPROVE_REOPEN', NVL(TRIM(p_reason_text), 'Reopened by supervisor'), v_pid
    );
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_app_reopen;
      RAISE;
  END approve_reopen;

END jf_review_api;
/
