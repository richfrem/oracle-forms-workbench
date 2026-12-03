# Indexes

## Contents

- [Create](#create)
- [When an index helps](#when-an-index-helps)
- [Inspect and check use](#inspect-and-check-use)

## Create

```sql
-- B-tree, the default
CREATE INDEX emp_dept_ix ON emp (dept_id);
-- function-based and unique
CREATE UNIQUE INDEX emp_email_ux ON emp (LOWER(email));
-- composite: leading column matters
CREATE INDEX emp_name_ix ON emp (last_name, emp_id);
-- after it becomes UNUSABLE
ALTER INDEX emp_dept_ix REBUILD;
DROP INDEX emp_name_ix;
```

Primary-key and unique constraints create their own indexes (named after the constraint, or `SYS_C00nnnn`). Bitmap indexes suit low-cardinality columns in read-mostly tables; avoid them on tables Forms users update (they lock many rows).

## When an index helps

- Foreign-key columns (master-detail blocks query the detail by them, and deleting a master locks the child table without one).
- Columns in a block's `WHERE Clause`, `ORDER BY Clause`, and the columns users query on in Enter Query mode. A leading `%` (`LIKE '%SMITH'`) cannot use a normal index.
- A function in the predicate (`UPPER(last_name) = :x`) needs a matching function-based index.
- Not worth it on tiny tables, or columns where most rows share one value.

## Inspect and check use

```sql
SELECT index_name, index_type, uniqueness, status FROM user_indexes WHERE table_name = 'EMP';
SELECT index_name, column_name, column_position FROM user_ind_columns WHERE table_name = 'EMP' ORDER BY 1, 3;
EXPLAIN PLAN FOR SELECT * FROM emp WHERE dept_id = 10;
SELECT * FROM TABLE(DBMS_XPLAN.DISPLAY);
```

`inspect_db_objects.py describe <TABLE>` lists indexes with their columns. `status = 'UNUSABLE'` (after some table moves) makes DML fail with `ORA-01502`: rebuild it.
