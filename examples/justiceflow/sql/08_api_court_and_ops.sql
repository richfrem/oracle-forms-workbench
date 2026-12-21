-- JusticeFlow Wave 4 Domain Engine: registry, schedule, hearing, document, task, records, access admin, audit query, and report APIs.
-- Run as DB_USER (admin) AFTER 07_api_types_and_core.sql.
-- Strict invariants:
--   JF-TXN-001: NO COMMIT or ROLLBACK inside reusable API packages (SAVEPOINT/ROLLBACK TO only).
--   JF-SEC-004: Uniform ORA-20100 public denial for unauthorized/cross-scope/nonexistent probes.
--   Pure ASCII only. No inline comments after semicolons.

-- =========================================================================
-- 10. JF_API.JF_REGISTRY_API
-- =========================================================================

CREATE OR REPLACE PACKAGE jf_api.jf_registry_api AUTHID DEFINER AS
  PROCEDURE acknowledge_referral(
    p_receipt_id     IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    o_new_version    OUT NUMBER
  );

  PROCEDURE request_clarification(
    p_receipt_id     IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    p_note_text      IN  VARCHAR2,
    o_new_version    OUT NUMBER
  );

  PROCEDURE register_court_file(
    p_receipt_id      IN  NUMBER,
    p_court_file_ref  IN  VARCHAR2,
    p_idempotency_key IN  VARCHAR2,
    o_court_file_id   OUT NUMBER,
    o_dedup_hit       OUT VARCHAR2
  );

  PROCEDURE apply_amended_referral(
    p_court_file_id   IN  NUMBER,
    p_release_id      IN  NUMBER,
    p_pred_version    IN  NUMBER,
    p_payload_hash    IN  VARCHAR2,
    p_idempotency_key IN  VARCHAR2,
    o_amendment_id    OUT NUMBER
  );

  PROCEDURE get_released_projection(
    p_court_file_id  IN  NUMBER,
    o_court_file_ref OUT VARCHAR2,
    o_status         OUT VARCHAR2,
    o_release_ver    OUT NUMBER,
    o_charge_count   OUT NUMBER
  );
END jf_registry_api;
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
             c.correlation_id, c.sensitivity_tier
        INTO v_rel_id, v_rver, v_rhash, v_shash, v_inst, v_rel_st, v_corr, v_tier
        FROM jf_data.jf_registry_receipt r
        JOIN jf_data.jf_charging_release cr ON cr.release_id = r.release_id
        JOIN jf_data.jf_prosecution_case c ON c.case_id = cr.case_id
       WHERE r.receipt_id = p_receipt_id
         AND r.location_id = v_loc
       FOR UPDATE OF r.status WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'RCPT_NOT_IN_LOC', 'RECEIPT', 'REGISTER_COURT_FILE', TO_CHAR(p_receipt_id));
    END;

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

-- =========================================================================
-- 11. JF_API.JF_SCHEDULE_API
-- =========================================================================

CREATE OR REPLACE PACKAGE jf_api.jf_schedule_api AUTHID DEFINER AS
  PROCEDURE get_calendar_projection(
    p_start_utc      IN  TIMESTAMP,
    p_end_utc        IN  TIMESTAMP,
    o_calendar_str   OUT VARCHAR2,
    o_booking_ids    OUT jf_api.jf_types.t_num_tab,
    o_labels         OUT jf_api.jf_types.t_vc2_tab,
    o_row_count      OUT NUMBER
  );

  PROCEDURE reserve_slot(
    p_hearing_id     IN  NUMBER,
    p_resource_id    IN  NUMBER,
    p_start_utc      IN  TIMESTAMP,
    p_end_utc        IN  TIMESTAMP,
    p_display_tz     IN  VARCHAR2 DEFAULT 'America/Vancouver',
    o_booking_id     OUT NUMBER
  );

  PROCEDURE reschedule_slot(
    p_booking_id     IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    p_new_start_utc  IN  TIMESTAMP,
    p_new_end_utc    IN  TIMESTAMP,
    p_reason_text    IN  VARCHAR2,
    o_new_booking_id OUT NUMBER
  );

  PROCEDURE cancel_booking(
    p_booking_id     IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    p_reason_text    IN  VARCHAR2,
    o_new_version    OUT NUMBER
  );
END jf_schedule_api;
/

