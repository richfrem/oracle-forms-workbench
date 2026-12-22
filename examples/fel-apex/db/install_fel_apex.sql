-- FEL-APEX Pilot Schema & API (for APEX_DEV_OWNER in APEXPDB1).
-- Reuses examples/fel/sql definitions; adapts SESSION_USER -> fel_current_user (APEX$SESSION.APP_USER).
-- NOTE: VPD policy registration requires DBA/DBMS_RLS (applied separately when testing cross-office VPD).

SET DEFINE OFF
WHENEVER SQLERROR EXIT FAILURE

CREATE OR REPLACE FUNCTION fel_current_user RETURN VARCHAR2 IS
  l_apex_user VARCHAR2(255) := SYS_CONTEXT('APEX$SESSION', 'APP_USER');
BEGIN
  IF l_apex_user IS NOT NULL THEN
    RETURN UPPER(l_apex_user);
  END IF;
  RETURN SYS_CONTEXT('USERENV', 'SESSION_USER');
END fel_current_user;
/

CREATE SEQUENCE fel_request_seq START WITH 1000 NOCACHE;
CREATE SEQUENCE fel_request_line_seq START WITH 1000 NOCACHE;

CREATE TABLE fel_office (
  office_id    NUMBER(10)    NOT NULL,
  office_code  VARCHAR2(10)  NOT NULL,
  office_name  VARCHAR2(80)  NOT NULL,
  CONSTRAINT fel_office_pk PRIMARY KEY (office_id),
  CONSTRAINT fel_office_code_uk UNIQUE (office_code)
);

CREATE TABLE fel_user_access (
  db_username   VARCHAR2(128) NOT NULL,
  office_id     NUMBER(10)    NOT NULL,
  access_level  VARCHAR2(12)  NOT NULL,
  active_flag   CHAR(1)       DEFAULT 'Y' NOT NULL,
  CONSTRAINT fel_ua_pk PRIMARY KEY (db_username),
  CONSTRAINT fel_ua_upper_ck CHECK (db_username = UPPER(db_username)),
  CONSTRAINT fel_ua_level_ck CHECK (access_level IN ('CLERK','SUPERVISOR','REVIEWER')),
  CONSTRAINT fel_ua_active_ck CHECK (active_flag IN ('Y','N')),
  CONSTRAINT fel_ua_office_fk FOREIGN KEY (office_id) REFERENCES fel_office (office_id)
);
CREATE INDEX fel_ua_office_ix ON fel_user_access (office_id);

CREATE TABLE fel_equipment (
  equipment_id     NUMBER(10)   NOT NULL,
  equipment_code   VARCHAR2(12) NOT NULL,
  equipment_name   VARCHAR2(80) NOT NULL,
  max_request_qty  NUMBER(3)    NOT NULL,
  active_flag      CHAR(1)      DEFAULT 'Y' NOT NULL,
  CONSTRAINT fel_equipment_pk PRIMARY KEY (equipment_id),
  CONSTRAINT fel_equipment_code_uk UNIQUE (equipment_code),
  CONSTRAINT fel_equipment_qty_ck CHECK (max_request_qty BETWEEN 1 AND 20),
  CONSTRAINT fel_equipment_active_ck CHECK (active_flag IN ('Y','N'))
);

