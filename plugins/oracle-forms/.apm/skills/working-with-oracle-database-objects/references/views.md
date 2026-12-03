# Views

## Contents

- [Create](#create)
- [Updatable views and INSTEAD OF triggers](#updatable-views-and-instead-of-triggers)
- [Privileges](#privileges)
- [Inspect](#inspect)

## Create

```sql
CREATE OR REPLACE VIEW emp_dept_v AS
  SELECT e.emp_id, e.last_name, e.salary, d.dept_name
  FROM   emp e JOIN dept d ON d.dept_id = e.dept_id;

CREATE OR REPLACE VIEW high_paid_v AS
  SELECT emp_id, last_name, salary FROM emp WHERE salary > 5000
  -- inserts/updates must stay visible
  WITH CHECK OPTION CONSTRAINT high_paid_v_ck;

CREATE OR REPLACE VIEW dept_ro_v AS SELECT * FROM dept WITH READ ONLY;
```

`CREATE OR REPLACE` keeps existing grants. A view stores its query, not data; a materialized view stores data and needs `CREATE MATERIALIZED VIEW`.

## Updatable views and INSTEAD OF triggers

A join view is updatable only for the **key-preserved** table (the one whose primary key stays unique in the view). Check with `USER_UPDATABLE_COLUMNS`:

```sql
SELECT column_name, updatable, insertable, deletable FROM user_updatable_columns WHERE table_name = 'EMP_DEPT_V';
```

For anything else write an `INSTEAD OF` trigger ([triggers.md](triggers.md)). A Forms block based on a view needs a key it can lock: set the block's `Key Mode` to `Updateable` or `Non-Updateable` with a primary-key item, because a view has no `ROWID` (`FRM-40501`/`ORA-01446` otherwise), or write `ON-LOCK`/`ON-UPDATE` triggers.

## Privileges

The view owner needs privileges on the base tables **granted directly**, not through a role (`ORA-01031` at create time otherwise). To let others use the view, the owner needs those grants `WITH GRANT OPTION`.

## Inspect

`inspect_db_objects.py source <VIEW>` prints the query; `describe <VIEW>` the columns. `ALL_VIEWS.TEXT` is a `LONG`: select it on its own, never inside an expression (`ORA-00932`); `TEXT_VC` holds the first 4000 characters as `VARCHAR2`.