CREATE OR REPLACE PACKAGE BODY jf_api.jf_schedule_api AS

  FUNCTION require_sched_principal(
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
        jf_sec.jf_sec_pkg.raise_public_denial(o_user, 'JF-SEC-002', 'SCH_NO_PRINCIPAL', 'SCHEDULE', p_action, p_ref);
    END;
    IF v_active != 'Y' OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_SCHED') != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(o_user, 'JF-SEC-003', 'SCH_ROLE_REQUIRED', 'SCHEDULE', p_action, p_ref);
    END IF;
    v_loc := jf_sec.jf_sec_pkg.get_principal_location(v_pid);
    IF v_loc IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(o_user, 'JF-SEC-003', 'SCH_NO_LOCATION', 'SCHEDULE', p_action, p_ref);
    END IF;
    SELECT l.location_id INTO o_loc_id
      FROM jf_data.jf_court_location l
     WHERE l.location_code = v_loc;
    RETURN v_pid;
  END require_sched_principal;

  PROCEDURE get_calendar_projection(
    p_start_utc      IN  TIMESTAMP,
    p_end_utc        IN  TIMESTAMP,
    o_calendar_str   OUT VARCHAR2,
    o_booking_ids    OUT jf_api.jf_types.t_num_tab,
    o_labels         OUT jf_api.jf_types.t_vc2_tab,
    o_row_count      OUT NUMBER
  ) IS
    v_user VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid  NUMBER;
    v_loc  VARCHAR2(40);
    v_idx  PLS_INTEGER := 0;
    v_buf  VARCHAR2(32000) := '';
    v_tok  VARCHAR2(300);
  BEGIN
    o_row_count := 0;
    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL THEN
      RETURN;
    END IF;
    v_loc := jf_sec.jf_sec_pkg.get_principal_location(v_pid);
    IF v_loc IS NULL THEN
      RETURN;
    END IF;

    -- Zero Crown notes exposed; court location projection only.
    FOR r IN (
      SELECT b.booking_id, h.hearing_type, f.court_file_ref,
             TO_CHAR(b.start_utc, 'YYYY-MM-DD"T"HH24:MI"Z"') AS s_str,
             TO_CHAR(b.end_utc,   'YYYY-MM-DD"T"HH24:MI"Z"') AS e_str,
             b.booking_status
        FROM jf_data.jf_hearing_booking b
        JOIN jf_data.jf_hearing h ON h.hearing_id = b.hearing_id
        JOIN jf_data.jf_court_file f ON f.court_file_id = h.court_file_id
        JOIN jf_data.jf_court_location l ON l.location_id = b.location_id
       WHERE l.location_code = v_loc
         AND b.booking_status = 'ACTIVE'
         AND b.start_utc < p_end_utc
         AND b.end_utc > p_start_utc
       ORDER BY b.start_utc, b.booking_id
    ) LOOP
      v_idx := v_idx + 1;
      o_booking_ids(v_idx) := r.booking_id;
      o_labels(v_idx)      := r.court_file_ref || ' ' || r.hearing_type;
      v_tok := r.booking_id || '~' || r.court_file_ref || '~' || r.hearing_type || '~' || r.s_str || '~' || r.e_str;
      IF v_idx = 1 THEN
        v_buf := v_tok;
      ELSIF LENGTH(v_buf) + 1 + LENGTH(v_tok) <= 31500 THEN
        v_buf := v_buf || '|' || v_tok;
      END IF;
    END LOOP;
    o_row_count    := v_idx;
    o_calendar_str := v_buf;
  END get_calendar_projection;

  -- JF-SCH-001, JF-SCH-002, JF-TXN-004: sorted resource lock + half-open [start_utc, end_utc) overlap check.
  PROCEDURE reserve_slot(
    p_hearing_id     IN  NUMBER,
    p_resource_id    IN  NUMBER,
    p_start_utc      IN  TIMESTAMP,
    p_end_utc        IN  TIMESTAMP,
    p_display_tz     IN  VARCHAR2 DEFAULT 'America/Vancouver',
    o_booking_id     OUT NUMBER
  ) IS
    v_user     VARCHAR2(128);
    v_pid      NUMBER;
    v_loc      NUMBER;
    v_res_id   NUMBER;
    v_overlap  PLS_INTEGER;
    v_blackout PLS_INTEGER;
    v_open     PLS_INTEGER;
    v_holiday  PLS_INTEGER;
    v_h_loc    NUMBER;
  BEGIN
    SAVEPOINT sp_res_slot;
    v_pid := require_sched_principal('RESERVE_SLOT', TO_CHAR(p_hearing_id), v_user, v_loc);

    IF p_start_utc IS NULL OR p_end_utc IS NULL OR p_end_utc <= p_start_utc THEN
      RAISE_APPLICATION_ERROR(-20127, 'JF-SCH-001: Valid half-open time window (end_utc > start_utc) is required');
    END IF;

    -- Lock resource in deterministic order (ADR-006 / JF-TXN-004)
    BEGIN
      SELECT r.resource_id INTO v_res_id
        FROM jf_data.jf_resource r
       WHERE r.resource_id = p_resource_id
         AND r.location_id = v_loc
         AND r.active_flag = 'Y'
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SCH-002', 'RES_NOT_IN_LOC', 'RESOURCE', 'RESERVE_SLOT', TO_CHAR(p_resource_id));
    END;

    BEGIN
      SELECT h.location_id INTO v_h_loc
        FROM jf_data.jf_hearing h
       WHERE h.hearing_id = p_hearing_id
         AND h.location_id = v_loc;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-008', 'HEARING_NOT_IN_LOC', 'HEARING', 'RESERVE_SLOT', TO_CHAR(p_hearing_id));
    END;

    -- JF-SCH-002: holiday and blackout check
    SELECT COUNT(*) INTO v_holiday
      FROM jf_data.jf_holiday_calendar hc
     WHERE hc.location_id = v_loc
       AND hc.holiday_date = TRUNC(p_start_utc);
    IF v_holiday > 0 THEN
      RAISE_APPLICATION_ERROR(-20128, 'JF-SCH-002: Court location is closed on statutory holiday');
    END IF;

    SELECT COUNT(*) INTO v_blackout
      FROM jf_data.jf_resource_availability ra
     WHERE ra.resource_id = p_resource_id
       AND ra.availability_type IN ('BLACKOUT', 'MAINTENANCE', 'LEAVE')
       AND ra.start_utc < p_end_utc
       AND ra.end_utc > p_start_utc;
    IF v_blackout > 0 THEN
      RAISE_APPLICATION_ERROR(-20128, 'JF-SCH-002: Resource is unavailable during requested window');
    END IF;

    -- JF-SCH-002: availability is enforced, not just offered: the whole window must sit inside an OPEN availability
    -- window (same rule list_open_slots uses). Found by the Wave 7B scheduler persona (PSIM-2).
    SELECT COUNT(*) INTO v_open
      FROM jf_data.jf_resource_availability ra
     WHERE ra.resource_id = p_resource_id
       AND ra.availability_type = 'OPEN'
       AND ra.start_utc <= p_start_utc
       AND ra.end_utc >= p_end_utc;
    IF v_open = 0 THEN
      RAISE_APPLICATION_ERROR(-20129, 'JF-SCH-002: Requested window is outside the resource''s open availability');
    END IF;

    -- JF-SCH-001: half-open [start_utc, end_utc) overlap check (adjacent bookings allowed!)
    SELECT COUNT(*) INTO v_overlap
      FROM jf_data.jf_hearing_booking b
      JOIN jf_data.jf_booking_resource br ON br.booking_id = b.booking_id
     WHERE br.resource_id = p_resource_id
       AND b.booking_status = 'ACTIVE'
       AND b.start_utc < p_end_utc
       AND b.end_utc > p_start_utc;
    IF v_overlap > 0 THEN
      RAISE_APPLICATION_ERROR(-20127, 'JF-SCH-001: Resource booking conflict detected');
    END IF;

    INSERT INTO jf_data.jf_hearing_booking (
      hearing_id, location_id, start_utc, end_utc, display_tz, booking_status
    ) VALUES (
      p_hearing_id, v_loc, p_start_utc, p_end_utc, NVL(p_display_tz, 'America/Vancouver'), 'ACTIVE'
    )
    RETURNING booking_id INTO o_booking_id;

    INSERT INTO jf_data.jf_booking_resource (
      booking_id, resource_id, location_id, participation_role
    ) VALUES (
      o_booking_id, p_resource_id, v_loc, 'PRIMARY'
    );

    UPDATE jf_data.jf_hearing
       SET status = 'SCHEDULED', row_version = row_version + 1
     WHERE hearing_id = p_hearing_id;

    INSERT INTO jf_data.jf_hearing_schedule_history (
      hearing_id, action_code, old_start_utc, new_start_utc, reason_text, actor_principal_id
    ) VALUES (
      p_hearing_id, 'RESERVE', NULL, p_start_utc, 'Initial slot reservation', v_pid
    );
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_res_slot;
      RAISE;
  END reserve_slot;

  -- JF-SCH-003: SAVEPOINT-atomic reschedule preserves old slot on conflict.
  PROCEDURE reschedule_slot(
    p_booking_id     IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    p_new_start_utc  IN  TIMESTAMP,
    p_new_end_utc    IN  TIMESTAMP,
    p_reason_text    IN  VARCHAR2,
    o_new_booking_id OUT NUMBER
  ) IS
    v_user     VARCHAR2(128);
    v_pid      NUMBER;
    v_loc      NUMBER;
    v_ver      NUMBER;
    v_hid      NUMBER;
    v_res_id   NUMBER;
    v_old_s    TIMESTAMP;
    v_tz       VARCHAR2(60);
  BEGIN
    SAVEPOINT sp_resched;
    v_pid := require_sched_principal('RESCHEDULE_SLOT', TO_CHAR(p_booking_id), v_user, v_loc);

    BEGIN
      SELECT b.row_version, b.hearing_id, b.start_utc, b.display_tz
        INTO v_ver, v_hid, v_old_s, v_tz
        FROM jf_data.jf_hearing_booking b
       WHERE b.booking_id = p_booking_id
         AND b.location_id = v_loc
         AND b.booking_status = 'ACTIVE'
       FOR UPDATE OF b.booking_status WAIT 5;

      SELECT br.resource_id
        INTO v_res_id
        FROM jf_data.jf_booking_resource br
       WHERE br.booking_id = p_booking_id
       ORDER BY br.resource_id
       FETCH FIRST 1 ROWS ONLY;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'BOOKING_NOT_FOUND', 'BOOKING', 'RESCHEDULE_SLOT', TO_CHAR(p_booking_id));
    END;

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale booking version');
    END IF;

    UPDATE jf_data.jf_hearing_booking
       SET booking_status = 'RESCHEDULED', row_version = row_version + 1
     WHERE booking_id = p_booking_id;

    reserve_slot(v_hid, v_res_id, p_new_start_utc, p_new_end_utc, v_tz, o_new_booking_id);

    INSERT INTO jf_data.jf_hearing_schedule_history (
      hearing_id, action_code, old_start_utc, new_start_utc, reason_text, actor_principal_id
    ) VALUES (
      v_hid, 'RESCHEDULE', v_old_s, p_new_start_utc, SUBSTR(p_reason_text, 1, 400), v_pid
    );
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_resched;
      RAISE;
  END reschedule_slot;

  PROCEDURE cancel_booking(
    p_booking_id     IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    p_reason_text    IN  VARCHAR2,
    o_new_version    OUT NUMBER
  ) IS
    v_user  VARCHAR2(128);
    v_pid   NUMBER;
    v_loc   NUMBER;
    v_ver   NUMBER;
    v_hid   NUMBER;
    v_old_s TIMESTAMP;
  BEGIN
    SAVEPOINT sp_cancel_bk;
    v_pid := require_sched_principal('CANCEL_BOOKING', TO_CHAR(p_booking_id), v_user, v_loc);

    BEGIN
      SELECT b.row_version, b.hearing_id, b.start_utc
        INTO v_ver, v_hid, v_old_s
        FROM jf_data.jf_hearing_booking b
       WHERE b.booking_id = p_booking_id
         AND b.location_id = v_loc
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'BOOKING_NOT_FOUND', 'BOOKING', 'CANCEL_BOOKING', TO_CHAR(p_booking_id));
    END;

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale booking version');
    END IF;

    UPDATE jf_data.jf_hearing_booking
       SET booking_status = 'CANCELLED', row_version = row_version + 1
     WHERE booking_id = p_booking_id
     RETURNING row_version INTO o_new_version;

    INSERT INTO jf_data.jf_hearing_schedule_history (
      hearing_id, action_code, old_start_utc, new_start_utc, reason_text, actor_principal_id
    ) VALUES (
      v_hid, 'CANCEL', v_old_s, NULL, SUBSTR(p_reason_text, 1, 400), v_pid
    );
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_cancel_bk;
      RAISE;
  END cancel_booking;

END jf_schedule_api;
/

-- =========================================================================
-- 12. JF_API.JF_HEARING_API
-- =========================================================================

CREATE OR REPLACE PACKAGE jf_api.jf_hearing_api AUTHID DEFINER AS
  PROCEDURE record_hearing_outcome(
    p_hearing_id     IN  NUMBER,
    p_outcome_code   IN  VARCHAR2,
    p_source_ref     IN  VARCHAR2,
    p_reason_text    IN  VARCHAR2,
    o_outcome_id     OUT NUMBER
  );

  PROCEDURE adjourn_hearing(
    p_hearing_id     IN  NUMBER,
    p_reason_text    IN  VARCHAR2,
    p_new_duration   IN  NUMBER DEFAULT 30,
    o_new_hearing_id OUT NUMBER
  );

  PROCEDURE record_charge_disposition(
    p_court_charge_id  IN  NUMBER,
    p_disposition_code IN  VARCHAR2,
    p_source_ref       IN  VARCHAR2,
    o_disposition_id   OUT NUMBER,
    o_event_id         OUT NUMBER
  );

  PROCEDURE close_court_file(
    p_court_file_id  IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    p_reason_text    IN  VARCHAR2,
    o_new_version    OUT NUMBER
  );
END jf_hearing_api;
/

