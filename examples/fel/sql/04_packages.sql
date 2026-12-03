-- FEL example app: access lookup, row-level security functions and the business API. Run as an administrator.
-- Definer's rights: the packages run with FEL_OWNER's privileges, but VPD still filters by the session user.
ALTER SESSION SET CURRENT_SCHEMA = fel_owner;

CREATE OR REPLACE PACKAGE fel_access IS
  -- The caller's mapping; NULL when the account is not mapped or inactive.
  FUNCTION access_level RETURN VARCHAR2;
  FUNCTION office_id RETURN NUMBER;
  FUNCTION office_name RETURN VARCHAR2;
END fel_access;
/
CREATE OR REPLACE PACKAGE BODY fel_access IS
  FUNCTION access_level RETURN VARCHAR2 IS
    l_level fel_user_access.access_level%TYPE;
  BEGIN
    SELECT access_level INTO l_level FROM fel_user_access
     WHERE db_username = SYS_CONTEXT('USERENV', 'SESSION_USER') AND active_flag = 'Y';
    RETURN l_level;
  EXCEPTION
    WHEN NO_DATA_FOUND THEN
      RETURN NULL;
  END;

  FUNCTION office_id RETURN NUMBER IS
    l_id fel_user_access.office_id%TYPE;
  BEGIN
    SELECT office_id INTO l_id FROM fel_user_access
     WHERE db_username = SYS_CONTEXT('USERENV', 'SESSION_USER') AND active_flag = 'Y';
    RETURN l_id;
  EXCEPTION
    WHEN NO_DATA_FOUND THEN
      RETURN NULL;
  END;

  FUNCTION office_name RETURN VARCHAR2 IS
    l_name fel_office.office_name%TYPE;
  BEGIN
    -- Qualify the call: an unqualified office_id here would mean the column, matching every row.
    SELECT o.office_name INTO l_name FROM fel_office o WHERE o.office_id = fel_access.office_id;
    RETURN l_name;
  EXCEPTION
    WHEN NO_DATA_FOUND THEN
      RETURN NULL;
  END;
END fel_access;
/

CREATE OR REPLACE PACKAGE fel_sec IS
  -- VPD policy functions (DBMS_RLS signature).
  FUNCTION request_predicate (p_schema IN VARCHAR2, p_object IN VARCHAR2) RETURN VARCHAR2;
  FUNCTION line_predicate (p_schema IN VARCHAR2, p_object IN VARCHAR2) RETURN VARCHAR2;
END fel_sec;
/
CREATE OR REPLACE PACKAGE BODY fel_sec IS
  FUNCTION request_predicate (p_schema IN VARCHAR2, p_object IN VARCHAR2) RETURN VARCHAR2 IS
  BEGIN
    -- Only the caller's office; unmapped or inactive accounts see nothing.
    RETURN 'office_id = (SELECT ua.office_id FROM fel_owner.fel_user_access ua '
        || 'WHERE ua.db_username = SYS_CONTEXT(''USERENV'',''SESSION_USER'') AND ua.active_flag = ''Y'')';
  END;

  FUNCTION line_predicate (p_schema IN VARCHAR2, p_object IN VARCHAR2) RETURN VARCHAR2 IS
  BEGIN
    -- A line is visible only through a visible request (the request policy applies inside).
    RETURN 'request_id IN (SELECT r.request_id FROM fel_owner.fel_request r)';
  END;
END fel_sec;
/

CREATE OR REPLACE PACKAGE fel_api IS
  -- Every change goes through here. Errors: -20001 account not mapped, -20002 not allowed,
  -- -20003 not found, -20004 wrong status, -20005 changed by someone else, -20006 dates,
  -- -20007 equipment or quantity, -20008 no lines, -20009 four-eyes, -20010 rejection reason.
  FUNCTION create_request (p_purpose IN VARCHAR2, p_start_date IN DATE, p_end_date IN DATE) RETURN NUMBER;
  PROCEDURE save_draft (p_request_id IN NUMBER, p_version_no IN NUMBER,
                        p_purpose IN VARCHAR2, p_start_date IN DATE, p_end_date IN DATE);
  PROCEDURE put_line (p_request_id IN NUMBER, p_equipment_id IN NUMBER, p_quantity IN NUMBER);
  PROCEDURE remove_line (p_request_id IN NUMBER, p_equipment_id IN NUMBER);
  PROCEDURE submit_request (p_request_id IN NUMBER, p_version_no IN NUMBER);
  PROCEDURE decide_request (p_request_id IN NUMBER, p_version_no IN NUMBER,
                            p_decision IN VARCHAR2, p_note IN VARCHAR2);
