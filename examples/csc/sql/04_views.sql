-- CSC example app: read views. Run as an administrator, after 03_packages (the views call CSC_ACCESS).
ALTER SESSION SET CURRENT_SCHEMA = csc_owner;

-- Everything the search and case screens show; VPD on CSC_CASE limits rows to the caller's office.
CREATE OR REPLACE VIEW csc_case_v AS
SELECT c.case_id, c.office_id, o.office_name, c.title, c.description, c.location, c.status,
       c.category_code, cat.label AS category_label, c.priority, c.priority_reason, c.assignee,
       (SELECT MAX(ua.display_name) FROM csc_user_access ua WHERE ua.db_username = c.assignee) AS assignee_name,
       c.work_summary, c.resolution_code, c.resolution_text, c.resolution_submitted_by, c.return_reason,
       c.review_comment, c.closed_by, c.closed_at, c.created_by, c.created_at, c.updated_by, c.updated_at,
       c.version_no,
       (SELECT COUNT(*) FROM csc_note n WHERE n.case_id = c.case_id) AS note_count
  FROM csc_case c
  JOIN csc_office o ON o.office_id = c.office_id
  LEFT JOIN csc_category cat ON cat.category_code = c.category_code
WITH READ ONLY;

-- Assignee list: active officers in the caller's own office (CSC-BR-009 shown in the UI; CSC_API enforces it).
CREATE OR REPLACE VIEW csc_officer_v AS
SELECT ua.db_username, ua.display_name
  FROM csc_user_access ua
 WHERE ua.role_code = 'OFFICER' AND ua.active_flag = 'Y' AND ua.office_id = csc_access.office_id
WITH READ ONLY;

CREATE OR REPLACE VIEW csc_active_category_v AS
SELECT category_code, label FROM csc_category WHERE active_flag = 'Y'
WITH READ ONLY;