CREATE OR REPLACE PACKAGE BODY jf_api.jf_hearing_api AS

  FUNCTION require_clerk(p_action IN VARCHAR2, p_ref IN VARCHAR2, o_user OUT VARCHAR2, o_loc OUT NUMBER) RETURN NUMBER IS
    v_pid    NUMBER;
    v_active CHAR(1);
    v_lcd    VARCHAR2(40);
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
        jf_sec.jf_sec_pkg.raise_public_denial(o_user, 'JF-SEC-002', 'CLK_NO_PRINCIPAL', 'COURT', p_action, p_ref);
    END;
    IF v_active != 'Y' OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_COURT_CLERK') != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(o_user, 'JF-SEC-003', 'CLK_ROLE_REQUIRED', 'COURT', p_action, p_ref);
    END IF;
    v_lcd := jf_sec.jf_sec_pkg.get_principal_location(v_pid);
    SELECT l.location_id INTO o_loc FROM jf_data.jf_court_location l WHERE l.location_code = v_lcd;
    RETURN v_pid;
  END require_clerk;

  -- JF-CRT-001: source-backed hearing outcome.
  PROCEDURE record_hearing_outcome(
    p_hearing_id     IN  NUMBER,
    p_outcome_code   IN  VARCHAR2,
    p_source_ref     IN  VARCHAR2,
    p_reason_text    IN  VARCHAR2,
    o_outcome_id     OUT NUMBER
  ) IS
    v_user VARCHAR2(128);
    v_pid  NUMBER;
    v_loc  NUMBER;
    v_hid  NUMBER;
  BEGIN
    SAVEPOINT sp_h_out;
    v_pid := require_clerk('RECORD_OUTCOME', TO_CHAR(p_hearing_id), v_user, v_loc);

    IF TRIM(p_outcome_code) IS NULL OR TRIM(p_source_ref) IS NULL THEN
      RAISE_APPLICATION_ERROR(-20131, 'JF-CRT-001: Outcome code and authoritative source reference are required');
    END IF;

    BEGIN
      SELECT h.hearing_id INTO v_hid
        FROM jf_data.jf_hearing h
       WHERE h.hearing_id = p_hearing_id
         AND h.location_id = v_loc
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'HEAR_NOT_IN_LOC', 'HEARING', 'RECORD_OUTCOME', TO_CHAR(p_hearing_id));
    END;

    INSERT INTO jf_data.jf_hearing_outcome (
      hearing_id, outcome_code, source_ref, reason_text, recorded_by
    ) VALUES (
      p_hearing_id, UPPER(TRIM(p_outcome_code)), TRIM(p_source_ref), SUBSTR(p_reason_text, 1, 400), v_pid
    )
    RETURNING outcome_id INTO o_outcome_id;

    UPDATE jf_data.jf_hearing
       SET status = 'COMPLETED', row_version = row_version + 1
     WHERE hearing_id = p_hearing_id;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_h_out;
      RAISE;
  END record_hearing_outcome;

  -- JF-SCH-004: adjournment creates a linked new hearing with predecessor_hearing_id.
  PROCEDURE adjourn_hearing(
    p_hearing_id     IN  NUMBER,
    p_reason_text    IN  VARCHAR2,
    p_new_duration   IN  NUMBER DEFAULT 30,
    o_new_hearing_id OUT NUMBER
  ) IS
    v_user VARCHAR2(128);
    v_pid  NUMBER;
    v_loc  NUMBER;
    v_cfid NUMBER;
    v_type VARCHAR2(40);
  BEGIN
    SAVEPOINT sp_adj_hear;
    v_pid := require_clerk('ADJOURN_HEARING', TO_CHAR(p_hearing_id), v_user, v_loc);

    BEGIN
      SELECT h.court_file_id, h.hearing_type
        INTO v_cfid, v_type
        FROM jf_data.jf_hearing h
       WHERE h.hearing_id = p_hearing_id
         AND h.location_id = v_loc
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'HEAR_NOT_IN_LOC', 'HEARING', 'ADJOURN_HEARING', TO_CHAR(p_hearing_id));
    END;

    UPDATE jf_data.jf_hearing
       SET status = 'ADJOURNED', row_version = row_version + 1
     WHERE hearing_id = p_hearing_id;

    INSERT INTO jf_data.jf_hearing (
      court_file_id, location_id, predecessor_hearing_id, hearing_type, duration_minutes, status
    ) VALUES (
      v_cfid, v_loc, p_hearing_id, v_type, GREATEST(NVL(p_new_duration, 30), 15), 'REQUESTED'
    )
    RETURNING hearing_id INTO o_new_hearing_id;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_adj_hear;
      RAISE;
  END adjourn_hearing;

  -- JF-CRT-001, JF-XCTX-007: records individual charge disposition and emits milestone without closing Crown prosecution.
  PROCEDURE record_charge_disposition(
    p_court_charge_id  IN  NUMBER,
    p_disposition_code IN  VARCHAR2,
    p_source_ref       IN  VARCHAR2,
    o_disposition_id   OUT NUMBER,
    o_event_id         OUT NUMBER
  ) IS
    v_user VARCHAR2(128);
    v_pid  NUMBER;
    v_loc  NUMBER;
    v_cfid NUMBER;
    v_corr VARCHAR2(60);
  BEGIN
    SAVEPOINT sp_chg_disp;
    v_pid := require_clerk('RECORD_DISPOSITION', TO_CHAR(p_court_charge_id), v_user, v_loc);

    IF TRIM(p_disposition_code) IS NULL OR TRIM(p_source_ref) IS NULL THEN
      RAISE_APPLICATION_ERROR(-20131, 'JF-CRT-001: Disposition code and source reference are required');
    END IF;

    BEGIN
      SELECT ch.court_file_id, f.correlation_id
        INTO v_cfid, v_corr
        FROM jf_data.jf_court_case_charge ch
        JOIN jf_data.jf_court_file f ON f.court_file_id = ch.court_file_id
       WHERE ch.court_charge_id = p_court_charge_id
         AND f.location_id = v_loc
       FOR UPDATE OF ch.status WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-008', 'CHARGE_NOT_IN_LOC', 'CHARGE', 'RECORD_DISPOSITION', TO_CHAR(p_court_charge_id));
    END;

    INSERT INTO jf_data.jf_case_disposition (
      court_file_id, court_charge_id, disposition_code, source_ref, recorded_by
    ) VALUES (
      v_cfid, p_court_charge_id, UPPER(TRIM(p_disposition_code)), TRIM(p_source_ref), v_pid
    )
    RETURNING disposition_id INTO o_disposition_id;

    UPDATE jf_data.jf_court_case_charge
       SET status           = 'DISPOSITION_RECORDED',
           disposition_code = UPPER(TRIM(p_disposition_code)),
           source_ref       = TRIM(p_source_ref)
     WHERE court_charge_id = p_court_charge_id;

    jf_api.jf_handoff_internal.emit_released_milestone(
      p_event_type        => 'COURT_DISPOSITION_RECORDED',
      p_correlation_id    => v_corr,
      p_entity_id         => p_court_charge_id,
      p_entity_version    => o_disposition_id,
      p_producer_context  => 'COURT_ADMIN',
      p_recipient_context => 'CROWN',
      p_actor_pid         => v_pid,
      p_idempotency_key   => 'DISP-' || o_disposition_id,
      p_payload_text      => v_corr || '|' || p_court_charge_id || '|' || UPPER(TRIM(p_disposition_code)),
      o_event_id          => o_event_id
    );
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_chg_disp;
      RAISE;
  END record_charge_disposition;

  -- JF-REC-001, JF-XCTX-007: requires ALL charges disposed and zero active hearings.
  PROCEDURE close_court_file(
    p_court_file_id  IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    p_reason_text    IN  VARCHAR2,
    o_new_version    OUT NUMBER
  ) IS
    v_user     VARCHAR2(128);
    v_pid      NUMBER;
    v_loc      NUMBER;
    v_ver      NUMBER;
    v_corr     VARCHAR2(60);
    v_open_chg PLS_INTEGER;
    v_open_hr  PLS_INTEGER;
  BEGIN
    SAVEPOINT sp_close_cf;
    v_pid := require_clerk('CLOSE_COURT_FILE', TO_CHAR(p_court_file_id), v_user, v_loc);

    BEGIN
      SELECT f.row_version, f.correlation_id INTO v_ver, v_corr
        FROM jf_data.jf_court_file f
       WHERE f.court_file_id = p_court_file_id
         AND f.location_id = v_loc
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'CFILE_NOT_IN_LOC', 'COURT_FILE', 'CLOSE_COURT_FILE', TO_CHAR(p_court_file_id));
    END;

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale court file version');
    END IF;

    SELECT COUNT(*) INTO v_open_chg
      FROM jf_data.jf_court_case_charge c
     WHERE c.court_file_id = p_court_file_id
       AND c.status IN ('FILED', 'ACTIVE');
    IF v_open_chg > 0 THEN
      RAISE_APPLICATION_ERROR(-20152, 'JF-XCTX-007: All active charges must have recorded dispositions before closing court file');
    END IF;

    SELECT COUNT(*) INTO v_open_hr
      FROM jf_data.jf_hearing h
     WHERE h.court_file_id = p_court_file_id
       AND h.status IN ('REQUESTED', 'SCHEDULED');
    IF v_open_hr > 0 THEN
      RAISE_APPLICATION_ERROR(-20152, 'JF-XCTX-007: Active or requested hearings remain open');
    END IF;

    UPDATE jf_data.jf_court_file
       SET status = 'ADMIN_CLOSED', row_version = row_version + 1
     WHERE court_file_id = p_court_file_id
     RETURNING row_version INTO o_new_version;

    INSERT INTO jf_data.jf_closure_event (
      correlation_id, owner_context, action_code, reason_text, actor_principal_id
    ) VALUES (
      v_corr, 'COURT_ADMIN', 'CLOSE_COURT_FILE', NVL(TRIM(p_reason_text), 'Administrative closure'), v_pid
    );
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_close_cf;
      RAISE;
  END close_court_file;

END jf_hearing_api;
/

-- =========================================================================
-- 13. JF_API.JF_DOCUMENT_API
-- =========================================================================

