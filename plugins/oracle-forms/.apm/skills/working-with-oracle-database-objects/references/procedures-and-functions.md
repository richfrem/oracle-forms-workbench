# Procedures and functions

## Contents

- [Create](#create)
- [Parameters](#parameters)
- [Rights: definer or invoker](#rights-definer-or-invoker)
- [Compile, errors and run](#compile-errors-and-run)

## Create

```sql
CREATE OR REPLACE PROCEDURE raise_salary (
  p_emp_id IN  emp.emp_id%TYPE,
  p_pct    IN  NUMBER DEFAULT 10,
  p_new    OUT emp.salary%TYPE
) IS
BEGIN
  UPDATE emp SET salary = salary * (1 + p_pct / 100)
  WHERE  emp_id = p_emp_id
  RETURNING salary INTO p_new;
  IF SQL%ROWCOUNT = 0 THEN
    RAISE_APPLICATION_ERROR(-20001, 'No employee ' || p_emp_id);
  END IF;
END raise_salary;
/

CREATE OR REPLACE FUNCTION dept_headcount (p_dept_id IN dept.dept_id%TYPE) RETURN PLS_INTEGER IS
  l_count PLS_INTEGER;
BEGIN
  SELECT COUNT(*) INTO l_count FROM emp WHERE dept_id = p_dept_id;
  RETURN l_count;
END dept_headcount;
/
```

The `/` on its own line ends a PL/SQL unit in SQL*Plus. `%TYPE` and `%ROWTYPE` follow column changes. Do not `COMMIT` inside routines called from Forms: Forms owns the transaction (commit on save, rollback on exit).

## Parameters

`IN` (default, read-only), `OUT` (set by the routine), `IN OUT`. Functions used in SQL may not change data or have `OUT` parameters. Named notation `raise_salary(p_emp_id => 7, p_pct => 5, p_new => l_new)` survives parameter reordering.

## Rights: definer or invoker

- **Definer's rights** (default, `AUTHID DEFINER`): the code runs with the **owner's** privileges, and **roles are disabled** while it compiles and runs. A table the owner can read only through a role gives `PL/SQL: ORA-00942: table or view does not exist` (`PLS-00201` for routines) at compile time. Fix: a **direct** grant to the owner (`inspect_db_objects.py access <OBJ>` shows which kind exists).
- **Invoker's rights** (`AUTHID CURRENT_USER`): runs with the caller's privileges (roles enabled in the caller's session). Use for generic utilities.

## Compile, errors and run

```sql
ALTER PROCEDURE raise_salary COMPILE;
SHOW ERRORS PROCEDURE raise_salary          -- SQL*Plus; or SELECT * FROM user_errors WHERE name = 'RAISE_SALARY'
VARIABLE n NUMBER
EXEC raise_salary(p_emp_id => 1000, p_pct => 5, p_new => :n)
PRINT n
SELECT dept_headcount(10) FROM dual;
```

`inspect_db_objects.py invalid` lists invalid objects with their errors; `source <NAME>` prints the code; `deps <NAME>` shows what it uses. Grant use with `GRANT EXECUTE ON raise_salary TO <role or user>` ([users-roles-and-grants.md](users-roles-and-grants.md)).