CREATE TABLE fel_request (
  request_id     NUMBER(10)     NOT NULL,
  office_id      NUMBER(10)     NOT NULL,
  purpose        VARCHAR2(200)  NOT NULL,
  start_date     DATE           NOT NULL,
  end_date       DATE           NOT NULL,
  status         VARCHAR2(12)   DEFAULT 'DRAFT' NOT NULL,
  decision_note  VARCHAR2(400),
  decided_by     VARCHAR2(128),
  decided_at     TIMESTAMP,
  created_by     VARCHAR2(128)  NOT NULL,
  created_at     TIMESTAMP      NOT NULL,
  updated_by     VARCHAR2(128)  NOT NULL,
  updated_at     TIMESTAMP      NOT NULL,
  version_no     NUMBER(10)     DEFAULT 1 NOT NULL,
  CONSTRAINT fel_request_pk PRIMARY KEY (request_id),
  CONSTRAINT fel_request_office_fk FOREIGN KEY (office_id) REFERENCES fel_office (office_id),
  CONSTRAINT fel_request_creator_fk FOREIGN KEY (created_by) REFERENCES fel_user_access (db_username),
  CONSTRAINT fel_request_decider_fk FOREIGN KEY (decided_by) REFERENCES fel_user_access (db_username),
  CONSTRAINT fel_request_status_ck CHECK (status IN ('DRAFT','SUBMITTED','APPROVED','REJECTED')),
  CONSTRAINT fel_request_dates_ck CHECK (end_date >= start_date AND end_date <= start_date + 13),
  CONSTRAINT fel_request_whole_days_ck CHECK (start_date = TRUNC(start_date) AND end_date = TRUNC(end_date)),
  CONSTRAINT fel_request_decision_ck CHECK (
    (status IN ('DRAFT','SUBMITTED') AND decided_by IS NULL AND decided_at IS NULL)
    OR (status IN ('APPROVED','REJECTED') AND decided_by IS NOT NULL AND decided_at IS NOT NULL)),
  CONSTRAINT fel_request_reject_note_ck CHECK (status <> 'REJECTED' OR TRIM(decision_note) IS NOT NULL),
  CONSTRAINT fel_request_four_eyes_ck CHECK (decided_by IS NULL OR decided_by <> created_by),
  CONSTRAINT fel_request_version_ck CHECK (version_no >= 1)
);
CREATE INDEX fel_req_search_ix ON fel_request (office_id, status, start_date);
CREATE INDEX fel_req_creator_ix ON fel_request (created_by);
CREATE INDEX fel_req_decider_ix ON fel_request (decided_by);

CREATE TABLE fel_request_line (
  request_line_id  NUMBER(10) NOT NULL,
  request_id       NUMBER(10) NOT NULL,
  equipment_id     NUMBER(10) NOT NULL,
  quantity         NUMBER(3)  NOT NULL,
  CONSTRAINT fel_request_line_pk PRIMARY KEY (request_line_id),
  CONSTRAINT fel_line_request_fk FOREIGN KEY (request_id) REFERENCES fel_request (request_id),
  CONSTRAINT fel_line_equipment_fk FOREIGN KEY (equipment_id) REFERENCES fel_equipment (equipment_id),
  CONSTRAINT fel_line_qty_ck CHECK (quantity BETWEEN 1 AND 20),
  CONSTRAINT fel_line_uk UNIQUE (request_id, equipment_id)
);
CREATE INDEX fel_line_equip_ix ON fel_request_line (equipment_id);

CREATE OR REPLACE FUNCTION fel_loan_days (p_start IN DATE, p_end IN DATE) RETURN NUMBER IS
BEGIN
  IF p_start IS NULL OR p_end IS NULL OR p_end < p_start THEN
    RAISE_APPLICATION_ERROR(-20006, 'Loan dates are missing or reversed');
  END IF;
  RETURN TRUNC(p_end) - TRUNC(p_start) + 1;
END;
/

CREATE OR REPLACE TRIGGER fel_request_aud_trg
  BEFORE INSERT OR UPDATE ON fel_request
  FOR EACH ROW
BEGIN
  IF INSERTING THEN
    :NEW.created_by := NVL(:NEW.created_by, fel_current_user);
    :NEW.created_at := NVL(:NEW.created_at, SYSTIMESTAMP);
    :NEW.version_no := 1;
  ELSE
    :NEW.created_by := :OLD.created_by;
    :NEW.created_at := :OLD.created_at;
    :NEW.version_no := :OLD.version_no + 1;
  END IF;
  :NEW.updated_by := fel_current_user;
  :NEW.updated_at := SYSTIMESTAMP;
END;
/

CREATE OR REPLACE VIEW fel_request_summary_v AS
SELECT r.request_id, o.office_code, o.office_name, r.purpose, r.start_date, r.end_date,
       fel_loan_days(r.start_date, r.end_date) AS loan_days, r.status, r.decision_note,
       r.created_by, r.created_at, r.decided_by, r.decided_at, r.version_no,
       (SELECT COUNT(*) FROM fel_request_line l WHERE l.request_id = r.request_id) AS line_count,
       (SELECT NVL(SUM(l.quantity), 0) FROM fel_request_line l WHERE l.request_id = r.request_id) AS total_units
  FROM fel_request r
  JOIN fel_office o ON o.office_id = r.office_id