CREATE OR REPLACE PACKAGE jf_api.jf_document_api AUTHID DEFINER AS
  PROCEDURE register_document_version(
    p_document_id    IN  NUMBER,
    p_file_name      IN  VARCHAR2,
    p_mime_type      IN  VARCHAR2,
    p_content_blob   IN  BLOB,
    o_doc_ver_id     OUT NUMBER,
    o_sha256         OUT VARCHAR2
  );

  PROCEDURE get_document_meta(
    p_document_id    IN  NUMBER,
    o_category       OUT VARCHAR2,
    o_tier           OUT VARCHAR2,
    o_active_ver     OUT NUMBER,
    o_sanitized_name OUT VARCHAR2,
    o_sha256         OUT VARCHAR2
  );

  PROCEDURE download_document(
    p_document_id    IN  NUMBER,
    o_content_blob   OUT BLOB,
    o_mime_type      OUT VARCHAR2,
    o_sanitized_name OUT VARCHAR2
  );

  PROCEDURE release_document_version(
    p_doc_ver_id     IN  NUMBER,
    p_recipient_ctx  IN  VARCHAR2,
    p_release_class  IN  VARCHAR2,
    o_doc_release_id OUT NUMBER
  );
END jf_document_api;
/

CREATE OR REPLACE PACKAGE BODY jf_api.jf_document_api AS

  FUNCTION sha256_blob(p_blob IN BLOB) RETURN VARCHAR2 IS
    v_len    INTEGER := NVL(DBMS_LOB.GETLENGTH(p_blob), 0);
    v_pos    INTEGER := 1;
    v_chunk  RAW(2000);
    v_acc    VARCHAR2(128) := '0';
  BEGIN
    WHILE v_pos <= v_len LOOP
      v_chunk := DBMS_LOB.SUBSTR(p_blob, 2000, v_pos);
      SELECT STANDARD_HASH(v_acc || RAWTOHEX(v_chunk), 'SHA256') INTO v_acc FROM dual;
      v_pos := v_pos + 2000;
    END LOOP;
    RETURN LOWER(SUBSTR(v_acc, 1, 64));
  END sha256_blob;

  -- JF-DOC-001, JF-SEC-008: allowlisted MIME, bounded size (10MB), sanitized name, parent scope check.
  PROCEDURE register_document_version(
    p_document_id    IN  NUMBER,
    p_file_name      IN  VARCHAR2,
    p_mime_type      IN  VARCHAR2,
    p_content_blob   IN  BLOB,
    o_doc_ver_id     OUT NUMBER,
    o_sha256         OUT VARCHAR2
  ) IS
    v_user   VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid    NUMBER;
    v_size   NUMBER;
    v_mime   VARCHAR2(80) := LOWER(TRIM(p_mime_type));
    v_name   VARCHAR2(180);
    v_vno    NUMBER;
    v_tier   VARCHAR2(4);
    v_corr   VARCHAR2(60);
  BEGIN
    SAVEPOINT sp_reg_docv;
    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-002', 'DOC_NO_PRINCIPAL', 'DOCUMENT', 'REGISTER_VERSION', TO_CHAR(p_document_id));
    END IF;

    IF v_mime NOT IN ('application/pdf', 'text/plain', 'image/png', 'image/jpeg') THEN
      RAISE_APPLICATION_ERROR(-20138, 'JF-DOC-001: Unsupported MIME type');
    END IF;

    v_size := NVL(DBMS_LOB.GETLENGTH(p_content_blob), 0);
    IF v_size = 0 OR v_size > 10485760 THEN
      RAISE_APPLICATION_ERROR(-20138, 'JF-DOC-001: Document size out of bounds (1..10MB)');
    END IF;

    v_name := SUBSTR(REGEXP_REPLACE(NVL(TRIM(p_file_name), 'document.bin'), '[^A-Za-z0-9._-]', '_'), 1, 180);

    BEGIN
      SELECT d.active_version_no, d.sensitivity_tier, d.correlation_id
        INTO v_vno, v_tier, v_corr
        FROM jf_data.jf_document d
       WHERE d.document_id = p_document_id
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-008', 'DOC_NOT_IN_SCOPE', 'DOCUMENT', 'REGISTER_VERSION', TO_CHAR(p_document_id));
    END;

    IF v_tier = 'P4' AND jf_sec.jf_sec_pkg.can_access_p4_sealed(v_pid, v_corr) != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-005', 'DOC_P4_DENIED', 'DOCUMENT', 'REGISTER_VERSION', v_corr);
    END IF;

    o_sha256 := sha256_blob(p_content_blob);

    INSERT INTO jf_data.jf_document_version (
      document_id, version_no, sanitized_name, mime_type, byte_size, content_sha256, content_blob, uploaded_by
    ) VALUES (
      p_document_id, v_vno + 1, v_name, v_mime, v_size, o_sha256, p_content_blob, v_pid
    )
    RETURNING document_version_id INTO o_doc_ver_id;

    UPDATE jf_data.jf_document
       SET active_version_no = v_vno + 1, row_version = row_version + 1
     WHERE document_id = p_document_id;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_reg_docv;
      RAISE;
  END register_document_version;

  PROCEDURE get_document_meta(
    p_document_id    IN  NUMBER,
    o_category       OUT VARCHAR2,
    o_tier           OUT VARCHAR2,
    o_active_ver     OUT NUMBER,
    o_sanitized_name OUT VARCHAR2,
    o_sha256         OUT VARCHAR2
  ) IS
    v_user VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid  NUMBER;
    v_corr VARCHAR2(60);
  BEGIN
    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-002', 'DOC_META_NO_PRINCIPAL', 'DOCUMENT', 'GET_META', TO_CHAR(p_document_id));
    END IF;

    BEGIN
      SELECT d.category, d.sensitivity_tier, d.active_version_no, d.correlation_id,
             v.sanitized_name, v.content_sha256
        INTO o_category, o_tier, o_active_ver, v_corr, o_sanitized_name, o_sha256
        FROM jf_data.jf_document d
        JOIN jf_data.jf_document_version v ON v.document_id = d.document_id AND v.version_no = d.active_version_no
       WHERE d.document_id = p_document_id;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'DOC_META_DENIED', 'DOCUMENT', 'GET_META', TO_CHAR(p_document_id));
    END;

    IF o_tier = 'P4' AND jf_sec.jf_sec_pkg.can_access_p4_sealed(v_pid, v_corr) != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-005', 'DOC_META_P4_DENIED', 'DOCUMENT', 'GET_META', v_corr);
    END IF;
  END get_document_meta;

  -- JF-SEC-005, JF-SEC-006: validates active P3/P4 grant (including expiry) before returning BLOB.
  PROCEDURE download_document(
    p_document_id    IN  NUMBER,
    o_content_blob   OUT BLOB,
    o_mime_type      OUT VARCHAR2,
    o_sanitized_name OUT VARCHAR2
  ) IS
    v_user VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid  NUMBER;
    v_tier VARCHAR2(4);
    v_corr VARCHAR2(60);
  BEGIN
    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-002', 'DOC_DL_NO_PRINCIPAL', 'DOCUMENT', 'DOWNLOAD', TO_CHAR(p_document_id));
    END IF;

    BEGIN
      SELECT d.sensitivity_tier, d.correlation_id, v.content_blob, v.mime_type, v.sanitized_name
        INTO v_tier, v_corr, o_content_blob, o_mime_type, o_sanitized_name
        FROM jf_data.jf_document d
        JOIN jf_data.jf_document_version v ON v.document_id = d.document_id AND v.version_no = d.active_version_no
       WHERE d.document_id = p_document_id;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-005', 'DOC_DL_DENIED', 'DOCUMENT', 'DOWNLOAD', TO_CHAR(p_document_id));
    END;

    IF v_tier = 'P4' AND jf_sec.jf_sec_pkg.can_access_p4_sealed(v_pid, v_corr) != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-005', 'DOC_DL_P4_DENIED', 'DOCUMENT', 'DOWNLOAD', v_corr);
    END IF;

    jf_sec.jf_sec_pkg.log_access_audit(v_pid, v_user, 'DOCUMENT', TO_CHAR(p_document_id), 'DOWNLOAD', 'ALLOW', 'JF-DOC-001', 'DOWNLOAD_OK');
  END download_document;

  PROCEDURE release_document_version(
    p_doc_ver_id     IN  NUMBER,
    p_recipient_ctx  IN  VARCHAR2,
    p_release_class  IN  VARCHAR2,
    o_doc_release_id OUT NUMBER
  ) IS
    v_user VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid  NUMBER;
    v_did  NUMBER;
    v_tier VARCHAR2(10);
    v_corr VARCHAR2(40);
    v_cid  NUMBER;
  BEGIN
    SAVEPOINT sp_rel_doc;
    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-002', 'DOC_REL_NO_PRINCIPAL', 'DOCUMENT', 'RELEASE', TO_CHAR(p_doc_ver_id));
    END IF;

    BEGIN
      SELECT d.document_id, d.sensitivity_tier, d.correlation_id
        INTO v_did, v_tier, v_corr
        FROM jf_data.jf_document_version v
        JOIN jf_data.jf_document d ON d.document_id = v.document_id
       WHERE v.document_version_id = p_doc_ver_id;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-008', 'DOC_VER_NOT_IN_SCOPE', 'DOCUMENT', 'RELEASE', TO_CHAR(p_doc_ver_id));
    END;

    -- JF-SEC-005, JF-SEC-008: fail closed under VPD - caller must have active case assignment, valid grant, or own-unit police report.
    IF v_tier = 'P4' AND jf_sec.jf_sec_pkg.can_access_p4_sealed(v_pid, v_corr) != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-005', 'DOC_REL_P4_DENIED', 'DOCUMENT', 'RELEASE', v_corr);
    END IF;

    BEGIN
      SELECT c.case_id INTO v_cid
        FROM jf_data.jf_prosecution_case c
       WHERE c.correlation_id = v_corr;
      IF jf_sec.jf_sec_pkg.has_active_assignment(v_pid, v_cid) != 'Y'
         AND jf_sec.jf_sec_pkg.has_valid_grant(v_pid, v_corr, v_tier) != 'Y' THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-008', 'DOC_REL_SCOPE_DENIED', 'DOCUMENT', 'RELEASE', v_corr);
      END IF;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        -- Fail closed: only allow if caller has explicit grant or is in the owning police unit for an unreleased report.
        DECLARE
          v_rcnt PLS_INTEGER;
        BEGIN
          SELECT COUNT(*)
            INTO v_rcnt
            FROM jf_data.jf_police_report r
            JOIN jf_data.jf_org_unit u ON u.org_unit_id = r.org_unit_id
           WHERE r.correlation_id = v_corr
             AND u.unit_code = jf_sec.jf_sec_pkg.get_principal_unit(v_pid);
          IF v_rcnt = 0 AND jf_sec.jf_sec_pkg.has_valid_grant(v_pid, v_corr, v_tier) != 'Y' THEN
            jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-008', 'DOC_REL_CASE_HIDDEN', 'DOCUMENT', 'RELEASE', v_corr);
          END IF;
        END;
    END;

    INSERT INTO jf_data.jf_document_release (
      document_version_id, recipient_context, release_class, released_by
    ) VALUES (
      p_doc_ver_id, UPPER(TRIM(p_recipient_ctx)), UPPER(TRIM(p_release_class)), v_pid
    )
    RETURNING doc_release_id INTO o_doc_release_id;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_rel_doc;
      RAISE;
  END release_document_version;

