# Database triggers

Database triggers fire in the database for every client. Forms triggers (`PRE-INSERT`, `WHEN-VALIDATE-ITEM`, …) fire only in the form. Decide which layer owns a rule; doing both causes double work or conflicts.

## Contents

- [Row and statement triggers](#row-and-statement-triggers)
- [INSTEAD OF triggers on views](#instead-of-triggers-on-views)
- [Rules and pitfalls](#rules-and-pitfalls)

## Row and statement triggers

```sql
CREATE OR REPLACE TRIGGER emp_biu
  BEFORE INSERT OR UPDATE ON emp
  FOR EACH ROW
BEGIN
  :NEW.last_name := INITCAP(:NEW.last_name);
  IF INSERTING AND :NEW.hire_date IS NULL THEN
    :NEW.hire_date := SYSDATE;
  END IF;
END;
/

CREATE OR REPLACE TRIGGER emp_audit_aiud
  AFTER INSERT OR UPDATE OR DELETE ON emp
BEGIN
  -- statement level: once per statement, no :NEW/:OLD
  NULL;
END;
/
ALTER TRIGGER emp_biu DISABLE;
ALTER TABLE emp ENABLE ALL TRIGGERS;
```

Needs `CREATE TRIGGER` (own tables). `:NEW` and `:OLD` exist only in row triggers; `WHEN (NEW.salary > 0)` (no colon) filters rows cheaply.

## INSTEAD OF triggers on views

```sql
CREATE OR REPLACE TRIGGER emp_dept_v_iou
  INSTEAD OF UPDATE ON emp_dept_v
  FOR EACH ROW
BEGIN
  UPDATE emp SET last_name = :NEW.last_name, salary = :NEW.salary WHERE emp_id = :OLD.emp_id;
END;
/
```

## Rules and pitfalls

- A row trigger that queries its own table gives `ORA-04091: table is mutating`. Use a compound trigger, or move the check into the application or a statement-level trigger.
- Changes made by a `BEFORE` row trigger (`:NEW.x := …`) are not seen by Forms until it re-queries, unless the block's `DML Returning Value` is Yes (Forms then reads back the returned columns).
- Errors: `RAISE_APPLICATION_ERROR(-20000..-20999, 'message')`; Forms shows it as `FRM-40508/40509` with the `ORA-20xxx` text available through `DBMS_ERROR_TEXT` in `ON-ERROR`.
- Triggers never `COMMIT` (except autonomous transactions, used only for logging).
