-- Template: sequence. Replace <SEQUENCE>. Prefer an identity column (see table.sql) for new tables.
DECLARE
  l_n PLS_INTEGER;
BEGIN
  SELECT COUNT(*) INTO l_n FROM user_sequences WHERE sequence_name = '<SEQUENCE>';
  IF l_n = 0 THEN
    EXECUTE IMMEDIATE 'CREATE SEQUENCE <SEQUENCE> START WITH 1 INCREMENT BY 1 CACHE 20 NOCYCLE';
  END IF;
END;
/
-- Use: INSERT ... VALUES (<SEQUENCE>.NEXTVAL, ...);  Forms PRE-INSERT: :blk.id := <SEQUENCE>.NEXTVAL;