END fel_api;
/
CREATE OR REPLACE PACKAGE BODY fel_api IS
  g_user  fel_user_access.db_username%TYPE;
  g_level fel_user_access.access_level%TYPE;
  g_office fel_user_access.office_id%TYPE;

  PROCEDURE load_caller IS
  BEGIN
    SELECT db_username, access_level, office_id INTO g_user, g_level, g_office
      FROM fel_user_access
     WHERE db_username = SYS_CONTEXT('USERENV', 'SESSION_USER') AND active_flag = 'Y';
  EXCEPTION
    WHEN NO_DATA_FOUND THEN
      RAISE_APPLICATION_ERROR(-20001, 'Your account is not set up for equipment loans');
  END;

  PROCEDURE require_level (p_level IN VARCHAR2) IS
  BEGIN
    load_caller;
    IF g_level <> p_level THEN
      RAISE_APPLICATION_ERROR(-20002, 'Only a ' || LOWER(p_level) || ' can do this');
    END IF;
  END;

  PROCEDURE check_dates (p_start IN DATE, p_end IN DATE) IS
  BEGIN
    IF p_start IS NULL OR p_end IS NULL OR p_end < p_start THEN
      RAISE_APPLICATION_ERROR(-20006, 'End date must be on or after the start date');
    ELSIF fel_loan_days(p_start, p_end) > 14 THEN
      RAISE_APPLICATION_ERROR(-20006, 'A loan can be at most 14 days');
    END IF;
  END;

  -- Lock the request (only visible ones: VPD) and return its row.
  FUNCTION lock_request (p_request_id IN NUMBER) RETURN fel_request%ROWTYPE IS
    l_row fel_request%ROWTYPE;
  BEGIN
    SELECT * INTO l_row FROM fel_request WHERE request_id = p_request_id FOR UPDATE;
    RETURN l_row;
  EXCEPTION
    WHEN NO_DATA_FOUND THEN
      RAISE_APPLICATION_ERROR(-20003, 'Request ' || p_request_id || ' was not found');
  END;

  PROCEDURE check_own_draft (p_row IN fel_request%ROWTYPE) IS
  BEGIN
    IF p_row.created_by <> g_user THEN
      RAISE_APPLICATION_ERROR(-20002, 'Only the clerk who created a request can change it');
    ELSIF p_row.status <> 'DRAFT' THEN
      RAISE_APPLICATION_ERROR(-20004, 'Only draft requests can be changed');
    END IF;
  END;

  PROCEDURE check_version (p_row IN fel_request%ROWTYPE, p_version_no IN NUMBER) IS
  BEGIN
    IF p_row.version_no <> p_version_no THEN
      RAISE_APPLICATION_ERROR(-20005, 'Someone else changed this request; query it again');
    END IF;
  END;

  FUNCTION create_request (p_purpose IN VARCHAR2, p_start_date IN DATE, p_end_date IN DATE) RETURN NUMBER IS
    l_id NUMBER := fel_request_seq.NEXTVAL;
  BEGIN
    require_level('CLERK');
    check_dates(TRUNC(p_start_date), TRUNC(p_end_date));
    INSERT INTO fel_request (request_id, office_id, purpose, start_date, end_date, status, created_by)
    VALUES (l_id, g_office, p_purpose, TRUNC(p_start_date), TRUNC(p_end_date), 'DRAFT', g_user);
    RETURN l_id;
  END;

  PROCEDURE save_draft (p_request_id IN NUMBER, p_version_no IN NUMBER,
                        p_purpose IN VARCHAR2, p_start_date IN DATE, p_end_date IN DATE) IS
    l_row fel_request%ROWTYPE;
  BEGIN
    require_level('CLERK');
    l_row := lock_request(p_request_id);
    check_own_draft(l_row);
    check_version(l_row, p_version_no);
    check_dates(TRUNC(p_start_date), TRUNC(p_end_date));
    UPDATE fel_request
       SET purpose = p_purpose, start_date = TRUNC(p_start_date), end_date = TRUNC(p_end_date)
     WHERE request_id = p_request_id;
  END;

  PROCEDURE put_line (p_request_id IN NUMBER, p_equipment_id IN NUMBER, p_quantity IN NUMBER) IS
    l_row fel_request%ROWTYPE;
    l_max fel_equipment.max_request_qty%TYPE;
  BEGIN
    require_level('CLERK');
    l_row := lock_request(p_request_id);
    check_own_draft(l_row);
    BEGIN
      SELECT max_request_qty INTO l_max FROM fel_equipment
       WHERE equipment_id = p_equipment_id AND active_flag = 'Y';
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        RAISE_APPLICATION_ERROR(-20007, 'That equipment is not available');
    END;
    IF p_quantity IS NULL OR p_quantity < 1 OR p_quantity > l_max THEN
      RAISE_APPLICATION_ERROR(-20007, 'Quantity must be between 1 and ' || l_max);
    END IF;
    MERGE INTO fel_request_line l
    USING (SELECT p_request_id AS request_id, p_equipment_id AS equipment_id FROM dual) s
       ON (l.request_id = s.request_id AND l.equipment_id = s.equipment_id)
     WHEN MATCHED THEN UPDATE SET l.quantity = p_quantity
     WHEN NOT MATCHED THEN INSERT (request_line_id, request_id, equipment_id, quantity)
          VALUES (fel_request_line_seq.NEXTVAL, p_request_id, p_equipment_id, p_quantity);
  END;

  PROCEDURE remove_line (p_request_id IN NUMBER, p_equipment_id IN NUMBER) IS
    l_row fel_request%ROWTYPE;
  BEGIN
    require_level('CLERK');
    l_row := lock_request(p_request_id);
    check_own_draft(l_row);
    DELETE FROM fel_request_line WHERE request_id = p_request_id AND equipment_id = p_equipment_id;
  END;

  PROCEDURE submit_request (p_request_id IN NUMBER, p_version_no IN NUMBER) IS
    l_row fel_request%ROWTYPE;
    l_lines PLS_INTEGER;
    l_bad PLS_INTEGER;
  BEGIN
    require_level('CLERK');
    l_row := lock_request(p_request_id);
    check_own_draft(l_row);
    check_version(l_row, p_version_no);
    check_dates(l_row.start_date, l_row.end_date);
    IF l_row.start_date < TRUNC(SYSDATE) THEN
      RAISE_APPLICATION_ERROR(-20006, 'The start date has passed; change the dates first');
    END IF;
    SELECT COUNT(*), COUNT(CASE WHEN e.active_flag <> 'Y' OR l.quantity > e.max_request_qty THEN 1 END)
      INTO l_lines, l_bad
      FROM fel_request_line l JOIN fel_equipment e ON e.equipment_id = l.equipment_id
     WHERE l.request_id = p_request_id;
    IF l_lines = 0 THEN
      RAISE_APPLICATION_ERROR(-20008, 'Add at least one equipment line before submitting');
    ELSIF l_bad > 0 THEN
      RAISE_APPLICATION_ERROR(-20007, 'A line has equipment that is no longer available or too many units');
    END IF;
    UPDATE fel_request SET status = 'SUBMITTED' WHERE request_id = p_request_id;
  END;

  PROCEDURE decide_request (p_request_id IN NUMBER, p_version_no IN NUMBER,
                            p_decision IN VARCHAR2, p_note IN VARCHAR2) IS
    l_row fel_request%ROWTYPE;
  BEGIN
    require_level('SUPERVISOR');
    l_row := lock_request(p_request_id);
    check_version(l_row, p_version_no);
    IF l_row.status <> 'SUBMITTED' THEN
      RAISE_APPLICATION_ERROR(-20004, 'Only submitted requests can be decided');
    ELSIF l_row.created_by = g_user THEN
      RAISE_APPLICATION_ERROR(-20009, 'You cannot decide a request you created');
    ELSIF p_decision NOT IN ('APPROVED', 'REJECTED') THEN
      RAISE_APPLICATION_ERROR(-20002, 'Decision must be APPROVED or REJECTED');
    ELSIF p_decision = 'REJECTED' AND TRIM(p_note) IS NULL THEN
      RAISE_APPLICATION_ERROR(-20010, 'Give a reason when rejecting');
    END IF;
    UPDATE fel_request
       SET status = p_decision, decision_note = p_note, decided_by = g_user, decided_at = SYSTIMESTAMP
     WHERE request_id = p_request_id;
  END;
END fel_api;
/
