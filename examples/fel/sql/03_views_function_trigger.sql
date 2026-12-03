-- FEL example app: loan-days function, audit trigger and the two views. Run as an administrator.
ALTER SESSION SET CURRENT_SCHEMA = fel_owner;

CREATE OR REPLACE FUNCTION fel_loan_days (p_start IN DATE, p_end IN DATE) RETURN NUMBER IS
BEGIN
  IF p_start IS NULL OR p_end IS NULL OR p_end < p_start THEN
    RAISE_APPLICATION_ERROR(-20006, 'Loan dates are missing or reversed');
  END IF;
  RETURN TRUNC(p_end) - TRUNC(p_start) + 1;
END;
/

-- Who and when, set by the database (never trusted from the caller on update).
CREATE OR REPLACE TRIGGER fel_request_aud_trg
  BEFORE INSERT OR UPDATE ON fel_request
  FOR EACH ROW
BEGIN
  IF INSERTING THEN
    :NEW.created_by := NVL(:NEW.created_by, SYS_CONTEXT('USERENV', 'SESSION_USER'));
    :NEW.created_at := NVL(:NEW.created_at, SYSTIMESTAMP);
    :NEW.version_no := 1;
  ELSE
    :NEW.created_by := :OLD.created_by;
    :NEW.created_at := :OLD.created_at;
    :NEW.version_no := :OLD.version_no + 1;
  END IF;
  :NEW.updated_by := SYS_CONTEXT('USERENV', 'SESSION_USER');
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
