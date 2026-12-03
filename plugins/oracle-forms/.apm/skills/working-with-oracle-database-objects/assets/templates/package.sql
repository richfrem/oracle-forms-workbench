-- Template: package spec and body. Replace <PACKAGE>, <TABLE>. Callers compile against the spec only.
CREATE OR REPLACE PACKAGE <PACKAGE> AUTHID DEFINER IS
  PROCEDURE set_status (p_id IN <TABLE>.<TABLE>_id%TYPE, p_status IN <TABLE>.status%TYPE);
  FUNCTION  active_count RETURN PLS_INTEGER;
END <PACKAGE>;
/
CREATE OR REPLACE PACKAGE BODY <PACKAGE> IS
  PROCEDURE check_status (p_status IN VARCHAR2) IS        -- private helper
  BEGIN
    IF p_status NOT IN ('A','I') THEN
      RAISE_APPLICATION_ERROR(-20002, 'Status must be A or I');
    END IF;
  END check_status;

  PROCEDURE set_status (p_id IN <TABLE>.<TABLE>_id%TYPE, p_status IN <TABLE>.status%TYPE) IS
  BEGIN
    check_status(p_status);
    UPDATE <TABLE> SET status = p_status WHERE <TABLE>_id = p_id;
  END set_status;

  FUNCTION active_count RETURN PLS_INTEGER IS
    l_n PLS_INTEGER;
  BEGIN
    SELECT COUNT(*) INTO l_n FROM <TABLE> WHERE status = 'A';
    RETURN l_n;
  END active_count;
END <PACKAGE>;
/
SHOW ERRORS PACKAGE BODY <PACKAGE>
