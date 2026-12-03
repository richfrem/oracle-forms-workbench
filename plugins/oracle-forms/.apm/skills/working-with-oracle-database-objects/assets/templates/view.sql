-- Template: views. Replace <VIEW>, <TABLE>, <PARENT_TABLE>.
CREATE OR REPLACE VIEW <VIEW> AS
  SELECT t.<TABLE>_id, t.code, t.name, t.amount, p.name AS parent_name
  FROM   <TABLE> t
  LEFT JOIN <PARENT_TABLE> p ON p.<PARENT_TABLE>_id = t.<PARENT_TABLE>_id
  WHERE  t.status = 'A';

-- Rows written through the view must stay visible through it:
CREATE OR REPLACE VIEW <VIEW>_active AS
  SELECT <TABLE>_id, code, name, amount, status FROM <TABLE> WHERE status = 'A'
  WITH CHECK OPTION CONSTRAINT <VIEW>_active_ck;

-- Read-only view for reporting roles:
CREATE OR REPLACE VIEW <VIEW>_ro AS SELECT <TABLE>_id, code, name FROM <TABLE> WITH READ ONLY;
