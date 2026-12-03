# Packages

## Contents

- [Specification and body](#specification-and-body)
- [Why packages](#why-packages)
- [State and ORA-04068](#state-and-ora-04068)
- [Useful Oracle-supplied packages](#useful-oracle-supplied-packages)

## Specification and body

```sql
CREATE OR REPLACE PACKAGE emp_api AUTHID DEFINER IS
  c_max_pct CONSTANT NUMBER := 25;
  e_too_much EXCEPTION;
  PROCEDURE raise_salary (p_emp_id IN emp.emp_id%TYPE, p_pct IN NUMBER);
  FUNCTION  headcount   (p_dept_id IN dept.dept_id%TYPE) RETURN PLS_INTEGER;
END emp_api;
/
CREATE OR REPLACE PACKAGE BODY emp_api IS
  PROCEDURE log_change (p_msg IN VARCHAR2) IS          -- private: not in the spec
  BEGIN NULL; END;

  PROCEDURE raise_salary (p_emp_id IN emp.emp_id%TYPE, p_pct IN NUMBER) IS
  BEGIN
    IF p_pct > c_max_pct THEN RAISE e_too_much; END IF;
    UPDATE emp SET salary = salary * (1 + p_pct / 100) WHERE emp_id = p_emp_id;
    log_change('raise ' || p_emp_id);
  END raise_salary;

  FUNCTION headcount (p_dept_id IN dept.dept_id%TYPE) RETURN PLS_INTEGER IS
    l_n PLS_INTEGER;
  BEGIN
    SELECT COUNT(*) INTO l_n FROM emp WHERE dept_id = p_dept_id;
    RETURN l_n;
  END headcount;
END emp_api;
/
```

## Why packages

- The **spec** is the contract callers compile against; changing only the **body** does not invalidate callers (Forms modules included).
- Private helpers, constants, exceptions and types in one unit; one `GRANT EXECUTE ON emp_api` covers it all.
- Overloading (same name, different parameters).

## State and ORA-04068

Package-level variables keep their value for the session. Recompiling a package with state while sessions use it gives those sessions `ORA-04068: existing state of packages has been discarded` once; Forms users see it after a deploy. Keep packages stateless where possible, or add `PRAGMA SERIALLY_REUSABLE`.

## Useful Oracle-supplied packages

| Package | For |
|---|---|
| `DBMS_OUTPUT` | Debug text (`SET SERVEROUTPUT ON` in SQL*Plus; invisible in Forms) |
| `DBMS_METADATA` | DDL of an object (`inspect_db_objects.py ddl`) |
| `DBMS_UTILITY` | `FORMAT_ERROR_BACKTRACE`, `FORMAT_CALL_STACK` |
| `DBMS_LOCK` / `DBMS_SESSION` | `DBMS_SESSION.SLEEP` (18c+), application locks |
| `DBMS_SQL`, `EXECUTE IMMEDIATE` | Dynamic SQL ([plsql-essentials.md](plsql-essentials.md)) |
| `UTL_FILE`, `UTL_HTTP` | Server-side files and HTTP (need directory objects / ACLs) |