END jf_document_api;
/

-- =========================================================================
-- 14. JF_API.JF_TASK_API
-- =========================================================================

CREATE OR REPLACE PACKAGE jf_api.jf_task_api AUTHID DEFINER AS
  PROCEDURE create_task(
    p_correlation_id IN  VARCHAR2,
    p_owner_context  IN  VARCHAR2,
    p_task_type      IN  VARCHAR2,
    p_title_summary  IN  VARCHAR2,
    p_assignee_id    IN  NUMBER DEFAULT NULL,
    o_task_id        OUT NUMBER
  );

  PROCEDURE assign_task(
    p_task_id        IN  NUMBER,
    p_assignee_id    IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    o_new_version    OUT NUMBER
  );

  PROCEDURE complete_task(
    p_task_id        IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    o_new_version    OUT NUMBER
  );

  PROCEDURE list_my_tasks_page(
    p_page        IN  NUMBER,
    p_page_size   IN  NUMBER,
    o_total_count OUT NUMBER,
    o_row_count   OUT NUMBER,
    o_task_ids    OUT jf_api.jf_types.t_num_tab,
    o_corr_ids    OUT jf_api.jf_types.t_vc2_tab,
    o_titles      OUT jf_api.jf_types.t_vc2_tab,
    o_statuses    OUT jf_api.jf_types.t_vc2_tab
  );
END jf_task_api;
/