WITH READ ONLY;

CREATE OR REPLACE VIEW fel_active_equipment_v AS
SELECT equipment_id, equipment_code, equipment_name, max_request_qty
  FROM fel_equipment
 WHERE active_flag = 'Y'
WITH READ ONLY;

CREATE OR REPLACE PACKAGE fel_access IS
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
     WHERE db_username = fel_current_user AND active_flag = 'Y';
    RETURN l_level;
  EXCEPTION WHEN NO_DATA_FOUND THEN RETURN NULL;
  END;

  FUNCTION office_id RETURN NUMBER IS
    l_id fel_user_access.office_id%TYPE;
  BEGIN
    SELECT office_id INTO l_id FROM fel_user_access
     WHERE db_username = fel_current_user AND active_flag = 'Y';
    RETURN l_id;
  EXCEPTION WHEN NO_DATA_FOUND THEN RETURN NULL;
  END;

  FUNCTION office_name RETURN VARCHAR2 IS
    l_name fel_office.office_name%TYPE;
  BEGIN
    SELECT o.office_name INTO l_name FROM fel_office o WHERE o.office_id = fel_access.office_id;
    RETURN l_name;
  EXCEPTION WHEN NO_DATA_FOUND THEN RETURN NULL;
  END;
END fel_access;
/

CREATE OR REPLACE PACKAGE fel_api IS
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
  g_user   fel_user_access.db_username%TYPE;
  g_level  fel_user_access.access_level%TYPE;
  g_office fel_user_access.office_id%TYPE;

  PROCEDURE load_caller IS
  BEGIN
    SELECT db_username, access_level, office_id INTO g_user, g_level, g_office
      FROM fel_user_access
     WHERE db_username = fel_current_user AND active_flag = 'Y';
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
    IF p_version_no IS NULL OR p_row.version_no <> p_version_no THEN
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

