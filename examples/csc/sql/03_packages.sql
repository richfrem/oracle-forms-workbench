-- CSC example app: access lookup, row-level security functions and the business API. Run as an administrator.
-- Definer's rights: the packages run with CSC_OWNER's privileges, but VPD still filters by the session user.
-- Every refusal names its rule: 'CSC-BR-0nn: ...' with error -201nn (rule catalogue in examples/csc/README.md).
ALTER SESSION SET CURRENT_SCHEMA = csc_owner;

CREATE OR REPLACE PACKAGE csc_access IS
  -- The caller's office (NULL when not mapped or inactive) and application roles.
  FUNCTION office_id RETURN NUMBER;
  FUNCTION office_name RETURN VARCHAR2;
  FUNCTION display_name RETURN VARCHAR2;
  FUNCTION roles RETURN VARCHAR2;                         -- comma list, e.g. 'OFFICER,SUPERVISOR'
  FUNCTION has_role (p_role IN VARCHAR2) RETURN VARCHAR2;  -- 'Y' or 'N'
END csc_access;
/
CREATE OR REPLACE PACKAGE BODY csc_access IS
  FUNCTION office_id RETURN NUMBER IS
    l_id NUMBER;
  BEGIN
    SELECT MIN(office_id) INTO l_id FROM csc_user_access
     WHERE db_username = SYS_CONTEXT('USERENV', 'SESSION_USER') AND active_flag = 'Y';
    RETURN l_id;
  END;

  FUNCTION office_name RETURN VARCHAR2 IS
    l_name csc_office.office_name%TYPE;
  BEGIN
    SELECT o.office_name INTO l_name FROM csc_office o WHERE o.office_id = csc_access.office_id;
    RETURN l_name;
  EXCEPTION
    WHEN NO_DATA_FOUND THEN
      RETURN NULL;
  END;

  FUNCTION display_name RETURN VARCHAR2 IS
    l_name csc_user_access.display_name%TYPE;
  BEGIN
    SELECT MIN(display_name) INTO l_name FROM csc_user_access
     WHERE db_username = SYS_CONTEXT('USERENV', 'SESSION_USER') AND active_flag = 'Y';
    RETURN l_name;
  END;

  FUNCTION roles RETURN VARCHAR2 IS
    l_roles VARCHAR2(200);
  BEGIN
    SELECT LISTAGG(role_code, ',') WITHIN GROUP (ORDER BY role_code) INTO l_roles FROM csc_user_access
     WHERE db_username = SYS_CONTEXT('USERENV', 'SESSION_USER') AND active_flag = 'Y';
    RETURN l_roles;
  END;

  FUNCTION has_role (p_role IN VARCHAR2) RETURN VARCHAR2 IS
    l_count PLS_INTEGER;
  BEGIN
    SELECT COUNT(*) INTO l_count FROM csc_user_access
     WHERE db_username = SYS_CONTEXT('USERENV', 'SESSION_USER') AND role_code = p_role AND active_flag = 'Y';
    RETURN CASE WHEN l_count > 0 THEN 'Y' ELSE 'N' END;
  END;
END csc_access;
/

CREATE OR REPLACE PACKAGE csc_sec IS
  -- VPD policy function (DBMS_RLS signature): the caller's office only (CSC-BR-001).
  FUNCTION office_predicate (p_schema IN VARCHAR2, p_object IN VARCHAR2) RETURN VARCHAR2;
END csc_sec;
/
CREATE OR REPLACE PACKAGE BODY csc_sec IS
  FUNCTION office_predicate (p_schema IN VARCHAR2, p_object IN VARCHAR2) RETURN VARCHAR2 IS
  BEGIN
    RETURN 'office_id = (SELECT MIN(ua.office_id) FROM csc_owner.csc_user_access ua '
        || 'WHERE ua.db_username = SYS_CONTEXT(''USERENV'',''SESSION_USER'') AND ua.active_flag = ''Y'')';
  END;
END csc_sec;
/

