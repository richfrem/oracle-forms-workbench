-- =========================================================================
-- sql/20_report_datasets.sql (WO-7G, Wave 7)
-- Owns ONLY: PACKAGE BODY jf_api.jf_report_api (dataset production for the six report codes).
-- The package specification, grants (sql/09) and every other package are unchanged and are not restated here
-- (SB-002). create_job, complete_job and get_output_meta are copied unchanged from sql/08. claim_job keeps the
-- identical claim/token/single-use/expiry flow; only the rows it writes are richer and are now scoped to the
-- requester (ISS-034 closed for CASE_AUDIT_HISTORY and RECORDS_RETENTION). get_claimed_rows keeps the same
-- token, status and expiry checks and now maps the contract columns onto jf_rpt_row_obj.
-- No VPD policy is changed. No EXEMPT ACCESS POLICY. No new grants. ASCII only (WE8ISO8859P1).
-- Row contract: docs/REPORT_CONTRACTS.md. Deploy after sql/08 and sql/09 (orchestrator runs it).
-- =========================================================================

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

  -- WO-7G helpers (dataset production only). Output is ASCII (WE8ISO8859P1) and never contains the delimiter.
  FUNCTION asc_clean(p_val IN VARCHAR2) RETURN VARCHAR2 IS
  BEGIN
    IF p_val IS NULL THEN
      RETURN '-';
    END IF;
    -- keep printable ASCII 0x20-0x7D only; '~' (0x7E) and '|' (0x7C) are delimiters and become a space.
    RETURN REGEXP_REPLACE(REPLACE(REPLACE(p_val, '~', ' '), '|', ' '), '[^ -{}]', '?');
  END asc_clean;

  FUNCTION field_n(p_src IN VARCHAR2, p_n IN PLS_INTEGER) RETURN VARCHAR2 IS
  BEGIN
    RETURN REGEXP_SUBSTR(p_src, '([^~]*)(~|$)', 1, p_n, NULL, 1);
  END field_n;

  FUNCTION to_num_safe(p_val IN VARCHAR2) RETURN NUMBER IS
  BEGIN
    IF p_val IS NULL OR NOT REGEXP_LIKE(p_val, '^-?[0-9]+(\.[0-9]+)?$') THEN
      RETURN 0;
    END IF;
    RETURN TO_NUMBER(p_val, '999999999999D99', 'NLS_NUMERIC_CHARACTERS=''.,''');
  END to_num_safe;

  FUNCTION age_band(p_days IN NUMBER) RETURN VARCHAR2 IS
  BEGIN
    RETURN CASE WHEN p_days <= 7 THEN '0-7'
                WHEN p_days <= 14 THEN '8-14'
                WHEN p_days <= 30 THEN '15-30'
                ELSE '31+' END;
  END age_band;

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
  -- WO-7G: the claim/token flow is unchanged; only the dataset production inside the claim context is richer.
  -- Row contract (docs/REPORT_CONTRACTS.md): safe_summary is '~' delimited, column 1 is ROW_TYPE,
  -- column 2 numeric REF_ID, column 3 REF_CODE, column 4 STATUS, column 5 numeric METRIC, then report specific columns.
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
    -- WO-7G requester scope (resolved with jf_sec_pkg helpers BEFORE the claim context is set).
    v_reg       VARCHAR2(30);
    v_loc_code  VARCHAR2(40);
    v_loc_id    NUMBER;
    v_jobcorr   VARCHAR2(60);
    v_ok        BOOLEAN := FALSE;
    v_today     DATE;
    v_win_start TIMESTAMP;
    v_win_end   TIMESTAMP;
    v_n         PLS_INTEGER;
    v_oldest    NUMBER;
    v_total     PLS_INTEGER;
    c_day_minutes CONSTANT NUMBER := 360;   -- available court minutes per weekday per room (09:00-15:00)
    TYPE t_cnt_tab IS TABLE OF PLS_INTEGER INDEX BY VARCHAR2(40);
    v_cnt  t_cnt_tab;
    v_old  t_cnt_tab;
    v_key  VARCHAR2(40);

    PROCEDURE add_row(p_corr IN VARCHAR2, p_summary IN VARCHAR2) IS
    BEGIN
      v_seq := v_seq + 1;
      INSERT INTO jf_data.jf_report_job_row (job_id, row_seq, correlation_id, safe_summary)
      VALUES (p_job_id, v_seq, NVL(SUBSTR(p_corr, 1, 60), v_jobcorr), SUBSTR(p_summary, 1, 400));
    END add_row;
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

    v_jobcorr  := 'RPT-JOB-' || TO_CHAR(p_job_id);
    v_reg      := jf_sec.jf_sec_pkg.get_principal_region(v_pid);
    v_loc_code := jf_sec.jf_sec_pkg.get_principal_location(v_pid);
    v_today    := TRUNC(CAST(SYSTIMESTAMP AT TIME ZONE 'America/Vancouver' AS DATE));
    v_win_start := CAST(FROM_TZ(CAST(v_today AS TIMESTAMP), 'America/Vancouver') AT TIME ZONE 'UTC' AS TIMESTAMP);
    v_win_end   := v_win_start + NUMTODSINTERVAL(14, 'DAY');

    BEGIN
      jf_sec.jf_sec_pkg.set_claim_context(p_job_id, v_pid);

      IF v_code IN ('QUEUE_AGING', 'CROWN_PIPELINE') THEN
        -- Entitlement: Crown roles only. The claim context VPD already limits prosecution cases to the requester's
        -- active assignments; the region predicate below is an explicit second check.
        v_ok := v_reg IS NOT NULL AND (
                  jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_COUNSEL') = 'Y'
               OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_CROWN_SUP') = 'Y'
               OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_INTAKE') = 'Y');
      ELSIF v_code IN ('DAILY_DOCKET', 'ROOM_UTILIZATION') THEN
        v_ok := FALSE;
        IF v_loc_code IS NOT NULL AND (
                  jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_REGISTRY') = 'Y'
               OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_SCHED') = 'Y'
               OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_COURT_CLERK') = 'Y') THEN
          BEGIN
            SELECT l.location_id INTO v_loc_id
              FROM jf_data.jf_court_location l
             WHERE l.location_code = v_loc_code;
            v_ok := TRUE;
          EXCEPTION
            WHEN NO_DATA_FOUND THEN
              v_ok := FALSE;
          END;
        END IF;
      ELSIF v_code = 'CASE_AUDIT_HISTORY' THEN
        v_ok := v_reg IS NOT NULL AND jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_AUDIT') = 'Y';
      ELSIF v_code = 'RECORDS_RETENTION' THEN
        v_ok := v_reg IS NOT NULL AND (
                  jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_RECORDS') = 'Y'
               OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_RECORDS_APPROVER') = 'Y');
      END IF;

      IF v_ok AND v_code = 'QUEUE_AGING' THEN
        -- cols: ROW_TYPE~REF_ID~CASE_REF~ASSESSMENT_STATUS~DAYS_WAITING~AGE_BAND~AGENCY_REF~COUNSEL_NAME~PROSECUTION_STATUS~RECEIVED_DATE
        v_cnt('0-7') := 0; v_cnt('8-14') := 0; v_cnt('15-30') := 0; v_cnt('31+') := 0;
        v_old('0-7') := 0; v_old('8-14') := 0; v_old('15-30') := 0; v_old('31+') := 0;
        v_total := 0; v_oldest := 0;
        FOR r IN (
          SELECT c.case_id, c.correlation_id, c.assessment_status, c.prosecution_status,
                 GREATEST(0, TRUNC(CAST(SYSTIMESTAMP AS DATE)) - TRUNC(CAST(c.created_at AS DATE))) AS days_waiting,
                 TO_CHAR(c.created_at, 'YYYY-MM-DD') AS received_date,
                 (SELECT MIN(pr.agency_ref) FROM jf_data.jf_police_report pr WHERE pr.report_id = c.origin_report_id) AS agency_ref,
                 (SELECT MIN(p.display_name)
                    FROM jf_sec.jf_case_assignment a
                    JOIN jf_sec.jf_app_principal p ON p.principal_id = a.assignee_id
                   WHERE a.case_id = c.case_id
                     AND a.active_flag = 'Y'
                     AND a.assignment_role = 'PRIMARY_COUNSEL'
                     AND (a.valid_to IS NULL OR a.valid_to > SYSTIMESTAMP)) AS counsel_name
            FROM jf_data.jf_prosecution_case c
            JOIN jf_data.jf_region g ON g.region_id = c.region_id
           WHERE g.region_code = v_reg
             AND c.assessment_status != 'FINALIZED'
           ORDER BY days_waiting DESC, c.case_id
        ) LOOP
          v_key := age_band(r.days_waiting);
          v_cnt(v_key) := v_cnt(v_key) + 1;
          IF r.days_waiting > v_old(v_key) THEN v_old(v_key) := r.days_waiting; END IF;
          v_total := v_total + 1;
          IF r.days_waiting > v_oldest THEN v_oldest := r.days_waiting; END IF;
          add_row(r.correlation_id,
                  'DETAIL~' || r.case_id || '~' || asc_clean(r.correlation_id) || '~' || asc_clean(r.assessment_status)
                  || '~' || r.days_waiting || '~' || v_key || '~' || asc_clean(r.agency_ref)
                  || '~' || asc_clean(SUBSTR(r.counsel_name, 1, 60)) || '~' || asc_clean(r.prosecution_status) || '~' || r.received_date);
        END LOOP;
        v_n := 0;
        v_key := v_cnt.FIRST;
        WHILE v_key IS NOT NULL LOOP
          v_n := v_n + 1;
          add_row(NULL, 'BAND~' || v_n || '~' || v_key || '~ALL~' || v_cnt(v_key) || '~' || v_key || '~-~-~-~' || v_old(v_key));
          v_key := v_cnt.NEXT(v_key);
        END LOOP;
        add_row(NULL, 'TOTAL~0~ALL~ALL~' || v_total || '~ALL~-~-~-~' || v_oldest);

      ELSIF v_ok AND v_code = 'CROWN_PIPELINE' THEN
        -- cols: ROW_TYPE~REF_ID~CASE_REF~PROSECUTION_STATUS~DAYS_OPEN~ASSESSMENT_STATUS~AGENCY_REF~COUNSEL_NAME~SENSITIVITY_TIER~RECEIVED_DATE
        -- STAGE rows: REF_ID = stage order, DAYS_OPEN = case count, ASSESSMENT_STATUS slot = oldest days.
        v_total := 0; v_oldest := 0;
        FOR s IN (
          SELECT c.prosecution_status AS stage, COUNT(*) AS n,
                 MAX(GREATEST(0, TRUNC(CAST(SYSTIMESTAMP AS DATE)) - TRUNC(CAST(c.created_at AS DATE)))) AS oldest_days,
                 CASE c.prosecution_status
                   WHEN 'OPEN' THEN 1 WHEN 'PREPARATION' THEN 2 WHEN 'ACTIVE_PROSECUTION' THEN 3
                   WHEN 'REVIEW_PENDING' THEN 4 WHEN 'CONCLUDING' THEN 5 WHEN 'CLOSED' THEN 6 ELSE 7 END AS stage_ord
            FROM jf_data.jf_prosecution_case c
            JOIN jf_data.jf_region g ON g.region_id = c.region_id
           WHERE g.region_code = v_reg
           GROUP BY c.prosecution_status
           ORDER BY 4
        ) LOOP
          v_total := v_total + s.n;
          IF s.oldest_days > v_oldest THEN v_oldest := s.oldest_days; END IF;
          add_row(NULL, 'STAGE~' || s.stage_ord || '~' || asc_clean(s.stage) || '~' || asc_clean(s.stage) || '~' || s.n
                        || '~' || s.oldest_days || '~-~-~-~-');
        END LOOP;
        FOR r IN (
          SELECT c.case_id, c.correlation_id, c.assessment_status, c.prosecution_status, c.sensitivity_tier,
                 GREATEST(0, TRUNC(CAST(SYSTIMESTAMP AS DATE)) - TRUNC(CAST(c.created_at AS DATE))) AS days_open,
                 TO_CHAR(c.created_at, 'YYYY-MM-DD') AS received_date,
                 (SELECT MIN(pr.agency_ref) FROM jf_data.jf_police_report pr WHERE pr.report_id = c.origin_report_id) AS agency_ref,
                 (SELECT MIN(p.display_name)
                    FROM jf_sec.jf_case_assignment a
                    JOIN jf_sec.jf_app_principal p ON p.principal_id = a.assignee_id
                   WHERE a.case_id = c.case_id
                     AND a.active_flag = 'Y'
                     AND a.assignment_role = 'PRIMARY_COUNSEL'
                     AND (a.valid_to IS NULL OR a.valid_to > SYSTIMESTAMP)) AS counsel_name,
                 CASE c.prosecution_status
                   WHEN 'OPEN' THEN 1 WHEN 'PREPARATION' THEN 2 WHEN 'ACTIVE_PROSECUTION' THEN 3
                   WHEN 'REVIEW_PENDING' THEN 4 WHEN 'CONCLUDING' THEN 5 WHEN 'CLOSED' THEN 6 ELSE 7 END AS stage_ord
            FROM jf_data.jf_prosecution_case c
            JOIN jf_data.jf_region g ON g.region_id = c.region_id
           WHERE g.region_code = v_reg
           ORDER BY stage_ord, days_open DESC, c.case_id
        ) LOOP
          add_row(r.correlation_id,
                  'DETAIL~' || r.case_id || '~' || asc_clean(r.correlation_id) || '~' || asc_clean(r.prosecution_status)
                  || '~' || r.days_open || '~' || asc_clean(r.assessment_status) || '~' || asc_clean(r.agency_ref)
                  || '~' || asc_clean(SUBSTR(r.counsel_name, 1, 60)) || '~' || asc_clean(r.sensitivity_tier) || '~' || r.received_date);
        END LOOP;
        add_row(NULL, 'TOTAL~0~ALL~ALL~' || v_total || '~' || v_oldest || '~-~-~-~-');

      ELSIF v_ok AND v_code = 'DAILY_DOCKET' THEN
        -- cols: ROW_TYPE~REF_ID~COURT_FILE_REF~HEARING_STATUS~DURATION_MINUTES~LOCAL_DATE~START_LOCAL~START_UTC~ROOM_CODE~HEARING_TYPE
        -- Window: 14 local days starting today (America/Vancouver). Explicit location predicate (court files are only
        -- non-P4 filtered by VPD in claim context; hearings and bookings carry no VPD).
        FOR r IN (
          SELECT b.booking_id, f.correlation_id, f.court_file_ref, h.hearing_type, h.status AS hearing_status,
                 h.duration_minutes,
                 TO_CHAR(CAST(FROM_TZ(b.start_utc, 'UTC') AT TIME ZONE b.display_tz AS DATE), 'YYYY-MM-DD') AS local_day,
                 TO_CHAR(CAST(FROM_TZ(b.start_utc, 'UTC') AT TIME ZONE b.display_tz AS DATE), 'HH24:MI') AS local_time,
                 TO_CHAR(b.start_utc, 'YYYY-MM-DD HH24:MI') AS utc_ts,
                 NVL((SELECT MIN(rm.room_code)
                        FROM jf_data.jf_booking_resource br
                        JOIN jf_data.jf_resource rs ON rs.resource_id = br.resource_id AND rs.resource_type = 'COURTROOM'
                        JOIN jf_data.jf_courtroom rm ON rm.courtroom_id = rs.courtroom_id
                       WHERE br.booking_id = b.booking_id), '-') AS room_code
            FROM jf_data.jf_hearing_booking b
            JOIN jf_data.jf_hearing h ON h.hearing_id = b.hearing_id AND h.location_id = b.location_id
            JOIN jf_data.jf_court_file f ON f.court_file_id = h.court_file_id AND f.location_id = h.location_id
           WHERE b.location_id = v_loc_id
             AND b.booking_status = 'ACTIVE'
             AND h.status != 'CANCELLED'
             AND b.start_utc >= v_win_start
             AND b.start_utc <  v_win_end
           ORDER BY b.start_utc, b.booking_id
        ) LOOP
          IF v_cnt.EXISTS(r.local_day) THEN
            v_cnt(r.local_day) := v_cnt(r.local_day) + 1;
          ELSE
            v_cnt(r.local_day) := 1;
          END IF;
          add_row(r.correlation_id,
                  'DETAIL~' || r.booking_id || '~' || asc_clean(r.court_file_ref) || '~' || asc_clean(r.hearing_status)
                  || '~' || r.duration_minutes || '~' || r.local_day || '~' || r.local_time || '~' || r.utc_ts
                  || '~' || asc_clean(r.room_code) || '~' || asc_clean(r.hearing_type));
        END LOOP;
        v_total := 0;
        v_key := v_cnt.FIRST;
        WHILE v_key IS NOT NULL LOOP
          v_total := v_total + v_cnt(v_key);
          add_row(NULL, 'DAY~0~' || v_key || '~ALL~' || v_cnt(v_key) || '~' || v_key || '~-~-~-~-');
          v_key := v_cnt.NEXT(v_key);
        END LOOP;
        add_row(NULL, 'TOTAL~0~ALL~ALL~' || v_total || '~ALL~-~-~-~-');

      ELSIF v_ok AND v_code = 'ROOM_UTILIZATION' THEN
        -- cols: ROW_TYPE~REF_ID~ROOM_CODE~UTIL_STATE~UTIL_PERCENT~DAY~BOOKED_MINUTES~AVAILABLE_MINUTES~HEARING_COUNT~ROOM_NAME
        -- Window: 7 local days back to 6 days ahead (14 days). Weekends are CLOSED (0 available minutes).
        FOR r IN (
          SELECT rm.courtroom_id, rm.room_code, rm.room_name, d.day_dt,
                 NVL(x.booked, 0) AS booked, NVL(x.cnt, 0) AS cnt
            FROM jf_data.jf_courtroom rm
           CROSS JOIN (SELECT v_today - 7 + LEVEL - 1 AS day_dt FROM dual CONNECT BY LEVEL <= 14) d
            LEFT JOIN (
                  SELECT rs.courtroom_id,
                         TRUNC(CAST(FROM_TZ(b.start_utc, 'UTC') AT TIME ZONE b.display_tz AS DATE)) AS day_dt,
                         SUM(ROUND((CAST(b.end_utc AS DATE) - CAST(b.start_utc AS DATE)) * 1440)) AS booked,
                         COUNT(*) AS cnt
                    FROM jf_data.jf_hearing_booking b
                    JOIN jf_data.jf_booking_resource br ON br.booking_id = b.booking_id
                    JOIN jf_data.jf_resource rs ON rs.resource_id = br.resource_id AND rs.resource_type = 'COURTROOM'
                   WHERE b.location_id = v_loc_id
                     AND b.booking_status IN ('ACTIVE', 'COMPLETED')
                   GROUP BY rs.courtroom_id,
                         TRUNC(CAST(FROM_TZ(b.start_utc, 'UTC') AT TIME ZONE b.display_tz AS DATE))
                 ) x ON x.courtroom_id = rm.courtroom_id AND x.day_dt = d.day_dt
           WHERE rm.location_id = v_loc_id
             AND rm.active_flag = 'Y'
           ORDER BY rm.room_code, d.day_dt
        ) LOOP
          DECLARE
            v_avail NUMBER;
            v_pct   NUMBER;
            v_state VARCHAR2(10);
          BEGIN
            IF TO_CHAR(r.day_dt, 'DY', 'NLS_DATE_LANGUAGE=ENGLISH') IN ('SAT', 'SUN') THEN
              v_avail := 0;
            ELSE
              v_avail := c_day_minutes;
            END IF;
            IF v_avail = 0 THEN
              v_pct := 0;
              v_state := 'CLOSED';
            ELSE
              v_pct := ROUND(r.booked * 100 / v_avail);
              v_state := CASE WHEN v_pct = 0 THEN 'IDLE' WHEN v_pct < 40 THEN 'LOW' WHEN v_pct <= 85 THEN 'NORMAL' ELSE 'HIGH' END;
            END IF;
            add_row(NULL,
                    'DETAIL~' || r.courtroom_id || '~' || asc_clean(r.room_code) || '~' || v_state || '~' || v_pct
                    || '~' || TO_CHAR(r.day_dt, 'YYYY-MM-DD') || '~' || r.booked || '~' || v_avail
                    || '~' || r.cnt || '~' || asc_clean(r.room_name));
            -- per room totals are accumulated under the room code key
            IF v_cnt.EXISTS(r.room_code) THEN
              v_cnt(r.room_code) := v_cnt(r.room_code) + r.booked;
              v_old(r.room_code) := v_old(r.room_code) + v_avail;
            ELSE
              v_cnt(r.room_code) := r.booked;
              v_old(r.room_code) := v_avail;
            END IF;
          END;
        END LOOP;
        v_key := v_cnt.FIRST;
        v_n := 0;
        WHILE v_key IS NOT NULL LOOP
          v_n := v_n + 1;
          add_row(NULL, 'ROOM~' || v_n || '~' || asc_clean(v_key) || '~ALL~'
                        || CASE WHEN v_old(v_key) = 0 THEN 0 ELSE ROUND(v_cnt(v_key) * 100 / v_old(v_key)) END
                        || '~ALL~' || v_cnt(v_key) || '~' || v_old(v_key) || '~-~-');
          v_key := v_cnt.NEXT(v_key);
        END LOOP;

      ELSIF v_ok AND v_code = 'CASE_AUDIT_HISTORY' THEN
        -- cols: ROW_TYPE~AUDIT_ID~OPERATION_CODE~OUTCOME~EVENT_COUNT~EVENT_TIME~ACTOR_DISPLAY~CORRELATION_ID~RULE_ID~DETAIL_FLAG
        -- Scope (ISS-034): only the requester's region (actor region), only requesters holding JFR_AUDIT, newest 200 of the
        -- last 90 days. Events with no mapped actor principal (SYSTEM) are out of scope for a regional audit report.
        v_cnt('ALLOW') := 0; v_cnt('DENY') := 0; v_cnt('ERROR') := 0; v_cnt('INFO') := 0;
        v_total := 0;
        FOR r IN (
          SELECT a.audit_id, NVL(a.correlation_id, 'SYSTEM') AS corr_id, a.operation_code, a.outcome_code,
                 NVL(a.rule_id, '-') AS rule_id,
                 TO_CHAR(a.created_at, 'YYYY-MM-DD HH24:MI:SS') AS event_time,
                 NVL(ap.display_name, a.actor_username) AS actor_display
            FROM jf_sec.jf_business_audit_event a
            JOIN jf_sec.jf_app_principal ap ON ap.principal_id = a.actor_principal_id
           WHERE a.created_at >= SYSTIMESTAMP - INTERVAL '90' DAY
             AND jf_sec.jf_sec_pkg.get_principal_region(a.actor_principal_id) = v_reg
           ORDER BY a.audit_id DESC
           FETCH FIRST 200 ROWS ONLY
        ) LOOP
          IF v_cnt.EXISTS(r.outcome_code) THEN
            v_cnt(r.outcome_code) := v_cnt(r.outcome_code) + 1;
          END IF;
          v_total := v_total + 1;
          add_row(r.corr_id,
                  'DETAIL~' || r.audit_id || '~' || asc_clean(r.operation_code) || '~' || asc_clean(r.outcome_code)
                  || '~1~' || r.event_time || '~' || asc_clean(SUBSTR(r.actor_display, 1, 60)) || '~' || asc_clean(r.corr_id)
                  || '~' || asc_clean(r.rule_id) || '~S');
        END LOOP;
        v_n := 0;
        v_key := v_cnt.FIRST;
        WHILE v_key IS NOT NULL LOOP
          v_n := v_n + 1;
          add_row(NULL, 'OUTCOME~' || v_n || '~' || v_key || '~' || v_key || '~' || v_cnt(v_key) || '~-~-~-~-~-');
          v_key := v_cnt.NEXT(v_key);
        END LOOP;
        add_row(NULL, 'TOTAL~0~ALL~ALL~' || v_total || '~-~-~-~-~-');

      ELSIF v_ok AND v_code = 'RECORDS_RETENTION' THEN
        -- cols: ROW_TYPE~REF_ID~ENTITY_REF~STATUS~DAYS~ELIGIBLE_DATE~HOLD_BLOCKS~POLICY_CODE~REQUESTED_BY~CREATED_DATE
        -- HOLD rows: DAYS = days held. REVIEW rows (dry run only): DAYS = days until eligible (negative = past due).
        -- Scope (ISS-034): holds and reviews whose requesting principal belongs to the requester's region.
        v_total := 0; v_n := 0;
        FOR r IN (
          SELECT h.hold_id, h.correlation_id, h.domain_entity_ref, h.status,
                 GREATEST(0, TRUNC(CAST(SYSTIMESTAMP AS DATE)) - TRUNC(CAST(h.created_at AS DATE))) AS days_held,
                 TO_CHAR(h.created_at, 'YYYY-MM-DD') AS created_date,
                 (SELECT TO_CHAR(MIN(rv.eligible_date), 'YYYY-MM-DD')
                    FROM jf_data.jf_retention_review rv WHERE rv.correlation_id = h.correlation_id) AS eligible_date,
                 (SELECT MIN(p.display_name) FROM jf_sec.jf_app_principal p WHERE p.principal_id = h.requested_by_principal_id) AS requested_by
            FROM jf_data.jf_record_hold h
           WHERE jf_sec.jf_sec_pkg.get_principal_region(h.requested_by_principal_id) = v_reg
           ORDER BY h.hold_id
        ) LOOP
          v_total := v_total + 1;
          IF r.status IN ('HOLD_ACTIVE', 'HOLD_RELEASE_PENDING') THEN
            v_n := v_n + 1;
          END IF;
          add_row(r.correlation_id,
                  'HOLD~' || r.hold_id || '~' || asc_clean(r.domain_entity_ref) || '~' || asc_clean(r.status)
                  || '~' || r.days_held || '~' || NVL(r.eligible_date, '-')
                  || '~' || CASE WHEN r.status IN ('HOLD_ACTIVE', 'HOLD_RELEASE_PENDING') THEN 'Y' ELSE 'N' END
                  || '~-~' || asc_clean(SUBSTR(r.requested_by, 1, 60)) || '~' || r.created_date);
        END LOOP;
        FOR r IN (
          SELECT rv.retention_review_id, rv.correlation_id, rv.status,
                 TO_CHAR(rv.eligible_date, 'YYYY-MM-DD') AS eligible_date,
                 TRUNC(rv.eligible_date) - TRUNC(CAST(SYSTIMESTAMP AS DATE)) AS days_to_eligible,
                 (SELECT MIN(pv.policy_code) FROM jf_data.jf_retention_policy_version pv WHERE pv.policy_id = rv.policy_id) AS policy_code,
                 (SELECT MIN(p.display_name) FROM jf_sec.jf_app_principal p WHERE p.principal_id = rv.requested_by) AS requested_by,
                 CASE WHEN EXISTS (SELECT 1 FROM jf_data.jf_record_hold hh
                                    WHERE hh.correlation_id = rv.correlation_id
                                      AND hh.status IN ('HOLD_ACTIVE', 'HOLD_RELEASE_PENDING'))
                      THEN 'Y' ELSE 'N' END AS hold_blocks
            FROM jf_data.jf_retention_review rv
           WHERE rv.requested_by IS NOT NULL
             AND jf_sec.jf_sec_pkg.get_principal_region(rv.requested_by) = v_reg
           ORDER BY rv.retention_review_id
        ) LOOP
          v_total := v_total + 1;
          add_row(r.correlation_id,
                  'REVIEW~' || r.retention_review_id || '~' || asc_clean(r.correlation_id) || '~' || asc_clean(r.status)
                  || '~' || r.days_to_eligible || '~' || r.eligible_date || '~' || r.hold_blocks
                  || '~' || asc_clean(r.policy_code) || '~' || asc_clean(SUBSTR(r.requested_by, 1, 60)) || '~-');
        END LOOP;
        add_row(NULL, 'TOTAL~0~ALL~ALL~' || v_total || '~-~' || v_n || '~-~-~-');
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

  -- WO-7G: token, status and expiry checks are unchanged. The pipelined object now carries the contract columns:
  -- ref_id = column 2, ref_code = column 3, summary_text = the whole delimited row (all columns, ROW_TYPE first),
  -- scope_code = job scope, status_code = column 4, metric_num = column 5.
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
        TRUNC(to_num_safe(field_n(r.safe_summary, 2))),
        SUBSTR(field_n(r.safe_summary, 3), 1, 60),
        SUBSTR(r.safe_summary, 1, 400),
        SUBSTR(NVL(extract_kv(v_snap, 'SCOPE'), 'NONE'), 1, 40),
        SUBSTR(field_n(r.safe_summary, 4), 1, 40),
        to_num_safe(field_n(r.safe_summary, 5))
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
