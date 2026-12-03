-- Template: loading data. Replace <TABLE>, <STAGE_TABLE>. Run with run_sql_file.py; it stops on the first error.
-- Generated INSERT files from scripts/csv_to_inserts.py look like the first block.
SET DEFINE OFF
INSERT INTO <TABLE> (code, name, amount) VALUES ('A100', 'First', 10.5);
INSERT INTO <TABLE> (code, name, amount) VALUES ('A101', 'O''Brien', 0);

-- Upsert from a staging table (rerunnable):
MERGE INTO <TABLE> t
USING (SELECT code, name, amount FROM <STAGE_TABLE>) s
ON (t.code = s.code)
WHEN MATCHED THEN UPDATE SET t.name = s.name, t.amount = s.amount
WHEN NOT MATCHED THEN INSERT (code, name, amount) VALUES (s.code, s.name, s.amount);

COMMIT;
