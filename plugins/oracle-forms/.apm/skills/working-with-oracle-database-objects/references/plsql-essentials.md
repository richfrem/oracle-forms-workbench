# PL/SQL essentials

The same language runs in the database (stored units) and in Forms (triggers, program units, `.pll` libraries). Forms 14c's PL/SQL engine is 23.5, but Forms-side code cannot use every database feature (no SQL `BOOLEAN` columns, no bind of PL/SQL-only types to items).

## Contents

- [Block structure](#block-structure)
- [Queries into variables and cursors](#queries-into-variables-and-cursors)
- [Exceptions](#exceptions)
- [Bulk operations](#bulk-operations)
- [Dynamic SQL](#dynamic-sql)
- [Transactions](#transactions)

## Block structure

```sql
SET SERVEROUTPUT ON
DECLARE
  l_name  emp.last_name%TYPE;
  l_row   emp%ROWTYPE;
BEGIN
  SELECT last_name INTO l_name FROM emp WHERE emp_id = 1000;
  DBMS_OUTPUT.PUT_LINE('Name: ' || l_name);
EXCEPTION
  WHEN NO_DATA_FOUND THEN DBMS_OUTPUT.PUT_LINE('none');
END;
/
```

## Queries into variables and cursors

```sql
-- exactly one row expected: SELECT INTO (NO_DATA_FOUND / TOO_MANY_ROWS otherwise)
-- many rows: cursor FOR loop (opens, fetches, closes)
BEGIN
  FOR r IN (SELECT emp_id, last_name FROM emp WHERE dept_id = 10 ORDER BY last_name) LOOP
    DBMS_OUTPUT.PUT_LINE(r.emp_id || ' ' || r.last_name);
  END LOOP;
END;
/
-- explicit cursor with a parameter
DECLARE
  CURSOR c_emp (p_dept NUMBER) IS SELECT emp_id FROM emp WHERE dept_id = p_dept;
  l_id emp.emp_id%TYPE;
BEGIN
  OPEN c_emp(10);
  LOOP FETCH c_emp INTO l_id; EXIT WHEN c_emp%NOTFOUND; END LOOP;
  CLOSE c_emp;
END;
/
```

## Exceptions

```sql
DECLARE
  e_child_rows EXCEPTION;
  -- name an ORA- error
  PRAGMA EXCEPTION_INIT(e_child_rows, -2292);
BEGIN
  DELETE FROM dept WHERE dept_id = 10;
EXCEPTION
  WHEN e_child_rows THEN RAISE_APPLICATION_ERROR(-20010, 'Department still has employees');
  WHEN OTHERS THEN
    DBMS_OUTPUT.PUT_LINE(SQLERRM || CHR(10) || DBMS_UTILITY.FORMAT_ERROR_BACKTRACE);
    -- never swallow WHEN OTHERS
    RAISE;
END;
/
```

User errors use `-20000` to `-20999`. In Forms, a database error reaches `ON-ERROR` as `FRM-40508`/`FRM-40509` etc.; read `DBMS_ERROR_CODE` and `DBMS_ERROR_TEXT` for the `ORA-` part.

## Bulk operations

```sql
DECLARE
  TYPE t_ids IS TABLE OF emp.emp_id%TYPE;
  l_ids t_ids;
BEGIN
  SELECT emp_id BULK COLLECT INTO l_ids FROM emp WHERE dept_id = 10;
  FORALL i IN 1 .. l_ids.COUNT
    UPDATE emp SET salary = salary * 1.01 WHERE emp_id = l_ids(i);
END;
/
```

Row-by-row loops issuing DML are the usual cause of slow batch PL/SQL; `BULK COLLECT ... LIMIT n` and `FORALL` cut context switches.

## Dynamic SQL

```sql
-- bind values, never concatenate them
EXECUTE IMMEDIATE 'SELECT COUNT(*) FROM emp WHERE dept_id = :d' INTO l_n USING 10;
-- DDL commits
EXECUTE IMMEDIATE 'TRUNCATE TABLE work_tab';
-- validate identifiers
l_sql := 'SELECT COUNT(*) FROM ' || DBMS_ASSERT.SQL_OBJECT_NAME(p_table);
```

Forms has its own `FORMS_DDL('...')` for DDL and dynamic statements from the form; check `FORM_SUCCESS` and `DBMS_ERROR_TEXT` after it.

## Name resolution traps

Inside SQL in PL/SQL, a column name wins over a PL/SQL name. In a package function `office_id`, `WHERE o.office_id = office_id` compares the column with itself and matches every row (no error, wrong answer). Qualify the PL/SQL name (`fel_access.office_id`, `my_proc.p_id`) or use a prefix for parameters and variables (`p_`, `l_`).

## Transactions

DML is not visible to other sessions until `COMMIT`; DDL commits implicitly (and the open transaction with it). `SAVEPOINT s` / `ROLLBACK TO s` undo part of a transaction. In Forms, `COMMIT_FORM` (or the Save key) posts and commits; database code called from Forms should not commit on its own.
