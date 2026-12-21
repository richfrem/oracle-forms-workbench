-- JusticeFlow Wave 6 trusted hand-off, packages (ADR-012; ISS-038, ISS-039, ISS-041).
-- Run as DB_USER (admin) AFTER 13_trusted_handoff_security.sql. Re-states (CREATE OR REPLACE) the packages changed since 12.
-- Single source of truth: this numbered file wins over 07, 08 and 12.
-- Model: Police context -> trusted hand-off package (validates authority, source version, destination) -> independent Crown
-- intake record -> release contract (approved charges and minimum information) -> registry receipt and independent court file.
-- The ability to deliver information never implies permission to read or modify the receiving agency's records.
-- Replay semantics (assumption, ISS-041): same idempotency key and identical payload returns the original event (no second emit,
-- no re-delivery); same key with a different payload is the uniform denial and is audited.
--   Pure ASCII only. No inline comments after semicolons. No COMMIT or ROLLBACK (savepoints only).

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

  FUNCTION replay_check(
    p_producer_context IN  VARCHAR2,
    p_idempotency_key  IN  VARCHAR2,
    p_payload_text     IN  VARCHAR2,
    o_event_id         OUT NUMBER
  ) RETURN VARCHAR2;

  PROCEDURE deliver_rcc_to_crown(
    p_event_id          IN  NUMBER,
    o_case_id           OUT NUMBER
  );

  PROCEDURE deliver_release_to_registry(
    p_event_id          IN  NUMBER,
    o_receipt_id        OUT NUMBER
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
        jf_sec.jf_sec_pkg.raise_public_denial(
          SYS_CONTEXT('USERENV', 'SESSION_USER'), 'JF-SEC-012', 'IDEMPOTENCY_PAYLOAD_MISMATCH', 'HANDOFF', 'EMIT', p_event_type
        );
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

  -- ISS-041: Y when the same key and an identical payload were already emitted (the caller returns o_event_id and delivers
  -- nothing again); N when the key is new; the uniform denial (audited) when the key exists with a different payload.
  FUNCTION replay_check(
    p_producer_context IN  VARCHAR2,
    p_idempotency_key  IN  VARCHAR2,
    p_payload_text     IN  VARCHAR2,
    o_event_id         OUT NUMBER
  ) RETURN VARCHAR2 IS
    v_hash VARCHAR2(64);
    v_ex   VARCHAR2(64);
    v_key  VARCHAR2(120);
  BEGIN
    o_event_id := NULL;
    v_key  := SUBSTR(TRIM(p_idempotency_key), 1, 120);
    v_hash := compute_sha256(p_payload_text);
    BEGIN
      SELECT e.event_id, e.payload_hash INTO o_event_id, v_ex
        FROM jf_data.jf_outbox_event e
       WHERE e.producer_context = UPPER(p_producer_context)
         AND e.idempotency_key = v_key;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        RETURN 'N';
    END;
    IF v_ex != v_hash THEN
      o_event_id := NULL;
      jf_sec.jf_sec_pkg.raise_public_denial(
        SYS_CONTEXT('USERENV', 'SESSION_USER'), 'JF-SEC-012', 'IDEMPOTENCY_PAYLOAD_MISMATCH', 'HANDOFF', 'REPLAY', v_key
      );
    END IF;
    RETURN 'Y';
  END replay_check;

  -- WO-6D: every consumer failure is the uniform public denial; the internal code is audited.
  PROCEDURE deny_delivery(
    p_code IN VARCHAR2,
    p_ref  IN VARCHAR2
  ) IS
  BEGIN
    jf_sec.jf_sec_pkg.raise_public_denial(
      SYS_CONTEXT('USERENV', 'SESSION_USER'), 'JF-XCTX-005', p_code, 'HANDOFF', 'DELIVER', p_ref
    );
  END deny_delivery;

  -- WO-6D: court location rule. The case target when set, else the active location of the region with the lowest code.
  FUNCTION resolve_court_location(
    p_region_id IN NUMBER,
    p_target    IN NUMBER,
    p_required  IN BOOLEAN
  ) RETURN NUMBER IS
    v_loc    NUMBER;
    v_reg    NUMBER;
    v_active CHAR(1);
  BEGIN
    v_loc := p_target;
    IF v_loc IS NULL THEN
      BEGIN
        SELECT x.location_id INTO v_loc
          FROM (SELECT l.location_id
                  FROM jf_data.jf_court_location l
                 WHERE l.region_id = p_region_id
                   AND l.active_flag = 'Y'
                 ORDER BY l.location_code) x
         WHERE ROWNUM = 1;
      EXCEPTION
        WHEN NO_DATA_FOUND THEN
          IF p_required THEN
            deny_delivery('DELIVER_NO_LOCATION', TO_CHAR(p_region_id));
          END IF;
          RETURN NULL;
      END;
    END IF;
    BEGIN
      SELECT l.region_id, l.active_flag INTO v_reg, v_active
        FROM jf_data.jf_court_location l
       WHERE l.location_id = v_loc;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        deny_delivery('DELIVER_LOCATION_MISSING', TO_CHAR(v_loc));
    END;
    IF v_reg != p_region_id OR v_active != 'Y' THEN
      deny_delivery('DELIVER_LOCATION_UNAVAILABLE', TO_CHAR(v_loc));
    END IF;
    RETURN v_loc;
  END resolve_court_location;

  -- LIFECYCLES RCC_SUBMITTED: deduplicate by sender and version; creates an INDEPENDENT Crown intake record. The police report
  -- is acknowledged by apply_validated_receipt (SUBMITTED -> ACKNOWLEDGED, TRUSTED_HANDOFF). The sender gets no read or modify
  -- right on the delivered records: the case row is inserted under the narrow INSERT-only trusted context (ISS-038) and the
  -- context is cleared on every path, success or failure.
  PROCEDURE deliver_rcc_to_crown(
    p_event_id          IN  NUMBER,
    o_case_id           OUT NUMBER
  ) IS
    v_type   VARCHAR2(50);
    v_recip  VARCHAR2(30);
    v_corr   VARCHAR2(60);
    v_rpt    NUMBER;
    v_ver    NUMBER;
    v_actor  NUMBER;
    v_rcorr  VARCHAR2(60);
    v_agency VARCHAR2(60);
    v_region NUMBER;
    v_tier   VARCHAR2(4);
    v_rverid NUMBER;
    v_vst    VARCHAR2(30);
    v_loc    NUMBER;
    v_dup    CHAR(1) := 'N';
    v_cnt    PLS_INTEGER;
    v_acnt   PLS_INTEGER := 0;
    v_rc     NUMBER;
    v_nver   NUMBER;
  BEGIN
    BEGIN
      SELECT e.event_type, e.recipient_context, e.correlation_id, e.entity_id, e.entity_version, e.authenticated_actor_id
        INTO v_type, v_recip, v_corr, v_rpt, v_ver, v_actor
        FROM jf_data.jf_outbox_event e
       WHERE e.event_id = p_event_id;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        deny_delivery('DELIVER_EVENT_NOT_FOUND', TO_CHAR(p_event_id));
    END;
    IF v_type != 'RCC_SUBMITTED' OR UPPER(v_recip) != 'CROWN' THEN
      deny_delivery('DELIVER_EVENT_KIND', TO_CHAR(p_event_id));
    END IF;

    BEGIN
      SELECT r.correlation_id, r.agency_ref, r.region_id, r.sensitivity_tier,
             v.report_version_id, v.version_status
        INTO v_rcorr, v_agency, v_region, v_tier, v_rverid, v_vst
        FROM jf_data.jf_police_report r
        JOIN jf_data.jf_police_report_version v ON v.report_id = r.report_id AND v.version_no = v_ver
       WHERE r.report_id = v_rpt;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        deny_delivery('DELIVER_REPORT_NOT_FOUND', TO_CHAR(v_rpt));
    END;
    IF v_rcorr != v_corr OR v_vst != 'SUBMITTED' THEN
      deny_delivery('DELIVER_REPORT_STATE', TO_CHAR(v_rpt));
    END IF;

    BEGIN
      SELECT i.case_id INTO o_case_id
        FROM jf_data.jf_crown_intake i
       WHERE i.report_version_id = v_rverid;
      record_inbox_receipt(p_event_id, 'CROWN', NULL, v_rc);
      RETURN;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        NULL;
    END;

    SELECT COUNT(*) INTO v_cnt
      FROM jf_data.jf_report_allegation a
     WHERE a.report_version_id = v_rverid;
    IF v_cnt = 0 THEN
      deny_delivery('DELIVER_NO_ALLEGATIONS', TO_CHAR(v_rpt));
    END IF;

    SELECT COUNT(*) INTO v_cnt
      FROM jf_data.jf_crown_intake i
     WHERE i.agency_ref = v_agency
       AND i.report_version_id != v_rverid;
    IF v_cnt > 0 THEN
      v_dup := 'Y';
    END IF;

    v_loc := resolve_court_location(v_region, NULL, FALSE);

    jf_sec.jf_handoff_pkg.begin_insert_case(p_event_id);
    BEGIN
      INSERT INTO jf_data.jf_prosecution_case (
        correlation_id, origin_report_id, region_id, target_location_id, sensitivity_tier
      ) VALUES (
        v_corr, v_rpt, v_region, v_loc, v_tier
      )
      RETURNING case_id INTO o_case_id;
    EXCEPTION
      WHEN DUP_VAL_ON_INDEX THEN
        jf_sec.jf_handoff_pkg.end_operation;
        deny_delivery('DELIVER_CASE_EXISTS', v_corr);
      WHEN OTHERS THEN
        jf_sec.jf_handoff_pkg.end_operation;
        RAISE;
    END;
    jf_sec.jf_handoff_pkg.end_operation;

    INSERT INTO jf_data.jf_crown_intake (
      case_id, report_version_id, region_id, status, duplicate_flag, reason_text, agency_ref
    ) VALUES (
      o_case_id, v_rverid, v_region, 'RECEIVED', v_dup,
      CASE WHEN v_dup = 'Y' THEN 'Possible duplicate of an earlier report: resolve at triage' ELSE NULL END,
      v_agency
    );

    FOR p IN (
      SELECT DISTINCT a.party_id
        FROM jf_data.jf_report_allegation a
       WHERE a.report_version_id = v_rverid
    ) LOOP
      INSERT INTO jf_data.jf_case_party (correlation_id, party_id, party_role_code, owner_context)
      VALUES (v_corr, p.party_id, 'ACCUSED', 'CROWN');
    END LOOP;

    FOR a IN (
      SELECT x.party_id, x.allegation_code, x.description_text
        FROM jf_data.jf_report_allegation x
       WHERE x.report_version_id = v_rverid
       ORDER BY x.report_allegation_id
    ) LOOP
      v_acnt := v_acnt + 1;
      INSERT INTO jf_data.jf_allegation (case_id, party_id, allegation_code, summary_text)
      VALUES (o_case_id, a.party_id, a.allegation_code, a.description_text);
    END LOOP;

    UPDATE jf_data.jf_police_report_version
       SET version_status = 'ACKNOWLEDGED'
     WHERE report_version_id = v_rverid;

    UPDATE jf_data.jf_police_report
       SET status = 'ACKNOWLEDGED', row_version = row_version + 1
     WHERE report_id = v_rpt
     RETURNING row_version INTO v_nver;

    apply_validated_receipt(p_event_id, 'CROWN', v_actor, v_corr, o_case_id, 1, v_rc);

    INSERT INTO jf_sec.jf_workflow_event (
      correlation_id, aggregate_name, entity_id, from_status, to_status, command_code, entity_version, actor_principal_id
    ) VALUES (
      v_corr, 'POLICE_REPORT', v_rpt, 'SUBMITTED', 'ACKNOWLEDGED', 'apply_validated_receipt', v_nver, v_actor
    );
  EXCEPTION
    WHEN OTHERS THEN
      jf_sec.jf_handoff_pkg.end_operation;
      RAISE;
  END deliver_rcc_to_crown;

  -- LIFECYCLES REFERRAL_RELEASED: validate the exact release version; a PENDING registry receipt only, never a court file.
  PROCEDURE deliver_release_to_registry(
    p_event_id          IN  NUMBER,
    o_receipt_id        OUT NUMBER
  ) IS
    v_type   VARCHAR2(50);
    v_recip  VARCHAR2(30);
    v_corr   VARCHAR2(60);
    v_rel    NUMBER;
    v_ver    NUMBER;
    v_actor  NUMBER;
    v_rst    VARCHAR2(30);
    v_hash   VARCHAR2(64);
    v_inst   VARCHAR2(60);
    v_rver   NUMBER;
    v_ccorr  VARCHAR2(60);
    v_region NUMBER;
    v_target NUMBER;
    v_loc    NUMBER;
    v_rc     NUMBER;
    v_tier   VARCHAR2(4);
  BEGIN
    BEGIN
      SELECT e.event_type, e.recipient_context, e.correlation_id, e.entity_id, e.entity_version, e.authenticated_actor_id
        INTO v_type, v_recip, v_corr, v_rel, v_ver, v_actor
        FROM jf_data.jf_outbox_event e
       WHERE e.event_id = p_event_id;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        deny_delivery('DELIVER_EVENT_NOT_FOUND', TO_CHAR(p_event_id));
    END;
    IF v_type != 'REFERRAL_RELEASED' OR UPPER(v_recip) != 'COURT_REGISTRY' THEN
      deny_delivery('DELIVER_EVENT_KIND', TO_CHAR(p_event_id));
    END IF;

    BEGIN
      SELECT r.status, r.snapshot_hash, r.instrument_ref, r.release_version,
             c.correlation_id, c.region_id, c.target_location_id, c.sensitivity_tier
        INTO v_rst, v_hash, v_inst, v_rver, v_ccorr, v_region, v_target, v_tier
        FROM jf_data.jf_charging_release r
        JOIN jf_data.jf_prosecution_case c ON c.case_id = r.case_id
       WHERE r.release_id = v_rel;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        deny_delivery('DELIVER_RELEASE_NOT_FOUND', TO_CHAR(v_rel));
    END;
    IF v_rst != 'RELEASED' OR v_inst IS NULL OR v_rver != v_ver OR v_ccorr != v_corr THEN
      deny_delivery('DELIVER_RELEASE_STATE', TO_CHAR(v_rel));
    END IF;

    v_loc := resolve_court_location(v_region, v_target, TRUE);

    BEGIN
      SELECT x.receipt_id INTO o_receipt_id
        FROM jf_data.jf_registry_receipt x
       WHERE x.release_id = v_rel
         AND x.location_id = v_loc;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        INSERT INTO jf_data.jf_registry_receipt (release_id, location_id, received_version, payload_checksum, status, case_correlation_id, sensitivity_tier)
        VALUES (v_rel, v_loc, v_ver, v_hash, 'PENDING', v_ccorr, v_tier)
        RETURNING receipt_id INTO o_receipt_id;
        INSERT INTO jf_sec.jf_workflow_event (
          correlation_id, aggregate_name, entity_id, from_status, to_status, command_code, entity_version, actor_principal_id
        ) VALUES (
          v_corr, 'REGISTRY_RECEIPT', o_receipt_id, NULL, 'PENDING', 'deliver_release_to_registry', 1, v_actor
        );
    END;

    record_inbox_receipt(p_event_id, 'COURT_REGISTRY', NULL, v_rc);
  END deliver_release_to_registry;

END jf_handoff_internal;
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
    v_case   NUMBER;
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

    SELECT v.payload_checksum
      INTO v_chk
      FROM jf_data.jf_police_report_version v
     WHERE v.report_id = p_report_id
       AND v.version_no = v_cver;

    IF jf_api.jf_handoff_internal.replay_check(
         'POLICE', NVL(p_idempotency_key, 'RCC-SUB-' || p_report_id || '-V' || v_cver),
         v_corr || '|' || p_report_id || '|V' || v_cver || '|' || v_chk, o_event_id
       ) = 'Y' THEN
      o_new_version := v_ver;
      RETURN;
    END IF;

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

    IF v_dedup = 'N' THEN
      jf_api.jf_handoff_internal.deliver_rcc_to_crown(o_event_id, v_case);
      SELECT r.row_version INTO o_new_version
        FROM jf_data.jf_police_report r
       WHERE r.report_id = p_report_id;
    END IF;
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
    v_rcpt      NUMBER;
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

    IF jf_api.jf_handoff_internal.replay_check(
         'CROWN', NVL(p_idempotency_key, 'REL-' || p_release_id || '-V' || v_rver), v_stored_h, o_event_id
       ) = 'Y' THEN
      RETURN;
    END IF;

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

    IF v_dedup = 'N' THEN
      jf_api.jf_handoff_internal.deliver_release_to_registry(o_event_id, v_rcpt);
    END IF;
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

CREATE OR REPLACE PACKAGE BODY jf_api.jf_registry_api AS

  FUNCTION require_registry_principal(
    p_action  IN  VARCHAR2,
    p_ref     IN  VARCHAR2,
    o_user    OUT VARCHAR2,
    o_loc_id  OUT NUMBER
  ) RETURN NUMBER IS
    v_pid    NUMBER;
    v_active CHAR(1);
    v_loc    VARCHAR2(40);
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
        jf_sec.jf_sec_pkg.raise_public_denial(o_user, 'JF-SEC-002', 'REG_NO_PRINCIPAL', 'REGISTRY', p_action, p_ref);
    END;
    IF v_active != 'Y' OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_REGISTRY') != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(o_user, 'JF-SEC-003', 'REG_ROLE_REQUIRED', 'REGISTRY', p_action, p_ref);
    END IF;
    v_loc := jf_sec.jf_sec_pkg.get_principal_location(v_pid);
    IF v_loc IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(o_user, 'JF-SEC-003', 'REG_NO_LOCATION', 'REGISTRY', p_action, p_ref);
    END IF;
    SELECT l.location_id INTO o_loc_id
      FROM jf_data.jf_court_location l
     WHERE l.location_code = v_loc;
    RETURN v_pid;
  END require_registry_principal;

  PROCEDURE acknowledge_referral(
    p_receipt_id     IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    o_new_version    OUT NUMBER
  ) IS
    v_user VARCHAR2(128);
    v_pid  NUMBER;
    v_loc  NUMBER;
    v_ver  NUMBER;
  BEGIN
    SAVEPOINT sp_ack_ref;
    v_pid := require_registry_principal('ACK_REFERRAL', TO_CHAR(p_receipt_id), v_user, v_loc);

    BEGIN
      SELECT r.row_version INTO v_ver
        FROM jf_data.jf_registry_receipt r
       WHERE r.receipt_id = p_receipt_id
         AND r.location_id = v_loc
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'RCPT_NOT_IN_LOC', 'RECEIPT', 'ACK_REFERRAL', TO_CHAR(p_receipt_id));
    END;

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale receipt version');
    END IF;

    UPDATE jf_data.jf_registry_receipt
       SET status = 'RECEIVED', row_version = row_version + 1
     WHERE receipt_id = p_receipt_id
     RETURNING row_version INTO o_new_version;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_ack_ref;
      RAISE;
  END acknowledge_referral;

  -- JF-REG-002: registry clarification NEVER mutates Crown source aggregates.
  PROCEDURE request_clarification(
    p_receipt_id     IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    p_note_text      IN  VARCHAR2,
    o_new_version    OUT NUMBER
  ) IS
    v_user VARCHAR2(128);
    v_pid  NUMBER;
    v_loc  NUMBER;
    v_ver  NUMBER;
  BEGIN
    SAVEPOINT sp_req_clar;
    v_pid := require_registry_principal('REQUEST_CLARIFICATION', TO_CHAR(p_receipt_id), v_user, v_loc);

    IF TRIM(p_note_text) IS NULL THEN
      RAISE_APPLICATION_ERROR(-20126, 'JF-REG-002: Clarification note is required');
    END IF;

    BEGIN
      SELECT r.row_version INTO v_ver
        FROM jf_data.jf_registry_receipt r
       WHERE r.receipt_id = p_receipt_id
         AND r.location_id = v_loc
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'RCPT_NOT_IN_LOC', 'RECEIPT', 'REQUEST_CLARIFICATION', TO_CHAR(p_receipt_id));
    END;

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale receipt version');
    END IF;

    UPDATE jf_data.jf_registry_receipt
       SET status             = 'CLARIFICATION_REQUESTED',
           clarification_note = SUBSTR(TRIM(p_note_text), 1, 500),
           row_version        = row_version + 1
     WHERE receipt_id = p_receipt_id
     RETURNING row_version INTO o_new_version;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_req_clar;
      RAISE;
  END request_clarification;

  -- JF-REG-001, JF-XCTX-003, JF-TXN-003: idempotent court file registration with confirmed instrument and hash match.
  PROCEDURE register_court_file(
    p_receipt_id      IN  NUMBER,
    p_court_file_ref  IN  VARCHAR2,
    p_idempotency_key IN  VARCHAR2,
    o_court_file_id   OUT NUMBER,
    o_dedup_hit       OUT VARCHAR2
  ) IS
    v_user     VARCHAR2(128);
    v_pid      NUMBER;
    v_loc      NUMBER;
    v_rel_id   NUMBER;
    v_rver     NUMBER;
    v_rhash    VARCHAR2(64);
    v_shash    VARCHAR2(64);
    v_inst     VARCHAR2(60);
    v_rel_st   VARCHAR2(30);
    v_corr     VARCHAR2(60);
    v_tier     VARCHAR2(4);
    v_key      VARCHAR2(120);
    v_phash    VARCHAR2(64);
    v_ex_hash  VARCHAR2(64);
    v_ex_ref   VARCHAR2(120);
    v_ev_id    NUMBER;
  BEGIN
    SAVEPOINT sp_reg_file;
    o_dedup_hit := 'N';
    v_pid := require_registry_principal('REGISTER_COURT_FILE', TO_CHAR(p_receipt_id), v_user, v_loc);

    IF TRIM(p_court_file_ref) IS NULL THEN
      RAISE_APPLICATION_ERROR(-20125, 'JF-REG-001: Court file reference is required');
    END IF;

    v_key   := SUBSTR(NVL(TRIM(p_idempotency_key), 'REG-' || p_receipt_id), 1, 120);
    v_phash := jf_api.jf_handoff_internal.compute_sha256(p_receipt_id || '|' || TRIM(p_court_file_ref));

    -- JF-TXN-003: idempotency lookup
    BEGIN
      SELECT i.payload_hash, i.result_ref
        INTO v_ex_hash, v_ex_ref
        FROM jf_data.jf_request_idempotency i
       WHERE i.principal_id = v_pid
         AND i.operation_code = 'REGISTER_COURT_FILE'
         AND i.target_ref = TO_CHAR(p_receipt_id)
         AND i.idempotency_key = v_key;
      IF v_ex_hash != v_phash THEN
        RAISE_APPLICATION_ERROR(-20136, 'JF-TXN-003: Idempotency key reused with different payload');
      END IF;
      o_court_file_id := TO_NUMBER(v_ex_ref);
      o_dedup_hit     := 'Y';
      RETURN;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        NULL;
    END;

    BEGIN
      SELECT r.release_id, r.received_version, r.payload_checksum,
             cr.snapshot_hash, cr.instrument_ref, cr.status,
             r.case_correlation_id, r.sensitivity_tier
        INTO v_rel_id, v_rver, v_rhash, v_shash, v_inst, v_rel_st, v_corr, v_tier
        FROM jf_data.jf_registry_receipt r
        JOIN jf_data.jf_charging_release cr ON cr.release_id = r.release_id
       WHERE r.receipt_id = p_receipt_id
         AND r.location_id = v_loc
       FOR UPDATE OF r.status WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'RCPT_NOT_IN_LOC', 'RECEIPT', 'REGISTER_COURT_FILE', TO_CHAR(p_receipt_id));
    END;

    IF v_corr IS NULL OR v_tier IS NULL THEN
      RAISE_APPLICATION_ERROR(-20125, 'JF-REG-001: Receipt carries no delivered case reference');
    END IF;
    IF v_inst IS NULL OR v_rel_st != 'RELEASED' THEN
      RAISE_APPLICATION_ERROR(-20148, 'JF-XCTX-003: Confirmed charging instrument is required before registration');
    END IF;
    IF v_rhash != v_shash THEN
      RAISE_APPLICATION_ERROR(-20125, 'JF-REG-001: Receipt payload checksum does not match approved snapshot hash');
    END IF;

    INSERT INTO jf_data.jf_court_file (
      correlation_id, location_id, receipt_id, court_file_ref, current_release_version, status, sensitivity_tier
    ) VALUES (
      v_corr, v_loc, p_receipt_id, TRIM(p_court_file_ref), v_rver, 'REGISTERED', v_tier
    )
    RETURNING court_file_id INTO o_court_file_id;

    FOR chg IN (
      SELECT ra.referral_allegation_id, ra.approved_charge_code
        FROM jf_data.jf_referral_allegation ra
       WHERE ra.release_id = v_rel_id
    ) LOOP
      INSERT INTO jf_data.jf_court_case_charge (
        court_file_id, referral_allegation_id, charge_code, status
      ) VALUES (
        o_court_file_id, chg.referral_allegation_id, chg.approved_charge_code, 'FILED'
      );
    END LOOP;

    UPDATE jf_data.jf_registry_receipt
       SET status = 'REGISTERED', row_version = row_version + 1
     WHERE receipt_id = p_receipt_id;

    INSERT INTO jf_data.jf_request_idempotency (
      principal_id, operation_code, target_ref, idempotency_key, payload_hash, result_code, result_ref
    ) VALUES (
      v_pid, 'REGISTER_COURT_FILE', TO_CHAR(p_receipt_id), v_key, v_phash, 'OK', TO_CHAR(o_court_file_id)
    );

    jf_api.jf_handoff_internal.emit_released_milestone(
      p_event_type        => 'COURT_FILE_REGISTERED',
      p_correlation_id    => v_corr,
      p_entity_id         => o_court_file_id,
      p_entity_version    => 1,
      p_producer_context  => 'COURT_REGISTRY',
      p_recipient_context => 'CROWN',
      p_actor_pid         => v_pid,
      p_idempotency_key   => 'CF-REG-' || o_court_file_id,
      p_payload_text      => v_corr || '|' || TRIM(p_court_file_ref),
      o_event_id          => v_ev_id
    );
  EXCEPTION
    WHEN DUP_VAL_ON_INDEX THEN
      ROLLBACK TO sp_reg_file;
      RAISE_APPLICATION_ERROR(-20125, 'JF-REG-001: Duplicate court file registration or receipt already registered');
    WHEN OTHERS THEN
      ROLLBACK TO sp_reg_file;
      RAISE;
  END register_court_file;

  -- JF-XCTX-006: predecessor version guard; rejects duplicate (court_file_id, release_version) even under new key.
  PROCEDURE apply_amended_referral(
    p_court_file_id   IN  NUMBER,
    p_release_id      IN  NUMBER,
    p_pred_version    IN  NUMBER,
    p_payload_hash    IN  VARCHAR2,
    p_idempotency_key IN  VARCHAR2,
    o_amendment_id    OUT NUMBER
  ) IS
    v_user     VARCHAR2(128);
    v_pid      NUMBER;
    v_loc      NUMBER;
    v_cur_ver  NUMBER;
    v_rel_ver  NUMBER;
    v_shash    VARCHAR2(64);
  BEGIN
    SAVEPOINT sp_apply_amd;
    v_pid := require_registry_principal('APPLY_AMENDED_REFERRAL', TO_CHAR(p_court_file_id), v_user, v_loc);

    BEGIN
      SELECT f.current_release_version INTO v_cur_ver
        FROM jf_data.jf_court_file f
       WHERE f.court_file_id = p_court_file_id
         AND f.location_id = v_loc
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'CFILE_NOT_IN_LOC', 'COURT_FILE', 'APPLY_AMENDED_REFERRAL', TO_CHAR(p_court_file_id));
    END;

    IF v_cur_ver != p_pred_version THEN
      RAISE_APPLICATION_ERROR(-20151, 'JF-XCTX-006: Stale or out-of-order amendment predecessor version');
    END IF;

    BEGIN
      SELECT cr.release_version, cr.snapshot_hash
        INTO v_rel_ver, v_shash
        FROM jf_data.jf_charging_release cr
       WHERE cr.release_id = p_release_id
         AND cr.status = 'RELEASED';
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        RAISE_APPLICATION_ERROR(-20151, 'JF-XCTX-006: Released amendment not found');
    END;

    IF v_rel_ver <= p_pred_version THEN
      RAISE_APPLICATION_ERROR(-20151, 'JF-XCTX-006: Amendment version must be greater than predecessor');
    END IF;
    IF p_payload_hash IS NOT NULL AND p_payload_hash != v_shash THEN
      RAISE_APPLICATION_ERROR(-20151, 'JF-XCTX-006: Amendment payload hash mismatch');
    END IF;

    -- Preserve historical charges by marking superseded, never deleting.
    UPDATE jf_data.jf_court_case_charge
       SET status = 'SUPERSEDED_BY_AMENDMENT'
     WHERE court_file_id = p_court_file_id
       AND status IN ('FILED', 'ACTIVE');

    INSERT INTO jf_data.jf_court_file_amendment (
      court_file_id, release_id, release_version, predecessor_release_version, payload_checksum, applied_by
    ) VALUES (
      p_court_file_id, p_release_id, v_rel_ver, p_pred_version, v_shash, v_pid
    )
    RETURNING amendment_id INTO o_amendment_id;

    UPDATE jf_data.jf_court_file
       SET current_release_version = v_rel_ver,
           row_version             = row_version + 1
     WHERE court_file_id = p_court_file_id;
  EXCEPTION
    WHEN DUP_VAL_ON_INDEX THEN
      ROLLBACK TO sp_apply_amd;
      RAISE_APPLICATION_ERROR(-20151, 'JF-XCTX-006: Duplicate amendment version for court file');
    WHEN OTHERS THEN
      ROLLBACK TO sp_apply_amd;
      RAISE;
  END apply_amended_referral;

  PROCEDURE get_released_projection(
    p_court_file_id  IN  NUMBER,
    o_court_file_ref OUT VARCHAR2,
    o_status         OUT VARCHAR2,
    o_release_ver    OUT NUMBER,
    o_charge_count   OUT NUMBER
  ) IS
    v_user VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
  BEGIN
    BEGIN
      SELECT f.court_file_ref, f.status, f.current_release_version
        INTO o_court_file_ref, o_status, o_release_ver
        FROM jf_data.jf_court_file f
       WHERE f.court_file_id = p_court_file_id;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'CFILE_PROJ_DENIED', 'COURT_FILE', 'GET_RELEASED_PROJECTION', TO_CHAR(p_court_file_id));
    END;

    SELECT COUNT(*) INTO o_charge_count
      FROM jf_data.jf_court_case_charge c
     WHERE c.court_file_id = p_court_file_id;
  END get_released_projection;

END jf_registry_api;
/

ALTER PACKAGE jf_api.jf_crown_api COMPILE;
ALTER PACKAGE jf_api.jf_hearing_api COMPILE;
ALTER PACKAGE jf_api.jf_records_api COMPILE;
ALTER PACKAGE jf_api.jf_casework_api COMPILE;
ALTER PACKAGE jf_api.jf_workspace_api COMPILE;