CREATE OR REPLACE PACKAGE csc_api IS
  -- The only write interface. Each procedure checks, in order: account and office (BR-001), role (BR-002),
  -- closed (BR-018), version (BR-021), the operation's own rules, then writes the change and its event
  -- (BR-022). No commits inside: the caller commits or rolls back the whole operation.
  FUNCTION create_case (p_title IN VARCHAR2, p_description IN VARCHAR2, p_location IN VARCHAR2) RETURN NUMBER;
  PROCEDURE save_capture (p_case_id IN NUMBER, p_version_no IN NUMBER,
                          p_title IN VARCHAR2, p_description IN VARCHAR2, p_location IN VARCHAR2);
  PROCEDURE submit_case (p_case_id IN NUMBER, p_version_no IN NUMBER);
  PROCEDURE assign_case (p_case_id IN NUMBER, p_version_no IN NUMBER, p_category_code IN VARCHAR2,
                         p_priority IN VARCHAR2, p_priority_reason IN VARCHAR2, p_assignee IN VARCHAR2);
  PROCEDURE reassign_case (p_case_id IN NUMBER, p_version_no IN NUMBER, p_assignee IN VARCHAR2);
  PROCEDURE start_work (p_case_id IN NUMBER, p_version_no IN NUMBER);
  PROCEDURE save_resolution (p_case_id IN NUMBER, p_version_no IN NUMBER, p_work_summary IN VARCHAR2,
                             p_resolution_code IN VARCHAR2, p_resolution_text IN VARCHAR2);
  PROCEDURE submit_resolution (p_case_id IN NUMBER, p_version_no IN NUMBER);
  PROCEDURE return_case (p_case_id IN NUMBER, p_version_no IN NUMBER, p_reason IN VARCHAR2);
  PROCEDURE close_case (p_case_id IN NUMBER, p_version_no IN NUMBER, p_comment IN VARCHAR2);
  PROCEDURE add_note (p_case_id IN NUMBER, p_note_text IN VARCHAR2);
  -- What the caller may do to the case now, as a comma list of operation names (for the screen only;
  -- every procedure above checks again). Empty when nothing is allowed.
  FUNCTION actions (p_case_id IN NUMBER) RETURN VARCHAR2;