-- Seed reference data (matching examples/fel/data/*.csv + APEX_DEV_ADMIN mapped as Alder SUPERVISOR)
INSERT INTO fel_office VALUES (10, 'ALDER', 'Alder field office');
INSERT INTO fel_office VALUES (20, 'CEDAR', 'Cedar field office');

INSERT INTO fel_user_access VALUES ('FEL_CLERK_A', 10, 'CLERK', 'Y');
INSERT INTO fel_user_access VALUES ('FEL_CLERK_B', 10, 'CLERK', 'Y');
INSERT INTO fel_user_access VALUES ('FEL_SUP_A', 10, 'SUPERVISOR', 'Y');
INSERT INTO fel_user_access VALUES ('FEL_REVIEW_A', 10, 'REVIEWER', 'Y');
INSERT INTO fel_user_access VALUES ('FEL_CLERK_C', 20, 'CLERK', 'Y');
INSERT INTO fel_user_access VALUES ('APEX_DEV_ADMIN', 10, 'SUPERVISOR', 'Y');

INSERT INTO fel_equipment VALUES (1, 'CLIPBOARD', 'Survey clipboard', 10, 'Y');
INSERT INTO fel_equipment VALUES (2, 'WHEEL', 'Measuring wheel', 4, 'Y');
INSERT INTO fel_equipment VALUES (3, 'RADIO', 'Field radio', 6, 'Y');
INSERT INTO fel_equipment VALUES (4, 'VEST', 'Safety vest', 20, 'Y');
INSERT INTO fel_equipment VALUES (5, 'NOTEBOOK', 'Waterproof notebook', 20, 'Y');
INSERT INTO fel_equipment VALUES (6, 'CAMERA', 'Demonstration camera (retired)', 2, 'N');

-- Seed requests & lines (matching examples/fel/sql/06_seed_requests.sql)
INSERT INTO fel_request (request_id, office_id, purpose, start_date, end_date, status, created_by)
VALUES (101, 10, 'Stream survey at the north creek', TRUNC(SYSDATE) + 7, TRUNC(SYSDATE) + 9, 'DRAFT', 'FEL_CLERK_A');
INSERT INTO fel_request (request_id, office_id, purpose, start_date, end_date, status, created_by)
VALUES (102, 10, 'Trail inspection, east loop', TRUNC(SYSDATE) + 3, TRUNC(SYSDATE) + 4, 'SUBMITTED', 'FEL_CLERK_A');
INSERT INTO fel_request (request_id, office_id, purpose, start_date, end_date, status, created_by, decided_by, decided_at)
VALUES (103, 10, 'Culvert count after the spring melt', TRUNC(SYSDATE) + 1, TRUNC(SYSDATE) + 5, 'APPROVED', 'FEL_CLERK_B', 'FEL_SUP_A', SYSTIMESTAMP);
INSERT INTO fel_request (request_id, office_id, purpose, start_date, end_date, status, created_by, decision_note, decided_by, decided_at)
VALUES (104, 10, 'Weekend demonstration day', TRUNC(SYSDATE) + 10, TRUNC(SYSDATE) + 11, 'REJECTED', 'FEL_CLERK_B', 'Overlaps the radio maintenance window; resubmit next month', 'FEL_SUP_A', SYSTIMESTAMP);
INSERT INTO fel_request (request_id, office_id, purpose, start_date, end_date, status, created_by)
VALUES (201, 20, 'Coastal plot photos', TRUNC(SYSDATE) + 5, TRUNC(SYSDATE) + 6, 'DRAFT', 'FEL_CLERK_C');
INSERT INTO fel_request (request_id, office_id, purpose, start_date, end_date, status, created_by)
VALUES (202, 20, 'Seedling survival count', TRUNC(SYSDATE) + 2, TRUNC(SYSDATE) + 8, 'SUBMITTED', 'FEL_CLERK_C');
INSERT INTO fel_request (request_id, office_id, purpose, start_date, end_date, status, created_by, decided_by, decided_at)
VALUES (203, 20, 'Bridge deck measurements', TRUNC(SYSDATE) + 4, TRUNC(SYSDATE) + 4, 'APPROVED', 'FEL_CLERK_C', 'FEL_SUP_A', SYSTIMESTAMP);
INSERT INTO fel_request (request_id, office_id, purpose, start_date, end_date, status, created_by, decision_note, decided_by, decided_at)
VALUES (204, 20, 'Two-week equipment trial', TRUNC(SYSDATE) + 6, TRUNC(SYSDATE) + 19, 'REJECTED', 'FEL_CLERK_C', 'Fourteen days is the longest loan; split the trial', 'FEL_SUP_A', SYSTIMESTAMP);

INSERT INTO fel_request_line (request_line_id, request_id, equipment_id, quantity) VALUES (1, 101, 1, 2);
INSERT INTO fel_request_line (request_line_id, request_id, equipment_id, quantity) VALUES (2, 101, 2, 1);
INSERT INTO fel_request_line (request_line_id, request_id, equipment_id, quantity) VALUES (3, 102, 4, 6);
INSERT INTO fel_request_line (request_line_id, request_id, equipment_id, quantity) VALUES (4, 103, 3, 2);
INSERT INTO fel_request_line (request_line_id, request_id, equipment_id, quantity) VALUES (5, 103, 5, 4);
INSERT INTO fel_request_line (request_line_id, request_id, equipment_id, quantity) VALUES (6, 104, 3, 6);
INSERT INTO fel_request_line (request_line_id, request_id, equipment_id, quantity) VALUES (7, 201, 5, 2);
INSERT INTO fel_request_line (request_line_id, request_id, equipment_id, quantity) VALUES (8, 202, 1, 3);
INSERT INTO fel_request_line (request_line_id, request_id, equipment_id, quantity) VALUES (9, 203, 2, 2);
INSERT INTO fel_request_line (request_line_id, request_id, equipment_id, quantity) VALUES (10, 204, 4, 10);
COMMIT;

SELECT COUNT(*) AS fel_requests_loaded FROM fel_request_summary_v;
