-- 22_process_bar_api.sql (Wave 7B): agency-specific process bar data. New package jf_api.jf_process_api only.
-- VISUALIZATION, not enforcement: it reports recorded milestones; every state change still goes through the existing
-- workflow APIs. Each agency has an INDEPENDENT lifecycle; this API reads only the caller's own context tables.
-- States use the existing JfProcessBar vocabulary: done, current, todo, waiting, unknown, success.
-- 'unknown' = the record is past this stage but no recorded milestone proves it (never inferred as done), or the
-- supporting record is missing; 'todo' = not reached. Cross-agency facts appear only through the trusted handoff
-- rows the context already owns (for example the court receipt). Uniform ORA-20100 denial for other roles or invisible rows.
-- Pure ASCII. No COMMIT. Run after sql/21 (or any time after sql/09) as the admin via run_sql_file.py.

CREATE OR REPLACE PACKAGE jf_api.jf_process_api AUTHID DEFINER AS
  -- p_context: POLICE (key = investigation_id), CROWN (key = case_id), COURT (key = court_file_id)
  PROCEDURE get_process_bar(
    p_context  IN  VARCHAR2,
    p_key_id   IN  NUMBER,
    o_stages   OUT VARCHAR2,
    o_states   OUT VARCHAR2,
    o_detail   OUT VARCHAR2
  );
  -- Same data keyed by the shared correlation id (case workspace). The key is resolved inside the caller's own
  -- context tables, so another agency's record is not found and gets the uniform denial.
  PROCEDURE get_process_bar_by_corr(
    p_context  IN  VARCHAR2,
    p_corr_id  IN  VARCHAR2,
    o_stages   OUT VARCHAR2,
    o_states   OUT VARCHAR2,
    o_detail   OUT VARCHAR2
  );
END jf_process_api;
/

