-- Template: stored procedure. Replace <PROCEDURE>, <TABLE>. No COMMIT: the caller (or Forms) commits.
CREATE OR REPLACE PROCEDURE <PROCEDURE> (
  p_id     IN  <TABLE>.<TABLE>_id%TYPE,
  p_amount IN  <TABLE>.amount%TYPE,
  p_result OUT VARCHAR2
) AUTHID DEFINER IS
BEGIN
  UPDATE <TABLE> SET amount = p_amount WHERE <TABLE>_id = p_id;
  IF SQL%ROWCOUNT = 0 THEN
    RAISE_APPLICATION_ERROR(-20001, 'No <TABLE> row ' || p_id);
  END IF;
  p_result := 'OK';
EXCEPTION
  WHEN OTHERS THEN
    p_result := SQLERRM;
    RAISE;
END <PROCEDURE>;
/
SHOW ERRORS PROCEDURE <PROCEDURE>
