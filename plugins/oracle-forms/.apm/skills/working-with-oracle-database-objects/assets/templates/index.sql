-- Template: indexes. Replace <TABLE>, <COLUMN>s. Run once (CREATE INDEX has no OR REPLACE).
CREATE INDEX <TABLE>_<COLUMN>_ix ON <TABLE> (<COLUMN>);
-- leading column first
CREATE INDEX <TABLE>_<COLUMN1>_<COLUMN2>_ix ON <TABLE> (<COLUMN1>, <COLUMN2>);
-- for WHERE UPPER(name) = ...
CREATE INDEX <TABLE>_upper_name_ix ON <TABLE> (UPPER(name));
-- Check it is used:
EXPLAIN PLAN FOR SELECT * FROM <TABLE> WHERE UPPER(name) = 'X';
SELECT plan_table_output FROM TABLE(DBMS_XPLAN.DISPLAY(NULL, NULL, 'BASIC'));