END csc_api;
/
CREATE OR REPLACE PACKAGE BODY csc_api IS
  g_user   csc_user_access.db_username%TYPE;
  g_office csc_user_access.office_id%TYPE;

  PROCEDURE fail (p_rule IN PLS_INTEGER, p_text IN VARCHAR2) IS
  BEGIN
    RAISE_APPLICATION_ERROR(-20100 - p_rule, 'CSC-BR-' || LPAD(p_rule, 3, '0') || ': ' || p_text);
  END;

  PROCEDURE load_caller IS
  BEGIN
    g_user := SYS_CONTEXT('USERENV', 'SESSION_USER');
    g_office := csc_access.office_id;
    IF g_office IS NULL THEN
      fail(1, 'Your account is not set up for an office in Civic Service Cases');  -- CSC-BR-001
    END IF;
  END;

  FUNCTION is_role (p_role IN VARCHAR2) RETURN BOOLEAN IS
  BEGIN
    RETURN csc_access.has_role(p_role) = 'Y';
  END;

  PROCEDURE require_role (p_role IN VARCHAR2, p_doing IN VARCHAR2) IS
  BEGIN
    load_caller;
    IF NOT is_role(p_role) THEN
      fail(2, 'Only ' || CASE WHEN p_role IN ('INTAKE','OFFICER') THEN 'an ' ELSE 'a ' END  -- CSC-BR-002
              || LOWER(p_role) || ' can ' || p_doing);
    END IF;
  END;

  -- Lock the case (VPD: only the caller's office) and check it is open and unchanged.
  FUNCTION lock_case (p_case_id IN NUMBER, p_version_no IN NUMBER) RETURN csc_case%ROWTYPE IS
    l_row csc_case%ROWTYPE;
  BEGIN
    BEGIN
      SELECT * INTO l_row FROM csc_case WHERE case_id = p_case_id FOR UPDATE;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        fail(1, 'Case ' || p_case_id || ' is not available in your office');  -- CSC-BR-001
    END;
    IF l_row.status = 'CLOSED' THEN
      fail(18, 'Case ' || p_case_id || ' is closed and cannot be changed');  -- CSC-BR-018
    ELSIF p_version_no IS NOT NULL AND l_row.version_no <> p_version_no THEN
      fail(21, 'Someone else changed case ' || p_case_id || ' since you opened it; query it again');  -- CSC-BR-021
    END IF;
    RETURN l_row;
  END;

  PROCEDURE require_status (p_row IN csc_case%ROWTYPE, p_status IN VARCHAR2, p_doing IN VARCHAR2) IS
  BEGIN
    IF p_row.status <> p_status THEN
      fail(12, 'A case must be ' || p_status || ' to ' || p_doing || '; this one is ' || p_row.status);  -- CSC-BR-012
    END IF;
  END;

  PROCEDURE require_assignee (p_row IN csc_case%ROWTYPE) IS
  BEGIN
    IF p_row.assignee IS NULL OR p_row.assignee <> g_user THEN
      fail(11, 'Only the assigned officer (' || NVL(p_row.assignee, 'nobody') || ') can work on this case');  -- CSC-BR-011
    END IF;
  END;

  PROCEDURE check_officer (p_assignee IN VARCHAR2, p_rule IN PLS_INTEGER) IS
    l_count PLS_INTEGER;
  BEGIN
    SELECT COUNT(*) INTO l_count FROM csc_user_access
     WHERE db_username = UPPER(p_assignee) AND role_code = 'OFFICER' AND active_flag = 'Y' AND office_id = g_office;
    IF l_count = 0 THEN
      fail(p_rule, CASE WHEN p_rule = 16  -- CSC-BR-009 or CSC-BR-016
                        THEN 'The assigned officer is no longer active in this office; a coordinator must reassign it'
                        ELSE 'Assign the case to an active officer in your own office' END);
    END IF;
  END;

  -- Bump the version, stamp who and when, and write the event (BR-022). Returns the new version.
  PROCEDURE record (p_row IN csc_case%ROWTYPE, p_event IN VARCHAR2, p_to IN VARCHAR2,
                    p_reason IN VARCHAR2 DEFAULT NULL, p_summary IN VARCHAR2 DEFAULT NULL) IS
    l_version NUMBER;
  BEGIN
    UPDATE csc_case SET version_no = version_no + 1, updated_by = g_user, updated_at = SYSTIMESTAMP
     WHERE case_id = p_row.case_id
    RETURNING version_no INTO l_version;
    INSERT INTO csc_case_event (event_id, case_id, office_id, event_type, from_status, to_status, actor,
                                case_version, reason, change_summary)
    VALUES (csc_event_seq.NEXTVAL, p_row.case_id, p_row.office_id, p_event, p_row.status, p_to, g_user,
            l_version, SUBSTR(p_reason, 1, 400), SUBSTR(p_summary, 1, 400));
  END;

  FUNCTION create_case (p_title IN VARCHAR2, p_description IN VARCHAR2, p_location IN VARCHAR2) RETURN NUMBER IS
    l_id NUMBER := csc_case_seq.NEXTVAL;
    l_row csc_case%ROWTYPE;
  BEGIN
    require_role('INTAKE', 'create a case');
    -- CSC-BR-024: identity, office and creator come from the database, never the caller.
    INSERT INTO csc_case (case_id, office_id, title, description, location, status, created_by, updated_by)
    VALUES (l_id, g_office, p_title, p_description, p_location, 'DRAFT', g_user, g_user);
    INSERT INTO csc_case_event (event_id, case_id, office_id, event_type, to_status, actor, case_version)
    VALUES (csc_event_seq.NEXTVAL, l_id, g_office, 'CREATED', 'DRAFT', g_user, 1);
    RETURN l_id;
  END;

  PROCEDURE save_capture (p_case_id IN NUMBER, p_version_no IN NUMBER,
                          p_title IN VARCHAR2, p_description IN VARCHAR2, p_location IN VARCHAR2) IS
    l_row csc_case%ROWTYPE;
  BEGIN
    require_role('INTAKE', 'change a capture');
    l_row := lock_case(p_case_id, p_version_no);
    IF l_row.created_by <> g_user THEN
      fail(3, 'Only ' || l_row.created_by || ', who created this draft, can change it');  -- CSC-BR-003
    ELSIF l_row.status <> 'DRAFT' THEN
      fail(5, 'The capture was locked when the case was submitted');  -- CSC-BR-005
    END IF;
    UPDATE csc_case SET title = p_title, description = p_description, location = p_location
     WHERE case_id = p_case_id;
    record(l_row, 'CAPTURE_SAVED', 'DRAFT');
  END;

  PROCEDURE submit_case (p_case_id IN NUMBER, p_version_no IN NUMBER) IS
    l_row csc_case%ROWTYPE;
    l_missing VARCHAR2(100);
  BEGIN
    require_role('INTAKE', 'submit a case');
    l_row := lock_case(p_case_id, p_version_no);
    IF l_row.created_by <> g_user THEN
      fail(3, 'Only ' || l_row.created_by || ', who created this draft, can submit it');  -- CSC-BR-003
    END IF;
    require_status(l_row, 'DRAFT', 'submit it');
    l_missing := LTRIM(CASE WHEN TRIM(l_row.title) IS NULL THEN ', title' END
                    || CASE WHEN TRIM(l_row.description) IS NULL THEN ', description' END
                    || CASE WHEN TRIM(l_row.location) IS NULL THEN ', location' END, ', ');
    IF l_missing IS NOT NULL THEN
      fail(4, 'Enter the ' || l_missing || ' before submitting');  -- CSC-BR-004
    END IF;
    UPDATE csc_case SET status = 'TRIAGE' WHERE case_id = p_case_id;
    record(l_row, 'SUBMITTED', 'TRIAGE');
  END;

  PROCEDURE check_classification (p_category_code IN VARCHAR2, p_priority IN VARCHAR2, p_reason IN VARCHAR2) IS
    l_count PLS_INTEGER;
  BEGIN
    SELECT COUNT(*) INTO l_count FROM csc_category WHERE category_code = p_category_code AND active_flag = 'Y';
    IF l_count = 0 THEN
      fail(6, 'Choose an active category');  -- CSC-BR-006
    ELSIF p_priority IS NULL OR p_priority NOT IN ('LOW', 'MEDIUM', 'HIGH') THEN
      fail(7, 'Choose a priority: Low, Medium or High');  -- CSC-BR-007
    ELSIF p_priority = 'HIGH' AND TRIM(p_reason) IS NULL THEN
      fail(8, 'High priority needs an explanation; enter why this case needs urgent attention');  -- CSC-BR-008
    END IF;
  END;

  PROCEDURE assign_case (p_case_id IN NUMBER, p_version_no IN NUMBER, p_category_code IN VARCHAR2,
                         p_priority IN VARCHAR2, p_priority_reason IN VARCHAR2, p_assignee IN VARCHAR2) IS
    l_row csc_case%ROWTYPE;
  BEGIN
    require_role('COORDINATOR', 'assign a case');
    l_row := lock_case(p_case_id, p_version_no);
    require_status(l_row, 'TRIAGE', 'assign it');
    check_classification(p_category_code, p_priority, p_priority_reason);
    check_officer(p_assignee, 9);
    UPDATE csc_case
       SET status = 'ASSIGNED', category_code = p_category_code, priority = p_priority,
           priority_reason = p_priority_reason, assignee = UPPER(p_assignee)
     WHERE case_id = p_case_id;
    record(l_row, 'ASSIGNED', 'ASSIGNED', NULL, 'Assigned to ' || UPPER(p_assignee) || ', ' || p_priority);
  END;

  PROCEDURE reassign_case (p_case_id IN NUMBER, p_version_no IN NUMBER, p_assignee IN VARCHAR2) IS
    l_row csc_case%ROWTYPE;
  BEGIN
    require_role('COORDINATOR', 'reassign a case');
    l_row := lock_case(p_case_id, p_version_no);
    IF l_row.status <> 'ASSIGNED' THEN
      fail(10, 'A case can be reassigned only before work starts (status ASSIGNED); this one is ' || l_row.status);  -- CSC-BR-010
    END IF;
    check_officer(p_assignee, 9);
    UPDATE csc_case SET assignee = UPPER(p_assignee) WHERE case_id = p_case_id;
    record(l_row, 'REASSIGNED', 'ASSIGNED', NULL, l_row.assignee || ' to ' || UPPER(p_assignee));
  END;

  PROCEDURE start_work (p_case_id IN NUMBER, p_version_no IN NUMBER) IS
    l_row csc_case%ROWTYPE;
  BEGIN
    require_role('OFFICER', 'start work');
    l_row := lock_case(p_case_id, p_version_no);
    require_status(l_row, 'ASSIGNED', 'start work');
    require_assignee(l_row);
    UPDATE csc_case SET status = 'IN_PROGRESS' WHERE case_id = p_case_id;
    record(l_row, 'WORK_STARTED', 'IN_PROGRESS');
  END;

  PROCEDURE save_resolution (p_case_id IN NUMBER, p_version_no IN NUMBER, p_work_summary IN VARCHAR2,
                             p_resolution_code IN VARCHAR2, p_resolution_text IN VARCHAR2) IS
    l_row csc_case%ROWTYPE;
  BEGIN
    require_role('OFFICER', 'record a resolution');
    l_row := lock_case(p_case_id, p_version_no);
    require_status(l_row, 'IN_PROGRESS', 'record a resolution');
    require_assignee(l_row);
    IF p_resolution_code IS NOT NULL AND p_resolution_code NOT IN ('FIXED', 'WORKAROUND', 'NO_FAULT', 'REFERRED') THEN
      fail(13, 'Choose a resolution code: Fixed, Workaround, No fault or Referred');  -- CSC-BR-013
    END IF;
    UPDATE csc_case
       SET work_summary = p_work_summary, resolution_code = p_resolution_code, resolution_text = p_resolution_text
     WHERE case_id = p_case_id;
    record(l_row, 'RESOLUTION_SAVED', 'IN_PROGRESS');
  END;

  PROCEDURE submit_resolution (p_case_id IN NUMBER, p_version_no IN NUMBER) IS
    l_row csc_case%ROWTYPE;
    l_missing VARCHAR2(100);
  BEGIN
    require_role('OFFICER', 'submit a resolution');
    l_row := lock_case(p_case_id, p_version_no);
    require_status(l_row, 'IN_PROGRESS', 'submit a resolution');
    require_assignee(l_row);
    l_missing := LTRIM(CASE WHEN TRIM(l_row.work_summary) IS NULL THEN ', work summary' END
                    || CASE WHEN l_row.resolution_code IS NULL THEN ', resolution code' END
                    || CASE WHEN TRIM(l_row.resolution_text) IS NULL THEN ', resolution text' END, ', ');
    IF l_missing IS NOT NULL THEN
      fail(13, 'Enter the ' || l_missing || ' before submitting the resolution');  -- CSC-BR-013
    END IF;
    UPDATE csc_case SET status = 'REVIEW', resolution_submitted_by = g_user WHERE case_id = p_case_id;
    record(l_row, 'RESOLUTION_SUBMITTED', 'REVIEW');
  END;

  PROCEDURE check_reviewer (p_row IN csc_case%ROWTYPE) IS
  BEGIN
    IF p_row.resolution_submitted_by = g_user THEN
      fail(14, 'You submitted this resolution; another supervisor must review it');  -- CSC-BR-014
    END IF;
  END;

  PROCEDURE return_case (p_case_id IN NUMBER, p_version_no IN NUMBER, p_reason IN VARCHAR2) IS
    l_row csc_case%ROWTYPE;
  BEGIN
    require_role('SUPERVISOR', 'return a case');
    l_row := lock_case(p_case_id, p_version_no);
    require_status(l_row, 'REVIEW', 'return it');
    check_reviewer(l_row);
    IF TRIM(p_reason) IS NULL THEN
      fail(15, 'Give a reason for returning the case');  -- CSC-BR-015
    END IF;
    check_officer(l_row.assignee, 16);
    -- CSC-BR-016: the assignee and the resolution stay; the officer picks up where they left off.
    UPDATE csc_case SET status = 'IN_PROGRESS', return_reason = p_reason, resolution_submitted_by = NULL
     WHERE case_id = p_case_id;
    record(l_row, 'RETURNED', 'IN_PROGRESS', p_reason);
  END;

  PROCEDURE close_case (p_case_id IN NUMBER, p_version_no IN NUMBER, p_comment IN VARCHAR2) IS
    l_row csc_case%ROWTYPE;
  BEGIN
    require_role('SUPERVISOR', 'close a case');
    l_row := lock_case(p_case_id, p_version_no);
    require_status(l_row, 'REVIEW', 'close it');
    check_reviewer(l_row);
    IF TRIM(p_comment) IS NULL THEN
      fail(17, 'Enter a review comment before closing the case');  -- CSC-BR-017
    END IF;
    UPDATE csc_case
       SET status = 'CLOSED', review_comment = p_comment, closed_by = g_user, closed_at = SYSTIMESTAMP
     WHERE case_id = p_case_id;
    record(l_row, 'CLOSED', 'CLOSED', p_comment);
  END;

  PROCEDURE add_note (p_case_id IN NUMBER, p_note_text IN VARCHAR2) IS
    l_row csc_case%ROWTYPE;
  BEGIN
    load_caller;
    IF NOT (is_role('INTAKE') OR is_role('COORDINATOR') OR is_role('OFFICER') OR is_role('SUPERVISOR')) THEN
      fail(2, 'Reviewers can read notes but not add them');  -- CSC-BR-002
    END IF;
    l_row := lock_case(p_case_id, NULL);
    IF TRIM(p_note_text) IS NULL THEN
      fail(19, 'A note needs some text');  -- CSC-BR-019
    END IF;
    INSERT INTO csc_note (note_id, case_id, office_id, author, note_text)
    VALUES (csc_note_seq.NEXTVAL, p_case_id, l_row.office_id, g_user, p_note_text);
    INSERT INTO csc_case_event (event_id, case_id, office_id, event_type, from_status, to_status, actor, case_version)
    VALUES (csc_event_seq.NEXTVAL, p_case_id, l_row.office_id, 'NOTE_ADDED', l_row.status, l_row.status, g_user,
            l_row.version_no);
  END;

  FUNCTION actions (p_case_id IN NUMBER) RETURN VARCHAR2 IS
    l_row csc_case%ROWTYPE;
    l_out VARCHAR2(400);
    PROCEDURE add (p_name IN VARCHAR2) IS
    BEGIN
      l_out := l_out || CASE WHEN l_out IS NOT NULL THEN ',' END || p_name;
    END;
  BEGIN
    g_user := SYS_CONTEXT('USERENV', 'SESSION_USER');
    SELECT * INTO l_row FROM csc_case WHERE case_id = p_case_id;
    IF l_row.status = 'CLOSED' THEN
      RETURN NULL;
    END IF;
    IF is_role('INTAKE') AND l_row.status = 'DRAFT' AND l_row.created_by = g_user THEN
      add('SAVE_CAPTURE'); add('SUBMIT_CASE');
    END IF;
    IF is_role('COORDINATOR') AND l_row.status = 'TRIAGE' THEN add('ASSIGN_CASE'); END IF;
    IF is_role('COORDINATOR') AND l_row.status = 'ASSIGNED' THEN add('REASSIGN_CASE'); END IF;
    IF is_role('OFFICER') AND l_row.assignee = g_user THEN
      IF l_row.status = 'ASSIGNED' THEN add('START_WORK'); END IF;
      IF l_row.status = 'IN_PROGRESS' THEN add('SAVE_RESOLUTION'); add('SUBMIT_RESOLUTION'); END IF;
    END IF;
    IF is_role('SUPERVISOR') AND l_row.status = 'REVIEW' AND NVL(l_row.resolution_submitted_by, '-') <> g_user THEN
      add('RETURN_CASE'); add('CLOSE_CASE');
    END IF;
    IF is_role('INTAKE') OR is_role('COORDINATOR') OR is_role('OFFICER') OR is_role('SUPERVISOR') THEN
      add('ADD_NOTE');
    END IF;
    RETURN l_out;
  EXCEPTION
    WHEN NO_DATA_FOUND THEN
      RETURN NULL;
  END;
END csc_api;
/
