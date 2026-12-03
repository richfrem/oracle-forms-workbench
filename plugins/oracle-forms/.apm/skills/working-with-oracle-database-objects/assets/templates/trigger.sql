-- Template: database triggers. Replace <TABLE>, <VIEW>. Needs CREATE TRIGGER.
CREATE OR REPLACE TRIGGER <TABLE>_biu
  BEFORE INSERT OR UPDATE ON <TABLE>
  FOR EACH ROW
BEGIN
  :NEW.code := UPPER(TRIM(:NEW.code));
  IF INSERTING THEN
    :NEW.created_at := NVL(:NEW.created_at, SYSDATE);
  END IF;
END;
/
-- Make a join view writable:
CREATE OR REPLACE TRIGGER <VIEW>_iou
  INSTEAD OF UPDATE ON <VIEW>
  FOR EACH ROW
BEGIN
  UPDATE <TABLE> SET name = :NEW.name, amount = :NEW.amount WHERE <TABLE>_id = :OLD.<TABLE>_id;
END;
/
