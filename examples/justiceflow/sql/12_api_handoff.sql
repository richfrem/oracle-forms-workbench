-- JusticeFlow Wave 6 Hand-off Delivery (WO-6D): cross-context consumers and effective role approval.
-- Run as DB_USER (admin) AFTER 11_api_casework.sql.
-- Single source of truth: this numbered file re-states the changed packages with CREATE OR REPLACE and wins over 07/08.
-- Strict invariants:
--   JF-SEC-002: Identity derived exclusively from SESSION_USER; no actor parameter.
--   JF-SEC-004: Uniform ORA-20100 for every consumer failure (internal code audited).
--   JF-TXN-001: NO COMMIT or ROLLBACK inside the packages (SAVEPOINT / ROLLBACK TO only).
--   JF-XCTX-005 / JF-XCTX-006: delivery is in-transaction and synchronous (ADR-011); replays deliver nothing twice.
--   Pure ASCII only. No inline comments after semicolons.
-- Registry receipt status: the table check constraint knows PENDING (not PENDING_RECEIPT); PENDING is used.
-- Court location rule: the case target location when it is set, else the active location of the case region with the
-- lowest location_code. The location must be active and inside the case region or delivery fails closed.
-- jf_handoff_internal.deliver_rcc_to_crown is delivered but NOT yet called from certify_submit (VPD insert blocker,
-- see the WO-6D report).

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

  -- LIFECYCLES RCC_SUBMITTED: deduplicate by sender and version; independent Crown intake record; the police report is
  -- acknowledged by apply_validated_receipt (SUBMITTED -> ACKNOWLEDGED, TRUSTED_HANDOFF).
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
    v_chk    VARCHAR2(64);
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
             v.report_version_id, v.version_status, v.payload_checksum
        INTO v_rcorr, v_agency, v_region, v_tier, v_rverid, v_vst, v_chk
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
      FROM jf_data.jf_prosecution_case c
     WHERE c.correlation_id = v_corr;
    IF v_cnt > 0 THEN
      deny_delivery('DELIVER_CASE_EXISTS', v_corr);
    END IF;

    SELECT COUNT(*) INTO v_cnt
      FROM jf_data.jf_police_report p
     WHERE p.agency_ref = v_agency
       AND p.report_id != v_rpt;
    IF v_cnt = 0 THEN
      SELECT COUNT(*) INTO v_cnt
        FROM jf_data.jf_police_report_version x
        JOIN jf_data.jf_crown_intake i ON i.report_version_id = x.report_version_id
       WHERE x.payload_checksum = v_chk
         AND x.report_id != v_rpt;
    END IF;
    IF v_cnt > 0 THEN
      v_dup := 'Y';
    END IF;

    v_loc := resolve_court_location(v_region, NULL, FALSE);

    INSERT INTO jf_data.jf_prosecution_case (
      correlation_id, origin_report_id, region_id, target_location_id, sensitivity_tier
    ) VALUES (
      v_corr, v_rpt, v_region, v_loc, v_tier
    )
    RETURNING case_id INTO o_case_id;

    INSERT INTO jf_data.jf_crown_intake (
      case_id, report_version_id, region_id, status, duplicate_flag, reason_text
    ) VALUES (
      o_case_id, v_rverid, v_region, 'RECEIVED', v_dup,
      CASE WHEN v_dup = 'Y' THEN 'Possible duplicate of an earlier report: resolve at triage' ELSE NULL END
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
    IF v_acnt = 0 THEN
      deny_delivery('DELIVER_NO_ALLEGATIONS', TO_CHAR(v_rpt));
    END IF;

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
             c.correlation_id, c.region_id, c.target_location_id
        INTO v_rst, v_hash, v_inst, v_rver, v_ccorr, v_region, v_target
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
        INSERT INTO jf_data.jf_registry_receipt (release_id, location_id, received_version, payload_checksum, status)
        VALUES (v_rel, v_loc, v_ver, v_hash, 'PENDING')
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

CREATE OR REPLACE PACKAGE BODY jf_api.jf_access_admin_api AS

  FUNCTION require_access_admin(p_action IN VARCHAR2, p_ref IN VARCHAR2, o_user OUT VARCHAR2) RETURN NUMBER IS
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
        jf_sec.jf_sec_pkg.raise_public_denial(o_user, 'JF-SEC-002', 'ADM_NO_PRINCIPAL', 'ACCESS_ADMIN', p_action, p_ref);
    END;
    IF v_active != 'Y' OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_ACCESS_ADMIN') != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(o_user, 'JF-SEC-007', 'ADM_ROLE_REQUIRED', 'ACCESS_ADMIN', p_action, p_ref);
    END IF;
    RETURN v_pid;
  END require_access_admin;

  PROCEDURE request_role_change(
    p_principal_id   IN  NUMBER,
    p_role_code      IN  VARCHAR2,
    p_target_scope   IN  VARCHAR2,
    p_reason_text    IN  VARCHAR2,
    o_request_id     OUT NUMBER
  ) IS
    v_user VARCHAR2(128);
    v_pid  NUMBER;
  BEGIN
    SAVEPOINT sp_req_rc;
    v_pid := require_access_admin('REQUEST_ROLE_CHANGE', TO_CHAR(p_principal_id), v_user);

    IF p_principal_id = v_pid THEN
      RAISE_APPLICATION_ERROR(-20107, 'JF-SEC-007: Self-grant request is prohibited');
    END IF;

    INSERT INTO jf_sec.jf_access_request (
      principal_id, role_code, target_scope, status, requested_by, reason_text
    ) VALUES (
      p_principal_id, UPPER(TRIM(p_role_code)), TRIM(p_target_scope), 'PENDING', v_pid, SUBSTR(p_reason_text, 1, 500)
    )
    RETURNING request_id INTO o_request_id;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_req_rc;
      RAISE;
  END request_role_change;

  -- WO-6D: target_scope format is KEY:VALUE pairs separated by semicolons. REGION is required. UNIT (or ORG_UNIT) and
  -- LOCATION are optional, except that police roles need a UNIT and court roles need a LOCATION.
  PROCEDURE resolve_scope(
    p_scope  IN  VARCHAR2,
    p_role   IN  VARCHAR2,
    o_region OUT VARCHAR2,
    o_unit   OUT VARCHAR2,
    o_loc    OUT VARCHAR2
  ) IS
    v_rest VARCHAR2(400) := TRIM(p_scope) || ';';
    v_tok  VARCHAR2(200);
    v_key  VARCHAR2(30);
    v_val  VARCHAR2(60);
    v_pos  PLS_INTEGER;
    v_col  PLS_INTEGER;
    v_cnt  PLS_INTEGER;
  BEGIN
    IF TRIM(p_scope) IS NULL THEN
      RAISE_APPLICATION_ERROR(-20160, 'JF-SEC-007: Target scope is required');
    END IF;
    LOOP
      v_pos := INSTR(v_rest, ';');
      EXIT WHEN v_pos IS NULL OR v_pos = 0;
      v_tok := TRIM(SUBSTR(v_rest, 1, v_pos - 1));
      v_rest := SUBSTR(v_rest, v_pos + 1);
      CONTINUE WHEN v_tok IS NULL;
      v_col := INSTR(v_tok, ':');
      IF v_col < 2 THEN
        RAISE_APPLICATION_ERROR(-20160, 'JF-SEC-007: Target scope is not parseable');
      END IF;
      v_key := UPPER(TRIM(SUBSTR(v_tok, 1, v_col - 1)));
      v_val := UPPER(TRIM(SUBSTR(v_tok, v_col + 1)));
      IF v_val IS NULL THEN
        RAISE_APPLICATION_ERROR(-20160, 'JF-SEC-007: Target scope is not parseable');
      END IF;
      IF v_key = 'REGION' AND o_region IS NULL THEN
        o_region := v_val;
      ELSIF v_key IN ('UNIT', 'ORG_UNIT') AND o_unit IS NULL THEN
        o_unit := v_val;
      ELSIF v_key = 'LOCATION' AND o_loc IS NULL THEN
        o_loc := v_val;
      ELSE
        RAISE_APPLICATION_ERROR(-20160, 'JF-SEC-007: Target scope is not parseable');
      END IF;
    END LOOP;
    IF o_region IS NULL THEN
      RAISE_APPLICATION_ERROR(-20160, 'JF-SEC-007: Target scope needs a REGION');
    END IF;

    SELECT COUNT(*) INTO v_cnt FROM jf_data.jf_region r WHERE r.region_code = o_region;
    IF v_cnt = 0 THEN
      RAISE_APPLICATION_ERROR(-20160, 'JF-SEC-007: Target scope region does not exist');
    END IF;
    IF o_unit IS NOT NULL THEN
      SELECT COUNT(*) INTO v_cnt
        FROM jf_data.jf_org_unit u
        JOIN jf_data.jf_region r ON r.region_id = u.region_id
       WHERE u.unit_code = o_unit
         AND r.region_code = o_region;
      IF v_cnt = 0 THEN
        RAISE_APPLICATION_ERROR(-20160, 'JF-SEC-007: Target scope unit does not exist in the region');
      END IF;
    END IF;
    IF o_loc IS NOT NULL THEN
      SELECT COUNT(*) INTO v_cnt
        FROM jf_data.jf_court_location l
        JOIN jf_data.jf_region r ON r.region_id = l.region_id
       WHERE l.location_code = o_loc
         AND r.region_code = o_region;
      IF v_cnt = 0 THEN
        RAISE_APPLICATION_ERROR(-20160, 'JF-SEC-007: Target scope location does not exist in the region');
      END IF;
    END IF;
    IF UPPER(p_role) IN ('JFR_POLICE', 'JFR_POLICE_SUP') AND o_unit IS NULL THEN
      RAISE_APPLICATION_ERROR(-20160, 'JF-SEC-007: Police roles need a UNIT in the target scope');
    END IF;
    IF UPPER(p_role) IN ('JFR_REGISTRY', 'JFR_SCHED', 'JFR_COURT_CLERK') AND o_loc IS NULL THEN
      RAISE_APPLICATION_ERROR(-20160, 'JF-SEC-007: Court roles need a LOCATION in the target scope');
    END IF;
  END resolve_scope;

  -- JF-SEC-007: distinct second JFR_ACCESS_ADMIN required; no self-grant.
  PROCEDURE approve_role_change(
    p_request_id     IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    p_reason_text    IN  VARCHAR2,
    o_new_version    OUT NUMBER
  ) IS
    v_user   VARCHAR2(128);
    v_pid    NUMBER;
    v_ver    NUMBER;
    v_req_by NUMBER;
    v_tgt    NUMBER;
    v_role   VARCHAR2(40);
    v_scope  VARCHAR2(200);
    v_region VARCHAR2(30);
    v_unit   VARCHAR2(40);
    v_loc    VARCHAR2(40);
    v_active CHAR(1);
    v_dup    PLS_INTEGER;
    v_mem    NUMBER;
  BEGIN
    SAVEPOINT sp_app_rc;
    v_pid := require_access_admin('APPROVE_ROLE_CHANGE', TO_CHAR(p_request_id), v_user);

    BEGIN
      SELECT r.row_version, r.requested_by, r.principal_id, r.role_code, r.target_scope
        INTO v_ver, v_req_by, v_tgt, v_role, v_scope
        FROM jf_sec.jf_access_request r
       WHERE r.request_id = p_request_id
         AND r.status = 'PENDING'
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-007', 'AREQ_NOT_PENDING', 'ACCESS_REQUEST', 'APPROVE_ROLE_CHANGE', TO_CHAR(p_request_id));
    END;

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale access request version');
    END IF;
    IF v_req_by = v_pid OR v_tgt = v_pid THEN
      RAISE_APPLICATION_ERROR(-20107, 'JF-SEC-007: Distinct second access administrator is required');
    END IF;

    resolve_scope(v_scope, v_role, v_region, v_unit, v_loc);

    BEGIN
      SELECT p.active_flag INTO v_active
        FROM jf_sec.jf_app_principal p
       WHERE p.principal_id = v_tgt
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-006', 'AREQ_TARGET_MISSING', 'ACCESS_REQUEST', 'APPROVE_ROLE_CHANGE', TO_CHAR(p_request_id));
    END;
    IF v_active != 'Y' THEN
      RAISE_APPLICATION_ERROR(-20163, 'JF-SEC-006: Target principal is inactive');
    END IF;

    SELECT COUNT(*) INTO v_dup
      FROM jf_sec.jf_membership m
     WHERE m.principal_id = v_tgt
       AND m.role_code = v_role
       AND m.region_code = v_region
       AND NVL(m.org_unit_code, '~') = NVL(v_unit, '~')
       AND NVL(m.location_code, '~') = NVL(v_loc, '~')
       AND m.active_flag = 'Y'
       AND (m.effective_to IS NULL OR m.effective_to > SYSTIMESTAMP);
    IF v_dup > 0 THEN
      RAISE_APPLICATION_ERROR(-20161, 'JF-SEC-007: An active membership for this principal, role and scope already exists');
    END IF;

    UPDATE jf_sec.jf_access_request
       SET status      = 'APPROVED',
           decided_by  = v_pid,
           decided_at  = SYSTIMESTAMP,
           reason_text = SUBSTR(p_reason_text, 1, 500),
           row_version = row_version + 1
     WHERE request_id = p_request_id
     RETURNING row_version INTO o_new_version;

    INSERT INTO jf_sec.jf_role_change_event (
      principal_id, role_code, action_code, actor_principal_id, safe_detail
    ) VALUES (
      v_tgt, v_role, 'REQUEST_APPROVED', v_pid, 'Approved request ' || p_request_id
    );

    INSERT INTO jf_sec.jf_membership (
      principal_id, role_code, region_code, org_unit_code, location_code
    ) VALUES (
      v_tgt, v_role, v_region, v_unit, v_loc
    )
    RETURNING membership_id INTO v_mem;

    INSERT INTO jf_sec.jf_role_change_event (
      principal_id, role_code, action_code, actor_principal_id, safe_detail
    ) VALUES (
      v_tgt, v_role, 'GRANT', v_pid, 'Membership ' || v_mem || ' from request ' || p_request_id
    );

    jf_sec.jf_sec_pkg.log_business_audit(
      NULL, v_pid, v_user, 'APPROVE_ROLE_CHANGE', 'ALLOW', 'JF-SEC-007',
      'Request ' || p_request_id || ' approved, membership ' || v_mem
    );
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_app_rc;
      RAISE;
  END approve_role_change;

  PROCEDURE grant_case_access(
    p_principal_id   IN  NUMBER,
    p_correlation_id IN  VARCHAR2,
    p_scope_class    IN  VARCHAR2,
    p_tier           IN  VARCHAR2,
    p_valid_days     IN  NUMBER,
    p_reason_text    IN  VARCHAR2,
    o_grant_id       OUT NUMBER
  ) IS
    v_user VARCHAR2(128);
    v_pid  NUMBER;
  BEGIN
    SAVEPOINT sp_grant_ca;
    v_pid := require_access_admin('GRANT_CASE_ACCESS', p_correlation_id, v_user);

    IF p_principal_id = v_pid THEN
      RAISE_APPLICATION_ERROR(-20107, 'JF-SEC-007: Cannot grant sealed access to self');
    END IF;

    INSERT INTO jf_sec.jf_case_access_grant (
      principal_id, correlation_id, scope_class, sensitivity_tier, approved_by, grant_reason, valid_until
    ) VALUES (
      p_principal_id, p_correlation_id, UPPER(TRIM(p_scope_class)), UPPER(TRIM(p_tier)),
      v_pid, TRIM(p_reason_text), SYSTIMESTAMP + NUMTODSINTERVAL(GREATEST(NVL(p_valid_days, 7), 1), 'DAY')
    )
    RETURNING grant_id INTO o_grant_id;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_grant_ca;
      RAISE;
  END grant_case_access;

  -- ADR-006: locks AFFECTED principal -> grant row.
  PROCEDURE revoke_case_access(
    p_grant_id       IN  NUMBER
  ) IS
    v_user    VARCHAR2(128);
    v_pid     NUMBER;
    v_tgt_pid NUMBER;
    v_dummy   NUMBER;
  BEGIN
    SAVEPOINT sp_rev_ca;
    v_pid := require_access_admin('REVOKE_CASE_ACCESS', TO_CHAR(p_grant_id), v_user);

    BEGIN
      SELECT g.principal_id INTO v_tgt_pid
        FROM jf_sec.jf_case_access_grant g
       WHERE g.grant_id = p_grant_id;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-006', 'GRANT_NOT_FOUND', 'ACCESS_GRANT', 'REVOKE_CASE_ACCESS', TO_CHAR(p_grant_id));
    END;

    -- Lock (1): affected principal
    SELECT p.principal_id INTO v_dummy
      FROM jf_sec.jf_app_principal p
     WHERE p.principal_id = v_tgt_pid
     FOR UPDATE WAIT 5;

    -- Lock (2): affected grant row
    UPDATE jf_sec.jf_case_access_grant
       SET revoked_at = SYSTIMESTAMP,
           revoked_by = v_pid
     WHERE grant_id = p_grant_id;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_rev_ca;
      RAISE;
  END revoke_case_access;

  -- ADR-006: locks AFFECTED principal -> membership row.
  PROCEDURE revoke_membership(
    p_membership_id  IN  NUMBER
  ) IS
    v_user    VARCHAR2(128);
    v_pid     NUMBER;
    v_tgt_pid NUMBER;
    v_role    VARCHAR2(40);
    v_dummy   NUMBER;
  BEGIN
    SAVEPOINT sp_rev_mem;
    v_pid := require_access_admin('REVOKE_MEMBERSHIP', TO_CHAR(p_membership_id), v_user);

    BEGIN
      SELECT m.principal_id, m.role_code INTO v_tgt_pid, v_role
        FROM jf_sec.jf_membership m
       WHERE m.membership_id = p_membership_id;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-006', 'MEM_NOT_FOUND', 'MEMBERSHIP', 'REVOKE_MEMBERSHIP', TO_CHAR(p_membership_id));
    END;

    -- Lock (1): affected principal
    SELECT p.principal_id INTO v_dummy
      FROM jf_sec.jf_app_principal p
     WHERE p.principal_id = v_tgt_pid
     FOR UPDATE WAIT 5;

    -- Lock (2): affected membership row
    UPDATE jf_sec.jf_membership
       SET active_flag  = 'N',
           effective_to = SYSTIMESTAMP,
           row_version  = row_version + 1
     WHERE membership_id = p_membership_id;

    INSERT INTO jf_sec.jf_role_change_event (
      principal_id, role_code, action_code, actor_principal_id, safe_detail
    ) VALUES (
      v_tgt_pid, v_role, 'REVOKE', v_pid, 'Revoked membership ' || p_membership_id
    );
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_rev_mem;
      RAISE;
  END revoke_membership;

END jf_access_admin_api;
/

-- Packages that depend on the changed JF_HANDOFF_INTERNAL specification are recompiled explicitly.
ALTER PACKAGE jf_api.jf_police_api COMPILE;
ALTER PACKAGE jf_api.jf_crown_api COMPILE;
ALTER PACKAGE jf_api.jf_review_api COMPILE;
ALTER PACKAGE jf_api.jf_registry_api COMPILE;
ALTER PACKAGE jf_api.jf_hearing_api COMPILE;
ALTER PACKAGE jf_api.jf_records_api COMPILE;