CREATE OR REPLACE PACKAGE BODY jf_api.jf_process_api AS

  FUNCTION ev(p_agg IN VARCHAR2, p_corr IN VARCHAR2, p_to IN VARCHAR2) RETURN BOOLEAN IS
    n PLS_INTEGER;
  BEGIN
    SELECT COUNT(*) INTO n FROM jf_sec.jf_workflow_event w
     WHERE w.aggregate_name = p_agg AND w.correlation_id = p_corr AND w.to_status = p_to;
    RETURN n > 0;
  END ev;

  PROCEDURE deny(p_user IN VARCHAR2, p_code IN VARCHAR2, p_key IN NUMBER) IS
  BEGIN
    jf_sec.jf_sec_pkg.raise_public_denial(p_user, 'JF-SEC-003', p_code, 'PROCESS_BAR', 'GET_PROCESS_BAR', TO_CHAR(p_key));
  END deny;

  PROCEDURE get_process_bar(
    p_context  IN  VARCHAR2,
    p_key_id   IN  NUMBER,
    o_stages   OUT VARCHAR2,
    o_states   OUT VARCHAR2,
    o_detail   OUT VARCHAR2
  ) IS
    v_user VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid  NUMBER;
    v_ctx  VARCHAR2(20) := UPPER(p_context);
    s1 VARCHAR2(12); s2 VARCHAR2(12); s3 VARCHAR2(12); s4 VARCHAR2(12); s5 VARCHAR2(12); s6 VARCHAR2(12);
    -- police
    v_inv_status VARCHAR2(30); v_corr VARCHAR2(60); v_rep VARCHAR2(30); v_has_rep BOOLEAN := FALSE;
    e_rev BOOLEAN; e_sub BOOLEAN; e_ack BOOLEAN;
    -- crown
    v_as VARCHAR2(30); v_ps VARCHAR2(30); v_in VARCHAR2(30); v_rl VARCHAR2(30); v_srev NUMBER;
    -- court
    v_fs VARCHAR2(30); v_rc VARCHAR2(30); v_receipt NUMBER;
    v_key NUMBER := p_key_id; v_has_file BOOLEAN := TRUE;
    n_h PLS_INTEGER; n_sched PLS_INTEGER; n_req PLS_INTEGER; n_comp PLS_INTEGER; n_adj PLS_INTEGER; n_open_adj PLS_INTEGER;
  BEGIN
    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL THEN deny(v_user, 'PROCBAR_NO_PRINCIPAL', p_key_id); END IF;

    IF v_ctx = 'POLICE' THEN
      IF jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_POLICE') <> 'Y' AND jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_POLICE_SUP') <> 'Y' THEN
        deny(v_user, 'PROCBAR_POL_ROLE', p_key_id);
      END IF;
      BEGIN
        SELECT i.status, i.correlation_id INTO v_inv_status, v_corr FROM jf_data.jf_police_investigation i WHERE i.investigation_id = p_key_id;
      EXCEPTION WHEN NO_DATA_FOUND THEN deny(v_user, 'PROCBAR_POL_DENIED', p_key_id);
      END;
      BEGIN
        SELECT r.status INTO v_rep FROM jf_data.jf_police_report r WHERE r.investigation_id = p_key_id
         ORDER BY CASE WHEN r.status = 'SUPERSEDED' THEN 0 ELSE 1 END DESC, r.report_id DESC FETCH FIRST 1 ROWS ONLY;
        v_has_rep := TRUE;   -- the current report is the latest one that is not superseded (Wave 7B police persona, PSIM-1)
      EXCEPTION WHEN NO_DATA_FOUND THEN v_has_rep := FALSE;
      END;
      e_rev := ev('POLICE_REPORT', v_corr, 'UNIT_REVIEW');
      e_sub := ev('POLICE_REPORT', v_corr, 'SUBMITTED');
      e_ack := ev('POLICE_REPORT', v_corr, 'ACKNOWLEDGED');
      o_stages := 'Investigation|RCC Draft|Unit Review|Submitted|Acknowledged';
      s1 := CASE WHEN v_inv_status = 'CLOSED' OR v_has_rep THEN 'done' ELSE 'current' END;
      IF NOT v_has_rep THEN
        s2 := 'todo'; s3 := 'todo'; s4 := 'todo'; s5 := 'todo';
      ELSIF v_rep = 'SUPERSEDED' THEN
        s2 := 'unknown'; s3 := 'unknown'; s4 := 'unknown'; s5 := 'unknown';
      ELSE
        s2 := CASE v_rep WHEN 'DRAFT' THEN 'current' WHEN 'RETURNED' THEN 'waiting' ELSE CASE WHEN e_rev THEN 'done' ELSE 'unknown' END END;
        s3 := CASE v_rep WHEN 'UNIT_REVIEW' THEN 'current'
                         WHEN 'SUBMITTED' THEN CASE WHEN e_rev THEN 'done' ELSE 'unknown' END
                         WHEN 'ACKNOWLEDGED' THEN CASE WHEN e_rev THEN 'done' ELSE 'unknown' END
                         ELSE 'todo' END;
        s4 := CASE v_rep WHEN 'SUBMITTED' THEN 'done'   -- the report's own status records this stage
                         WHEN 'ACKNOWLEDGED' THEN CASE WHEN e_sub THEN 'done' ELSE 'unknown' END ELSE 'todo' END;
        s5 := CASE v_rep WHEN 'SUBMITTED' THEN 'waiting'
                         WHEN 'ACKNOWLEDGED' THEN 'success'   -- the report's own status records the acknowledgement
                         ELSE 'todo' END;
      END IF;
      o_states := s1 || '|' || s2 || '|' || s3 || '|' || s4 || '|' || s5;
      o_detail := 'Investigation ' || v_inv_status || '; RCC ' || NVL(CASE WHEN v_has_rep THEN v_rep END, 'none');

    ELSIF v_ctx = 'CROWN' THEN
      IF jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_COUNSEL') <> 'Y' AND jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_CROWN_SUP') <> 'Y'
         AND jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_INTAKE') <> 'Y' THEN
        deny(v_user, 'PROCBAR_CWN_ROLE', p_key_id);
      END IF;
      BEGIN
        SELECT c.assessment_status, c.prosecution_status INTO v_as, v_ps FROM jf_data.jf_prosecution_case c WHERE c.case_id = p_key_id;
      EXCEPTION WHEN NO_DATA_FOUND THEN deny(v_user, 'PROCBAR_CWN_DENIED', p_key_id);
      END;
      BEGIN
        SELECT i.status INTO v_in FROM jf_data.jf_crown_intake i WHERE i.case_id = p_key_id ORDER BY i.intake_id DESC FETCH FIRST 1 ROWS ONLY;
      EXCEPTION WHEN NO_DATA_FOUND THEN v_in := NULL;
      END;
      BEGIN
        SELECT r.status, r.supervisory_review_id INTO v_rl, v_srev FROM jf_data.jf_charging_release r WHERE r.case_id = p_key_id ORDER BY r.release_version DESC FETCH FIRST 1 ROWS ONLY;
      EXCEPTION WHEN NO_DATA_FOUND THEN v_rl := NULL; v_srev := NULL;
      END;
      -- 'Decision' is not a separate lifecycle: per-allegation proposals are made during assessment and made final by the supervisory approval.
      o_stages := 'Intake|Assessment|Supervisory Review|Release|Prosecution';
      s1 := CASE WHEN v_in IS NULL THEN 'unknown' WHEN v_in = 'RETURNED' THEN 'waiting' WHEN v_in IN ('ACCEPTED', 'ROUTED') THEN 'done' ELSE 'current' END;
      IF v_in IS NULL OR v_in NOT IN ('ACCEPTED', 'ROUTED') THEN
        s2 := 'todo'; s3 := 'todo';
      ELSE
        s2 := CASE v_as WHEN 'WAITING_INFORMATION' THEN 'waiting' WHEN 'REVIEW_REQUIRED' THEN 'done' WHEN 'FINALIZED' THEN 'done' ELSE 'current' END;
        -- a release row that cites a supervisory review is the recorded milestone for that review
        -- (supervisory_review_id is rarely populated in practice, so a release row past DRAFT is also the approval milestone)
        -- a FINALIZED assessment alone is NOT a review record (E2/ISS-051): without a milestone the stage is unknown
        s3 := CASE WHEN v_srev IS NOT NULL OR v_rl IN ('APPROVED', 'RELEASED', 'AMENDMENT_PENDING', 'SUPERSEDED') THEN 'done'
                   WHEN v_as = 'FINALIZED' THEN 'unknown'
                   WHEN v_as = 'REVIEW_REQUIRED' THEN 'current' WHEN v_as = 'REVISION_REQUIRED' THEN 'waiting' ELSE 'todo' END;
      END IF;
      s4 := CASE v_rl WHEN 'RELEASED' THEN 'done' WHEN 'AMENDMENT_PENDING' THEN 'waiting' WHEN 'SUPERSEDED' THEN 'unknown'
                      WHEN 'APPROVED' THEN 'current' WHEN 'DRAFT' THEN 'current' ELSE 'todo' END;
      s5 := CASE v_ps WHEN 'CLOSED' THEN 'done' WHEN 'REOPENED' THEN 'waiting' WHEN 'OPEN' THEN 'todo' ELSE 'current' END;
      o_states := s1 || '|' || s2 || '|' || s3 || '|' || s4 || '|' || s5;
      o_detail := 'Intake ' || NVL(v_in, 'none') || '; assessment ' || v_as || '; release ' || NVL(v_rl, 'none') || '; prosecution ' || v_ps;

    ELSIF v_ctx IN ('COURT', 'COURT_RECEIPT') THEN
      IF jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_REGISTRY') <> 'Y' AND jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_SCHED') <> 'Y'
         AND jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_COURT_CLERK') <> 'Y' THEN
        deny(v_user, 'PROCBAR_CRT_ROLE', p_key_id);
      END IF;
      IF v_ctx = 'COURT_RECEIPT' THEN
        -- a referral in the registry inbox: same court lifecycle, keyed by receipt; before registration there is no court file yet
        BEGIN
          SELECT r.status INTO v_rc FROM jf_data.jf_registry_receipt r
           JOIN jf_data.jf_court_location l ON l.location_id = r.location_id
           WHERE r.receipt_id = p_key_id
             AND l.location_code = jf_sec.jf_sec_pkg.get_principal_location(v_pid);  -- explicit: receipts are not row-filtered for every role
        EXCEPTION WHEN NO_DATA_FOUND THEN deny(v_user, 'PROCBAR_CRT_REC_DENIED', p_key_id);
        END;
        BEGIN
          SELECT f.court_file_id INTO v_key FROM jf_data.jf_court_file f WHERE f.receipt_id = p_key_id FETCH FIRST 1 ROWS ONLY;
        EXCEPTION WHEN NO_DATA_FOUND THEN v_has_file := FALSE;
        END;
        IF NOT v_has_file THEN
          o_stages := 'Referral|Registration|Scheduling|Hearings|Disposition|Closure';
          s1 := CASE v_rc WHEN 'PENDING' THEN 'current' WHEN 'CLARIFICATION_REQUESTED' THEN 'waiting' WHEN 'SUPERSEDED' THEN 'unknown' ELSE 'done' END;
          s2 := CASE WHEN v_rc IN ('RECEIVED', 'CLARIFICATION_RESOLVED') THEN 'current' ELSE 'todo' END;
          o_states := s1 || '|' || s2 || '|todo|todo|todo|todo';
          o_detail := 'Referral ' || v_rc || '; no court file yet';
          RETURN;
        END IF;
      END IF;
      BEGIN
        SELECT f.status, f.receipt_id INTO v_fs, v_receipt FROM jf_data.jf_court_file f WHERE f.court_file_id = v_key;
      EXCEPTION WHEN NO_DATA_FOUND THEN deny(v_user, 'PROCBAR_CRT_DENIED', p_key_id);
      END;
      BEGIN
        SELECT r.status INTO v_rc FROM jf_data.jf_registry_receipt r WHERE r.receipt_id = v_receipt;
      EXCEPTION WHEN NO_DATA_FOUND THEN v_rc := NULL;
      END;
      SELECT COUNT(*),
             COUNT(CASE WHEN h.status IN ('SCHEDULED', 'COMPLETED', 'ADJOURNED') THEN 1 END),
             COUNT(CASE WHEN h.status = 'REQUESTED' THEN 1 END),
             COUNT(CASE WHEN h.status = 'COMPLETED' THEN 1 END),
             COUNT(CASE WHEN h.status = 'ADJOURNED' THEN 1 END),
             COUNT(CASE WHEN h.status = 'ADJOURNED'
                         AND NOT EXISTS (SELECT 1 FROM jf_data.jf_hearing x WHERE x.predecessor_hearing_id = h.hearing_id AND x.status <> 'CANCELLED') THEN 1 END)
        INTO n_h, n_sched, n_req, n_comp, n_adj, n_open_adj
        FROM jf_data.jf_hearing h WHERE h.court_file_id = v_key;
      o_stages := 'Referral|Registration|Scheduling|Hearings|Disposition|Closure';
      s1 := CASE v_rc WHEN 'PENDING' THEN 'current' WHEN 'CLARIFICATION_REQUESTED' THEN 'waiting'
                      WHEN 'SUPERSEDED' THEN 'unknown' WHEN NULL THEN 'unknown' ELSE 'done' END;
      IF v_rc IS NULL THEN s1 := 'unknown'; END IF;
      s2 := 'done';  -- the court file exists
      s3 := CASE WHEN n_sched > 0 THEN 'done' WHEN n_req > 0 THEN 'current'
                 WHEN v_fs IN ('REGISTERED', 'PRE_HEARING') THEN 'current' ELSE 'todo' END;
      s4 := CASE WHEN n_open_adj > 0 THEN 'waiting'
                 WHEN n_sched = 0 THEN 'todo'   -- REQUESTED-only hearings are not yet scheduled (E1)
                 WHEN v_fs IN ('DISPOSITION_RECORDED') AND n_comp > 0 THEN 'done'
                 ELSE 'current' END;
      s5 := CASE v_fs WHEN 'DISPOSITION_RECORDED' THEN 'done' ELSE 'todo' END;
      s6 := CASE v_fs WHEN 'ADMIN_CLOSED' THEN 'done' ELSE 'todo' END;
      o_states := s1 || '|' || s2 || '|' || s3 || '|' || s4 || '|' || s5 || '|' || s6;
      o_detail := 'File ' || v_fs || '; receipt ' || NVL(v_rc, 'none') || '; hearings ' || n_h || ' (completed ' || n_comp || ', adjourned ' || n_adj || ')';

    ELSE
      deny(v_user, 'PROCBAR_CONTEXT', p_key_id);
    END IF;
  END get_process_bar;

  PROCEDURE get_process_bar_by_corr(
    p_context  IN  VARCHAR2,
    p_corr_id  IN  VARCHAR2,
    o_stages   OUT VARCHAR2,
    o_states   OUT VARCHAR2,
    o_detail   OUT VARCHAR2
  ) IS
    v_user VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_ctx  VARCHAR2(20) := UPPER(p_context);
    v_id   NUMBER;
  BEGIN
    BEGIN
      IF v_ctx = 'POLICE' THEN
        SELECT i.investigation_id INTO v_id FROM jf_data.jf_police_investigation i WHERE i.correlation_id = p_corr_id FETCH FIRST 1 ROWS ONLY;
      ELSIF v_ctx = 'CROWN' THEN
        SELECT c.case_id INTO v_id FROM jf_data.jf_prosecution_case c WHERE c.correlation_id = p_corr_id FETCH FIRST 1 ROWS ONLY;
      ELSIF v_ctx = 'COURT' THEN
        SELECT f.court_file_id INTO v_id FROM jf_data.jf_court_file f WHERE f.correlation_id = p_corr_id FETCH FIRST 1 ROWS ONLY;
      ELSE
        deny(v_user, 'PROCBAR_CONTEXT', NULL);
      END IF;
    EXCEPTION WHEN NO_DATA_FOUND THEN deny(v_user, 'PROCBAR_CORR_DENIED', NULL);
    END;
    get_process_bar(v_ctx, v_id, o_stages, o_states, o_detail);
  END get_process_bar_by_corr;

END jf_process_api;
/

GRANT EXECUTE ON jf_api.jf_process_api TO jf_build, jfr_police, jfr_police_sup, jfr_intake, jfr_counsel, jfr_crown_sup, jfr_registry, jfr_sched, jfr_court_clerk;
SHOW ERRORS PACKAGE BODY jf_api.jf_process_api