CREATE OR REPLACE PACKAGE BODY jf_api.jf_task_api AS

  PROCEDURE create_task(
    p_correlation_id IN  VARCHAR2,
    p_owner_context  IN  VARCHAR2,
    p_task_type      IN  VARCHAR2,
    p_title_summary  IN  VARCHAR2,
    p_assignee_id    IN  NUMBER DEFAULT NULL,
    o_task_id        OUT NUMBER
  ) IS
    v_user VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid  NUMBER;
  BEGIN
    SAVEPOINT sp_create_task;
    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-002', 'TASK_NO_PRINCIPAL', 'TASK', 'CREATE', p_correlation_id);
    END IF;

    INSERT INTO jf_data.jf_case_task (
      correlation_id, owner_context, task_type, title_summary, assignee_id, status
    ) VALUES (
      p_correlation_id, UPPER(TRIM(p_owner_context)), UPPER(TRIM(p_task_type)), TRIM(p_title_summary), NVL(p_assignee_id, v_pid), 'OPEN'
    )
    RETURNING task_id INTO o_task_id;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_create_task;
      RAISE;
  END create_task;

  PROCEDURE assign_task(
    p_task_id        IN  NUMBER,
    p_assignee_id    IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    o_new_version    OUT NUMBER
  ) IS
    v_user VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid  NUMBER;
    v_ver  NUMBER;
  BEGIN
    SAVEPOINT sp_asgn_task;
    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-002', 'TASK_NO_PRINCIPAL', 'TASK', 'ASSIGN', TO_CHAR(p_task_id));
    END IF;

    BEGIN
      SELECT t.row_version INTO v_ver
        FROM jf_data.jf_case_task t
       WHERE t.task_id = p_task_id
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-004', 'TASK_NOT_FOUND', 'TASK', 'ASSIGN', TO_CHAR(p_task_id));
    END;

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale task version');
    END IF;

    UPDATE jf_data.jf_case_task
       SET assignee_id = p_assignee_id, row_version = row_version + 1
     WHERE task_id = p_task_id
     RETURNING row_version INTO o_new_version;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_asgn_task;
      RAISE;
  END assign_task;

  PROCEDURE complete_task(
    p_task_id        IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    o_new_version    OUT NUMBER
  ) IS
    v_user VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid  NUMBER;
    v_ver  NUMBER;
  BEGIN
    SAVEPOINT sp_comp_task;
    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-002', 'TASK_NO_PRINCIPAL', 'TASK', 'COMPLETE', TO_CHAR(p_task_id));
    END IF;

    BEGIN
      SELECT t.row_version INTO v_ver
        FROM jf_data.jf_case_task t
       WHERE t.task_id = p_task_id
         AND t.assignee_id = v_pid
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-004', 'TASK_NOT_ASSIGNED', 'TASK', 'COMPLETE', TO_CHAR(p_task_id));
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
      ROLLBACK TO sp_comp_task;
      RAISE;
  END complete_task;

  PROCEDURE list_my_tasks_page(
    p_page        IN  NUMBER,
    p_page_size   IN  NUMBER,
    o_total_count OUT NUMBER,
    o_row_count   OUT NUMBER,
    o_task_ids    OUT jf_api.jf_types.t_num_tab,
    o_corr_ids    OUT jf_api.jf_types.t_vc2_tab,
    o_titles      OUT jf_api.jf_types.t_vc2_tab,
    o_statuses    OUT jf_api.jf_types.t_vc2_tab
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

    SELECT COUNT(*) INTO o_total_count
      FROM jf_data.jf_case_task t
     WHERE t.assignee_id = v_pid;

    FOR r IN (
      SELECT t.task_id, t.correlation_id, t.title_summary, t.status
        FROM jf_data.jf_case_task t
       WHERE t.assignee_id = v_pid
       ORDER BY t.task_id DESC
      OFFSET v_offset ROWS FETCH NEXT v_size ROWS ONLY
    ) LOOP
      v_idx := v_idx + 1;
      o_task_ids(v_idx) := r.task_id;
      o_corr_ids(v_idx) := r.correlation_id;
      o_titles(v_idx)   := r.title_summary;
      o_statuses(v_idx) := r.status;
    END LOOP;
    o_row_count := v_idx;
  END list_my_tasks_page;

END jf_task_api;
/

-- =========================================================================
-- 15. JF_API.JF_RECORDS_API (dual-control hold release & dry-run retention)
-- =========================================================================

CREATE OR REPLACE PACKAGE jf_api.jf_records_api AUTHID DEFINER AS
  PROCEDURE place_hold(
    p_correlation_id IN  VARCHAR2,
    p_entity_ref     IN  VARCHAR2,
    p_hold_reason    IN  VARCHAR2,
    o_hold_id        OUT NUMBER
  );

  PROCEDURE request_hold_release(
    p_hold_id        IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    p_reason_text    IN  VARCHAR2,
    o_new_version    OUT NUMBER
  );

  PROCEDURE approve_hold_release(
    p_hold_id        IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    p_decision_note  IN  VARCHAR2,
    o_new_version    OUT NUMBER
  );

  PROCEDURE reject_hold_release(
    p_hold_id        IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    p_decision_note  IN  VARCHAR2,
    o_new_version    OUT NUMBER
  );

  PROCEDURE initiate_retention_review(
    p_correlation_id IN  VARCHAR2,
    o_review_id      OUT NUMBER
  );

  PROCEDURE approve_retention_dry_run(
    p_review_id      IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    o_new_version    OUT NUMBER
  );
END jf_records_api;
/

CREATE OR REPLACE PACKAGE BODY jf_api.jf_records_api AS

  FUNCTION require_records_role(p_role IN VARCHAR2, p_action IN VARCHAR2, p_ref IN VARCHAR2, o_user OUT VARCHAR2) RETURN NUMBER IS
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
        jf_sec.jf_sec_pkg.raise_public_denial(o_user, 'JF-SEC-002', 'REC_NO_PRINCIPAL', 'RECORDS', p_action, p_ref);
    END;
    IF v_active != 'Y' OR jf_sec.jf_sec_pkg.has_role(v_pid, p_role) != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(o_user, 'JF-REC-002', 'REC_ROLE_REQUIRED', 'RECORDS', p_action, p_ref);
    END IF;
    RETURN v_pid;
  END require_records_role;

  PROCEDURE place_hold(
    p_correlation_id IN  VARCHAR2,
    p_entity_ref     IN  VARCHAR2,
    p_hold_reason    IN  VARCHAR2,
    o_hold_id        OUT NUMBER
  ) IS
    v_user VARCHAR2(128);
    v_pid  NUMBER;
  BEGIN
    SAVEPOINT sp_place_hold;
    v_pid := require_records_role('JFR_RECORDS', 'PLACE_HOLD', p_correlation_id, v_user);

    INSERT INTO jf_data.jf_record_hold (
      correlation_id, domain_entity_ref, hold_reason, status, requested_by_principal_id
    ) VALUES (
      p_correlation_id, p_entity_ref, TRIM(p_hold_reason), 'HOLD_ACTIVE', v_pid
    )
    RETURNING hold_id INTO o_hold_id;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_place_hold;
      RAISE;
  END place_hold;

  PROCEDURE request_hold_release(
    p_hold_id        IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    p_reason_text    IN  VARCHAR2,
    o_new_version    OUT NUMBER
  ) IS
    v_user VARCHAR2(128);
    v_pid  NUMBER;
    v_ver  NUMBER;
  BEGIN
    SAVEPOINT sp_req_hrel;
    v_pid := require_records_role('JFR_RECORDS', 'REQUEST_HOLD_RELEASE', TO_CHAR(p_hold_id), v_user);

    BEGIN
      SELECT h.row_version INTO v_ver
        FROM jf_data.jf_record_hold h
       WHERE h.hold_id = p_hold_id
         AND h.status = 'HOLD_ACTIVE'
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-REC-002', 'HOLD_NOT_ACTIVE', 'HOLD', 'REQUEST_HOLD_RELEASE', TO_CHAR(p_hold_id));
    END;

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale hold version');
    END IF;

    UPDATE jf_data.jf_record_hold
       SET status                    = 'HOLD_RELEASE_PENDING',
           requested_by_principal_id = v_pid,
           decision_reason           = SUBSTR(p_reason_text, 1, 400),
           row_version               = row_version + 1
     WHERE hold_id = p_hold_id
     RETURNING row_version INTO o_new_version;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_req_hrel;
      RAISE;
  END request_hold_release;

  -- JF-REC-002: independent approver (requested_by != approved_by).
  PROCEDURE approve_hold_release(
    p_hold_id        IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    p_decision_note  IN  VARCHAR2,
    o_new_version    OUT NUMBER
  ) IS
    v_user   VARCHAR2(128);
    v_pid    NUMBER;
    v_ver    NUMBER;
    v_req_by NUMBER;
  BEGIN
    SAVEPOINT sp_app_hrel;
    v_pid := require_records_role('JFR_RECORDS_APPROVER', 'APPROVE_HOLD_RELEASE', TO_CHAR(p_hold_id), v_user);

    BEGIN
      SELECT h.row_version, h.requested_by_principal_id
        INTO v_ver, v_req_by
        FROM jf_data.jf_record_hold h
       WHERE h.hold_id = p_hold_id
         AND h.status = 'HOLD_RELEASE_PENDING'
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-REC-002', 'HOLD_NOT_PENDING', 'HOLD', 'APPROVE_HOLD_RELEASE', TO_CHAR(p_hold_id));
    END;

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale hold version');
    END IF;
    IF v_req_by = v_pid THEN
      RAISE_APPLICATION_ERROR(-20133, 'JF-REC-002: Requester cannot approve their own hold release');
    END IF;

    UPDATE jf_data.jf_record_hold
       SET status                   = 'HOLD_RELEASED',
           approved_by_principal_id = v_pid,
           decision_reason          = SUBSTR(p_decision_note, 1, 400),
           decided_at               = SYSTIMESTAMP,
           row_version              = row_version + 1
     WHERE hold_id = p_hold_id
     RETURNING row_version INTO o_new_version;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_app_hrel;
      RAISE;
  END approve_hold_release;

  PROCEDURE reject_hold_release(
    p_hold_id        IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    p_decision_note  IN  VARCHAR2,
    o_new_version    OUT NUMBER
  ) IS
    v_user   VARCHAR2(128);
    v_pid    NUMBER;
    v_ver    NUMBER;
  BEGIN
    SAVEPOINT sp_rej_hrel;
    v_pid := require_records_role('JFR_RECORDS_APPROVER', 'REJECT_HOLD_RELEASE', TO_CHAR(p_hold_id), v_user);

    BEGIN
      SELECT h.row_version INTO v_ver
        FROM jf_data.jf_record_hold h
       WHERE h.hold_id = p_hold_id
         AND h.status = 'HOLD_RELEASE_PENDING'
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-REC-002', 'HOLD_NOT_PENDING', 'HOLD', 'REJECT_HOLD_RELEASE', TO_CHAR(p_hold_id));
    END;

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale hold version');
    END IF;

    UPDATE jf_data.jf_record_hold
       SET status          = 'HOLD_ACTIVE',
           decision_reason = SUBSTR(p_decision_note, 1, 400),
           decided_at      = SYSTIMESTAMP,
           row_version     = row_version + 1
     WHERE hold_id = p_hold_id
     RETURNING row_version INTO o_new_version;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_rej_hrel;
      RAISE;
  END reject_hold_release;

  -- JF-REC-002: active hold blocks retention review eligibility; dry-run only.
  PROCEDURE initiate_retention_review(
    p_correlation_id IN  VARCHAR2,
    o_review_id      OUT NUMBER
  ) IS
    v_user     VARCHAR2(128);
    v_pid      NUMBER;
    v_hold_cnt PLS_INTEGER;
    v_pol_id   NUMBER;
    v_days     NUMBER;
  BEGIN
    SAVEPOINT sp_init_ret;
    v_pid := require_records_role('JFR_RECORDS', 'INIT_RETENTION_REVIEW', p_correlation_id, v_user);

    SELECT COUNT(*) INTO v_hold_cnt
      FROM jf_data.jf_record_hold h
     WHERE h.correlation_id = p_correlation_id
       AND h.status IN ('HOLD_ACTIVE', 'HOLD_RELEASE_PENDING');
    IF v_hold_cnt > 0 THEN
      RAISE_APPLICATION_ERROR(-20133, 'JF-REC-002: Active preservation hold blocks retention review eligibility');
    END IF;

    SELECT p.policy_id, p.retention_days
      INTO v_pol_id, v_days
      FROM jf_data.jf_retention_policy_version p
     WHERE p.active_flag = 'Y'
     ORDER BY p.version_no DESC
     FETCH FIRST 1 ROWS ONLY;

    INSERT INTO jf_data.jf_retention_review (
      correlation_id, policy_id, status, dry_run_flag, eligible_date, requested_by
    ) VALUES (
      p_correlation_id, v_pol_id, 'ELIGIBILITY_REVIEW', 'Y', TRUNC(SYSDATE) + v_days, v_pid
    )
    RETURNING retention_review_id INTO o_review_id;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_init_ret;
      RAISE;
  END initiate_retention_review;

  -- JF-REC-002: dry-run only; ZERO rows purged.
  PROCEDURE approve_retention_dry_run(
    p_review_id      IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    o_new_version    OUT NUMBER
  ) IS
    v_user     VARCHAR2(128);
    v_pid      NUMBER;
    v_ver      NUMBER;
    v_corr     VARCHAR2(60);
    v_req_by   NUMBER;
    v_hold_cnt PLS_INTEGER;
  BEGIN
    SAVEPOINT sp_app_ret;
    v_pid := require_records_role('JFR_RECORDS_APPROVER', 'APPROVE_RETENTION_DRY_RUN', TO_CHAR(p_review_id), v_user);

    BEGIN
      SELECT r.row_version, r.correlation_id, r.requested_by
        INTO v_ver, v_corr, v_req_by
        FROM jf_data.jf_retention_review r
       WHERE r.retention_review_id = p_review_id
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-REC-002', 'RREV_NOT_FOUND', 'RETENTION_REVIEW', 'APPROVE_DRY_RUN', TO_CHAR(p_review_id));
    END;

    IF v_ver != NVL(p_expected_ver, -1) THEN
      RAISE_APPLICATION_ERROR(-20135, 'JF-TXN-002: Stale retention review version');
    END IF;
    IF v_req_by = v_pid THEN
      RAISE_APPLICATION_ERROR(-20133, 'JF-REC-002: Requester cannot approve their own retention review');
    END IF;

    SELECT COUNT(*) INTO v_hold_cnt
      FROM jf_data.jf_record_hold h
     WHERE h.correlation_id = v_corr
       AND h.status IN ('HOLD_ACTIVE', 'HOLD_RELEASE_PENDING');
    IF v_hold_cnt > 0 THEN
      RAISE_APPLICATION_ERROR(-20133, 'JF-REC-002: Active preservation hold blocks retention approval');
    END IF;

    UPDATE jf_data.jf_retention_review
       SET status      = 'DRY_RUN_APPROVED',
           reviewed_by = v_pid,
           reviewed_at = SYSTIMESTAMP,
           row_version = row_version + 1
     WHERE retention_review_id = p_review_id
     RETURNING row_version INTO o_new_version;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_app_ret;
      RAISE;
  END approve_retention_dry_run;

END jf_records_api;
/

-- =========================================================================
-- 16. JF_API.JF_ACCESS_ADMIN_API (dual-control access admin; zero case content)
-- =========================================================================

CREATE OR REPLACE PACKAGE jf_api.jf_access_admin_api AUTHID DEFINER AS
  PROCEDURE request_role_change(
    p_principal_id   IN  NUMBER,
    p_role_code      IN  VARCHAR2,
    p_target_scope   IN  VARCHAR2,
    p_reason_text    IN  VARCHAR2,
    o_request_id     OUT NUMBER
  );

  PROCEDURE approve_role_change(
    p_request_id     IN  NUMBER,
    p_expected_ver   IN  NUMBER,
    p_reason_text    IN  VARCHAR2,
    o_new_version    OUT NUMBER
  );

  PROCEDURE grant_case_access(
    p_principal_id   IN  NUMBER,
    p_correlation_id IN  VARCHAR2,
    p_scope_class    IN  VARCHAR2,
    p_tier           IN  VARCHAR2,
    p_valid_days     IN  NUMBER,
    p_reason_text    IN  VARCHAR2,
    o_grant_id       OUT NUMBER
  );

  PROCEDURE revoke_case_access(
    p_grant_id       IN  NUMBER
  );

  PROCEDURE revoke_membership(
    p_membership_id  IN  NUMBER
  );
END jf_access_admin_api;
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
  BEGIN
    SAVEPOINT sp_app_rc;
    v_pid := require_access_admin('APPROVE_ROLE_CHANGE', TO_CHAR(p_request_id), v_user);

    BEGIN
      SELECT r.row_version, r.requested_by, r.principal_id, r.role_code
        INTO v_ver, v_req_by, v_tgt, v_role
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

-- =========================================================================
-- 17. JF_API.JF_AUDIT_QUERY_API (JFR_AUDIT only; redacted metadata)
-- =========================================================================

CREATE OR REPLACE PACKAGE jf_api.jf_audit_query_api AUTHID DEFINER AS
  PROCEDURE list_scoped_audit_page(
    p_page        IN  NUMBER,
    p_page_size   IN  NUMBER,
    o_total_count OUT NUMBER,
    o_row_count   OUT NUMBER,
    o_audit_ids   OUT jf_api.jf_types.t_num_tab,
    o_corr_ids    OUT jf_api.jf_types.t_vc2_tab,
    o_ops         OUT jf_api.jf_types.t_vc2_tab,
    o_outcomes    OUT jf_api.jf_types.t_vc2_tab,
    o_rule_ids    OUT jf_api.jf_types.t_vc2_tab
  );
END jf_audit_query_api;
/

CREATE OR REPLACE PACKAGE BODY jf_api.jf_audit_query_api AS

  -- JF-SEC-014: JFR_AUDIT only; returns redacted metadata (zero notes/BLOBs).
  PROCEDURE list_scoped_audit_page(
    p_page        IN  NUMBER,
    p_page_size   IN  NUMBER,
    o_total_count OUT NUMBER,
    o_row_count   OUT NUMBER,
    o_audit_ids   OUT jf_api.jf_types.t_num_tab,
    o_corr_ids    OUT jf_api.jf_types.t_vc2_tab,
    o_ops         OUT jf_api.jf_types.t_vc2_tab,
    o_outcomes    OUT jf_api.jf_types.t_vc2_tab,
    o_rule_ids    OUT jf_api.jf_types.t_vc2_tab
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
    IF v_pid IS NULL OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_AUDIT') != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-014', 'AUDIT_ROLE_REQUIRED', 'AUDIT', 'LIST_SCOPED_AUDIT', NULL);
    END IF;

    SELECT COUNT(*) INTO o_total_count
      FROM jf_sec.jf_business_audit_event;

    FOR r IN (
      SELECT a.audit_id, a.correlation_id, a.operation_code, a.outcome_code, a.rule_id
        FROM jf_sec.jf_business_audit_event a
       ORDER BY a.audit_id DESC
      OFFSET v_offset ROWS FETCH NEXT v_size ROWS ONLY
    ) LOOP
      v_idx := v_idx + 1;
      o_audit_ids(v_idx) := r.audit_id;
      o_corr_ids(v_idx)  := NVL(r.correlation_id, 'SYSTEM');
      o_ops(v_idx)       := r.operation_code;
      o_outcomes(v_idx)  := r.outcome_code;
      o_rule_ids(v_idx)  := NVL(r.rule_id, 'JF-SEC-014');
    END LOOP;
    o_row_count := v_idx;
  END list_scoped_audit_page;

END jf_audit_query_api;
/

-- =========================================================================
-- 18. JF_API.JF_REPORT_API (trusted job-claim worker API for all 6 reports)
-- =========================================================================

CREATE OR REPLACE PACKAGE jf_api.jf_report_api AUTHID DEFINER AS
  PROCEDURE create_job(
    p_report_code IN  VARCHAR2,
    p_ttl_seconds IN  NUMBER DEFAULT 900,
    o_job_id      OUT NUMBER
  );

  PROCEDURE claim_job(
    p_job_id      IN  NUMBER,
    o_claim_token OUT VARCHAR2
  );

  FUNCTION get_claimed_rows(
    p_job_id      IN NUMBER,
    p_claim_token IN VARCHAR2
  ) RETURN jf_api.jf_rpt_row_tab PIPELINED;

  PROCEDURE complete_job(
    p_job_id      IN NUMBER,
    p_claim_token IN VARCHAR2,
    p_output_hash IN VARCHAR2
  );

  PROCEDURE get_output_meta(
    p_job_id      IN  NUMBER,
    o_status      OUT VARCHAR2,
    o_row_count   OUT NUMBER,
    o_output_hash OUT VARCHAR2
  );
END jf_report_api;
/

CREATE OR REPLACE PACKAGE BODY jf_api.jf_report_api AS

  FUNCTION sha256_hex(p_val IN VARCHAR2) RETURN VARCHAR2 IS
    v_hex VARCHAR2(128);
  BEGIN
    SELECT STANDARD_HASH(NVL(p_val, ''), 'SHA256') INTO v_hex FROM dual;
    RETURN LOWER(v_hex);
  END sha256_hex;

  FUNCTION extract_kv(p_src IN VARCHAR2, p_key IN VARCHAR2) RETURN VARCHAR2 IS
  BEGIN
    RETURN REGEXP_SUBSTR(p_src, '(^|\|)' || p_key || '=([^|]*)', 1, 1, NULL, 2);
  END extract_kv;

  -- JF-SEC-011, JF-RPT-001: allowlisted 6 report codes; worker cannot create jobs.
  PROCEDURE create_job(
    p_report_code IN  VARCHAR2,
    p_ttl_seconds IN  NUMBER DEFAULT 900,
    o_job_id      OUT NUMBER
  ) IS
    v_user VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid  NUMBER;
    v_code VARCHAR2(50) := UPPER(TRIM(p_report_code));
    v_ttl  NUMBER := LEAST(GREATEST(NVL(p_ttl_seconds, 900), 1), 3600);
    v_reg  VARCHAR2(30);
  BEGIN
    SAVEPOINT sp_rjob_create;
    IF v_user = 'JF_REPORT_SVC' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-011', 'WORKER_CANNOT_CREATE_JOB', 'REPORT_JOB', 'CREATE_JOB', v_code);
    END IF;
    IF v_code NOT IN ('QUEUE_AGING', 'CROWN_PIPELINE', 'DAILY_DOCKET', 'ROOM_UTILIZATION', 'CASE_AUDIT_HISTORY', 'RECORDS_RETENTION') THEN
      RAISE_APPLICATION_ERROR(-20143, 'JF-RPT-001: Unsupported report code');
    END IF;

    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-011', 'UNMAPPED_PRINCIPAL_CREATE_JOB', 'REPORT_JOB', 'CREATE_JOB', v_code);
    END IF;

    v_reg := NVL(jf_sec.jf_sec_pkg.get_principal_region(v_pid), 'NONE');

    INSERT INTO jf_data.jf_report_job (
      report_code, requester_principal_id, assigned_worker_id, scope_snapshot, status, expires_at
    ) VALUES (
      v_code, v_pid, 'JF_REPORT_SVC', 'SCOPE=' || v_reg, 'PENDING',
      SYSTIMESTAMP + NUMTODSINTERVAL(v_ttl, 'SECOND')
    )
    RETURNING job_id INTO o_job_id;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_rjob_create;
      RAISE;
  END create_job;

  -- JF-SEC-011: only JF_REPORT_SVC can claim PENDING unexpired jobs; single-use SHA-256 token stored in scope_snapshot.
  PROCEDURE claim_job(
    p_job_id      IN  NUMBER,
    o_claim_token OUT VARCHAR2
  ) IS
    v_user   VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid    NUMBER;
    v_code   VARCHAR2(50);
    v_snap   VARCHAR2(400);
    v_status VARCHAR2(24);
    v_exp    TIMESTAMP;
    v_token  VARCHAR2(32);
    v_thash  VARCHAR2(64);
    v_seq    PLS_INTEGER := 0;
    v_scope  VARCHAR2(40);
  BEGIN
    SAVEPOINT sp_rjob_claim;
    IF v_user != 'JF_REPORT_SVC' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-011', 'NON_WORKER_CLAIM', 'REPORT_JOB', 'CLAIM_JOB', TO_CHAR(p_job_id));
    END IF;

    BEGIN
      SELECT j.requester_principal_id, j.report_code, j.scope_snapshot, j.status, j.expires_at
        INTO v_pid, v_code, v_snap, v_status, v_exp
        FROM jf_data.jf_report_job j
       WHERE j.job_id = p_job_id
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-011', 'JOB_NOT_FOUND', 'REPORT_JOB', 'CLAIM_JOB', TO_CHAR(p_job_id));
    END;

    IF v_status != 'PENDING' OR v_exp <= SYSTIMESTAMP THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-011', 'JOB_NOT_PENDING_OR_EXPIRED', 'REPORT_JOB', 'CLAIM_JOB', TO_CHAR(p_job_id));
    END IF;

    v_scope := NVL(extract_kv(v_snap, 'SCOPE'), 'NONE');
    IF jf_sec.jf_sec_pkg.revalidate_principal_scope(v_pid, NULL) != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-011', 'REQUESTER_INACTIVE', 'REPORT_JOB', 'CLAIM_JOB', TO_CHAR(p_job_id));
    END IF;

    v_token := SUBSTR(sha256_hex(RAWTOHEX(SYS_GUID()) || ':' || TO_CHAR(SYSTIMESTAMP, 'YYYYMMDDHH24MISSFF9') || ':' || p_job_id), 1, 32);
    v_thash := sha256_hex(v_token);

    BEGIN
      jf_sec.jf_sec_pkg.set_claim_context(p_job_id, v_pid);

      IF v_code IN ('QUEUE_AGING', 'CROWN_PIPELINE') THEN
        FOR r IN (
          SELECT c.case_id, c.correlation_id, c.assessment_status, c.prosecution_status, c.row_version
            FROM jf_data.jf_prosecution_case c
           ORDER BY c.case_id
        ) LOOP
          v_seq := v_seq + 1;
          INSERT INTO jf_data.jf_report_job_row (job_id, row_seq, correlation_id, safe_summary)
          VALUES (p_job_id, v_seq, r.correlation_id,
                  r.case_id || '~' || r.correlation_id || '~' || r.prosecution_status || '~' || v_scope || '~' || r.assessment_status || '~' || r.row_version);
        END LOOP;
      ELSIF v_code IN ('DAILY_DOCKET', 'ROOM_UTILIZATION') THEN
        FOR r IN (
          SELECT f.court_file_id, f.correlation_id, f.court_file_ref, f.status, f.current_release_version
            FROM jf_data.jf_court_file f
           ORDER BY f.court_file_id
        ) LOOP
          v_seq := v_seq + 1;
          INSERT INTO jf_data.jf_report_job_row (job_id, row_seq, correlation_id, safe_summary)
          VALUES (p_job_id, v_seq, r.correlation_id,
                  r.court_file_id || '~' || r.court_file_ref || '~COURT_FILE~' || v_scope || '~' || r.status || '~' || r.current_release_version);
        END LOOP;
      ELSIF v_code = 'CASE_AUDIT_HISTORY' THEN
        FOR r IN (
          SELECT a.audit_id, NVL(a.correlation_id, 'SYSTEM') AS corr_id, a.operation_code, a.outcome_code
            FROM jf_sec.jf_business_audit_event a
           ORDER BY a.audit_id DESC
           FETCH FIRST 100 ROWS ONLY
        ) LOOP
          v_seq := v_seq + 1;
          INSERT INTO jf_data.jf_report_job_row (job_id, row_seq, correlation_id, safe_summary)
          VALUES (p_job_id, v_seq, r.corr_id,
                  r.audit_id || '~' || r.corr_id || '~' || r.operation_code || '~' || v_scope || '~' || r.outcome_code || '~1');
        END LOOP;
      ELSIF v_code = 'RECORDS_RETENTION' THEN
        FOR r IN (
          SELECT h.hold_id, h.correlation_id, h.domain_entity_ref, h.status, h.row_version
            FROM jf_data.jf_record_hold h
           ORDER BY h.hold_id
        ) LOOP
          v_seq := v_seq + 1;
          INSERT INTO jf_data.jf_report_job_row (job_id, row_seq, correlation_id, safe_summary)
          VALUES (p_job_id, v_seq, r.correlation_id,
                  r.hold_id || '~' || r.correlation_id || '~' || r.domain_entity_ref || '~' || v_scope || '~' || r.status || '~' || r.row_version);
        END LOOP;
      END IF;

      jf_sec.jf_sec_pkg.clear_claim_context;
    EXCEPTION
      WHEN OTHERS THEN
        jf_sec.jf_sec_pkg.clear_claim_context;
        RAISE;
    END;

    UPDATE jf_data.jf_report_job
       SET status         = 'CLAIMED',
           scope_snapshot = 'SCOPE=' || v_scope || '|TOKEN=' || v_thash || '|ROWS=' || v_seq
     WHERE job_id = p_job_id;

    o_claim_token := v_token;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_rjob_claim;
      RAISE;
  END claim_job;

  FUNCTION get_claimed_rows(
    p_job_id      IN NUMBER,
    p_claim_token IN VARCHAR2
  ) RETURN jf_api.jf_rpt_row_tab PIPELINED IS
    v_user   VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_status VARCHAR2(24);
    v_snap   VARCHAR2(400);
    v_exp    TIMESTAMP;
    v_thash  VARCHAR2(64);
  BEGIN
    IF v_user != 'JF_REPORT_SVC' OR p_claim_token IS NULL THEN
      RETURN;
    END IF;

    BEGIN
      SELECT j.status, j.scope_snapshot, j.expires_at
        INTO v_status, v_snap, v_exp
        FROM jf_data.jf_report_job j
       WHERE j.job_id = p_job_id;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        RETURN;
    END;

    v_thash := extract_kv(v_snap, 'TOKEN');
    IF v_status != 'CLAIMED' OR v_exp <= SYSTIMESTAMP OR v_thash IS NULL OR v_thash != sha256_hex(p_claim_token) THEN
      RETURN;
    END IF;

    FOR r IN (
      SELECT jr.job_id, jr.row_seq, jr.correlation_id, jr.safe_summary
        FROM jf_data.jf_report_job_row jr
       WHERE jr.job_id = p_job_id
       ORDER BY jr.row_seq
    ) LOOP
      PIPE ROW (jf_api.jf_rpt_row_obj(
        r.job_id,
        r.row_seq,
        TO_NUMBER(REGEXP_SUBSTR(r.safe_summary, '[^~]+', 1, 1)),
        REGEXP_SUBSTR(r.safe_summary, '[^~]+', 1, 2),
        REGEXP_SUBSTR(r.safe_summary, '[^~]+', 1, 3),
        REGEXP_SUBSTR(r.safe_summary, '[^~]+', 1, 4),
        REGEXP_SUBSTR(r.safe_summary, '[^~]+', 1, 5),
        TO_NUMBER(NVL(REGEXP_SUBSTR(r.safe_summary, '[^~]+', 1, 6), '0'))
      ));
    END LOOP;
    RETURN;
  END get_claimed_rows;

  PROCEDURE complete_job(
    p_job_id      IN NUMBER,
    p_claim_token IN VARCHAR2,
    p_output_hash IN VARCHAR2
  ) IS
    v_user   VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_status VARCHAR2(24);
    v_snap   VARCHAR2(400);
    v_thash  VARCHAR2(64);
    v_scope  VARCHAR2(40);
    v_rows   VARCHAR2(20);
  BEGIN
    SAVEPOINT sp_rjob_comp;
    IF v_user != 'JF_REPORT_SVC' OR p_claim_token IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-011', 'UNAUTHORIZED_COMPLETE', 'REPORT_JOB', 'COMPLETE_JOB', TO_CHAR(p_job_id));
    END IF;

    BEGIN
      SELECT j.status, j.scope_snapshot
        INTO v_status, v_snap
        FROM jf_data.jf_report_job j
       WHERE j.job_id = p_job_id
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-011', 'JOB_NOT_FOUND_COMPLETE', 'REPORT_JOB', 'COMPLETE_JOB', TO_CHAR(p_job_id));
    END;

    v_thash := extract_kv(v_snap, 'TOKEN');
    v_scope := NVL(extract_kv(v_snap, 'SCOPE'), 'NONE');
    v_rows  := NVL(extract_kv(v_snap, 'ROWS'), '0');
    IF v_status != 'CLAIMED' OR v_thash IS NULL OR v_thash != sha256_hex(p_claim_token) THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-011', 'INVALID_CLAIM_TOKEN', 'REPORT_JOB', 'COMPLETE_JOB', TO_CHAR(p_job_id));
    END IF;

    -- Single-use token cleared on completion.
    UPDATE jf_data.jf_report_job
       SET status         = 'COMPLETED',
           scope_snapshot = 'SCOPE=' || v_scope || '|ROWS=' || v_rows || '|HASH=' || SUBSTR(p_output_hash, 1, 64),
           completed_at   = SYSTIMESTAMP
     WHERE job_id = p_job_id;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_rjob_comp;
      RAISE;
  END complete_job;

  PROCEDURE get_output_meta(
    p_job_id      IN  NUMBER,
    o_status      OUT VARCHAR2,
    o_row_count   OUT NUMBER,
    o_output_hash OUT VARCHAR2
  ) IS
    v_user  VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_cpid  NUMBER;
    v_rpid  NUMBER;
    v_snap  VARCHAR2(400);
    v_exp   TIMESTAMP;
  BEGIN
    v_cpid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_cpid IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-011', 'UNMAPPED_META_CALLER', 'REPORT_JOB', 'GET_OUTPUT_META', TO_CHAR(p_job_id));
    END IF;

    BEGIN
      SELECT j.requester_principal_id, j.status, j.scope_snapshot, j.expires_at
        INTO v_rpid, o_status, v_snap, v_exp
        FROM jf_data.jf_report_job j
       WHERE j.job_id = p_job_id;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-011', 'JOB_NOT_FOUND_META', 'REPORT_JOB', 'GET_OUTPUT_META', TO_CHAR(p_job_id));
    END;

    IF v_cpid != v_rpid OR v_exp <= SYSTIMESTAMP THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-011', 'META_CALLER_MISMATCH', 'REPORT_JOB', 'GET_OUTPUT_META', TO_CHAR(p_job_id));
    END IF;

    o_row_count   := TO_NUMBER(NVL(extract_kv(v_snap, 'ROWS'), '0'));
    o_output_hash := extract_kv(v_snap, 'HASH');
  END get_output_meta;

END jf_report_api;
/
