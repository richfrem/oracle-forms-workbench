-- CSC example app: fictional cases, one Alder case at each status plus a returned one, a self-review trap
-- and a Cedar case. Run as an administrator after the CSV loads and before VPD (an unmapped administrator
-- sees and inserts nothing once VPD is on). Tests create their own cases; they never change these.
ALTER SESSION SET CURRENT_SCHEMA = csc_owner;

INSERT INTO csc_case (case_id, office_id, title, description, location, status, created_by, updated_by)
VALUES (1001, 10, 'Projector flickers in room 2B', 'The ceiling projector flickers after ten minutes.', NULL,
        'DRAFT', 'CSC_INTAKE_A', 'CSC_INTAKE_A');
INSERT INTO csc_case (case_id, office_id, title, description, location, status, created_by, updated_by, version_no)
VALUES (1002, 10, 'Exit sign missing on level 3', 'The exit sign by the east stairs has fallen down.',
        'Level 3, east stairs', 'TRIAGE', 'CSC_INTAKE_A', 'CSC_INTAKE_A', 2);
INSERT INTO csc_case (case_id, office_id, title, description, location, status, category_code, priority, assignee,
                      created_by, updated_by, version_no)
VALUES (1003, 10, 'Access card stops working', 'A new staff card does not open the side door.', 'Side door',
        'ASSIGNED', 'ACCESS', 'MEDIUM', 'CSC_OFFICER_A', 'CSC_INTAKE_B', 'CSC_COORD_A', 3);
INSERT INTO csc_case (case_id, office_id, title, description, location, status, category_code, priority,
                      priority_reason, assignee, work_summary, created_by, updated_by, version_no)
VALUES (1004, 10, 'Meeting room door will not latch', 'The door to room 1A swings open.', 'Room 1A',
        'IN_PROGRESS', 'FACILITY', 'HIGH', 'Room holds confidential interviews', 'CSC_OFFICER_A',
        'Checked the strike plate; part ordered.', 'CSC_INTAKE_A', 'CSC_OFFICER_A', 4);
INSERT INTO csc_case (case_id, office_id, title, description, location, status, category_code, priority, assignee,
                      work_summary, resolution_code, resolution_text, resolution_submitted_by, created_by,
                      updated_by, version_no)
VALUES (1005, 10, 'Wayfinding sign points the wrong way', 'The lobby sign sends visitors to the loading bay.',
        'Main lobby', 'REVIEW', 'SIGNAGE', 'LOW', 'CSC_OFFICER_A', 'Turned the sign around and fixed it.',
        'FIXED', 'Sign now points to reception.', 'CSC_OFFICER_A', 'CSC_INTAKE_B', 'CSC_OFFICER_A', 5);
INSERT INTO csc_case (case_id, office_id, title, description, location, status, category_code, priority, assignee,
                      work_summary, resolution_code, resolution_text, resolution_submitted_by, review_comment,
                      closed_by, closed_at, created_by, updated_by, version_no)
VALUES (1006, 10, 'Monitor arm loose at desk 14', 'The monitor arm drops when touched.', 'Desk 14',
        'CLOSED', 'IT', 'LOW', 'CSC_OFFICER_B', 'Tightened the clamp.', 'FIXED', 'Arm holds its position.',
        'CSC_OFFICER_B', 'Checked with the desk owner.', 'CSC_SUP_A', SYSTIMESTAMP, 'CSC_INTAKE_A', 'CSC_SUP_A', 6);
INSERT INTO csc_case (case_id, office_id, title, description, location, status, category_code, priority, assignee,
                      work_summary, resolution_code, resolution_text, return_reason, created_by, updated_by, version_no)
VALUES (1007, 10, 'Room booking panel blank', 'The panel outside room 2A shows nothing.', 'Room 2A',
        'IN_PROGRESS', 'FACILITY', 'MEDIUM', 'CSC_OFFICER_B', 'Restarted the panel.', 'WORKAROUND',
        'Panel works after a restart.', 'A restart is not a fix; find out why it goes blank.', 'CSC_INTAKE_A',
        'CSC_SUP_A', 7);
INSERT INTO csc_case (case_id, office_id, title, description, location, status, category_code, priority, assignee,
                      work_summary, resolution_code, resolution_text, resolution_submitted_by, created_by,
                      updated_by, version_no)
VALUES (1008, 10, 'Key cabinet code unknown', 'Nobody knows the key cabinet code.', 'Reception',
        'REVIEW', 'ACCESS', 'MEDIUM', 'CSC_DUAL_A', 'Reset the code with the vendor.', 'REFERRED',
        'Vendor reset it; new code with reception lead.', 'CSC_DUAL_A', 'CSC_INTAKE_B', 'CSC_DUAL_A', 5);
INSERT INTO csc_case (case_id, office_id, title, description, location, status, created_by, updated_by, version_no)
VALUES (2001, 20, 'Parking sign faded', 'The visitor parking sign cannot be read.', 'Visitor parking',
        'TRIAGE', 'CSC_INTAKE_C', 'CSC_INTAKE_C', 2);

-- History matching each case's path (versions are illustrative for the seeded rows).
INSERT INTO csc_case_event (event_id, case_id, office_id, event_type, from_status, to_status, actor, case_version)
SELECT ROWNUM, case_id, office_id, 'CREATED', NULL, 'DRAFT', created_by, 1 FROM csc_case;
INSERT INTO csc_case_event (event_id, case_id, office_id, event_type, from_status, to_status, actor, case_version)
SELECT 100 + ROWNUM, case_id, office_id, 'SUBMITTED', 'DRAFT', 'TRIAGE', created_by, 2 FROM csc_case WHERE status <> 'DRAFT';
INSERT INTO csc_case_event (event_id, case_id, office_id, event_type, from_status, to_status, actor, case_version,
                            change_summary)
SELECT 200 + ROWNUM, case_id, office_id, 'ASSIGNED', 'TRIAGE', 'ASSIGNED', 'CSC_COORD_A', 3,
       'Assigned to ' || assignee || ', ' || priority
  FROM csc_case WHERE assignee IS NOT NULL;
INSERT INTO csc_case_event (event_id, case_id, office_id, event_type, from_status, to_status, actor, case_version)
SELECT 300 + ROWNUM, case_id, office_id, 'WORK_STARTED', 'ASSIGNED', 'IN_PROGRESS', assignee, 4
  FROM csc_case WHERE status IN ('IN_PROGRESS', 'REVIEW', 'CLOSED');
INSERT INTO csc_case_event (event_id, case_id, office_id, event_type, from_status, to_status, actor, case_version)
SELECT 400 + ROWNUM, case_id, office_id, 'RESOLUTION_SUBMITTED', 'IN_PROGRESS', 'REVIEW', assignee, 5
  FROM csc_case WHERE status IN ('REVIEW', 'CLOSED') OR return_reason IS NOT NULL;
INSERT INTO csc_case_event (event_id, case_id, office_id, event_type, from_status, to_status, actor, case_version, reason)
VALUES (501, 1006, 10, 'CLOSED', 'REVIEW', 'CLOSED', 'CSC_SUP_A', 6, 'Checked with the desk owner.');
INSERT INTO csc_case_event (event_id, case_id, office_id, event_type, from_status, to_status, actor, case_version, reason)
VALUES (502, 1007, 10, 'RETURNED', 'REVIEW', 'IN_PROGRESS', 'CSC_SUP_A', 6,
        'A restart is not a fix; find out why it goes blank.');

INSERT INTO csc_note (note_id, case_id, office_id, author, note_text)
VALUES (1, 1004, 10, 'CSC_OFFICER_A', 'Facilities say the part arrives Thursday.');
INSERT INTO csc_note (note_id, case_id, office_id, author, note_text)
VALUES (2, 1007, 10, 'CSC_OFFICER_B', 'Panel went blank again after the power test.');
COMMIT;
