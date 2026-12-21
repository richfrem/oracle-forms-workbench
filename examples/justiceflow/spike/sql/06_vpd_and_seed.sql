-- JusticeFlow Wave 2 spike: deterministic seed data and VPD policy attachment.
-- Run as DB_USER (admin). VPD policy is attached AFTER seeding.

-- Principals
INSERT INTO jf_sec.jf_app_principal (principal_id, db_username, display_name, region_code, active_flag)
VALUES (101, 'JF_N_CROWN_A', 'North Crown A', 'NORTH', 'Y');

INSERT INTO jf_sec.jf_app_principal (principal_id, db_username, display_name, region_code, active_flag)
VALUES (102, 'JF_N_CROWN_B', 'North Crown B', 'NORTH', 'Y');

INSERT INTO jf_sec.jf_app_principal (principal_id, db_username, display_name, region_code, active_flag)
VALUES (201, 'JF_C_CROWN_A', 'Coast Crown A', 'COAST', 'Y');

INSERT INTO jf_sec.jf_app_principal (principal_id, db_username, display_name, region_code, active_flag)
VALUES (110, 'JF_N_CROWN_SUP', 'North Crown Supervisor', 'NORTH', 'Y');

-- Memberships
INSERT INTO jf_sec.jf_membership (membership_id, principal_id, role_code, region_code, active_flag)
VALUES (1, 101, 'JFR_COUNSEL', 'NORTH', 'Y');

INSERT INTO jf_sec.jf_membership (membership_id, principal_id, role_code, region_code, active_flag)
VALUES (2, 102, 'JFR_COUNSEL', 'NORTH', 'Y');

INSERT INTO jf_sec.jf_membership (membership_id, principal_id, role_code, region_code, active_flag)
VALUES (3, 201, 'JFR_COUNSEL', 'COAST', 'Y');

INSERT INTO jf_sec.jf_membership (membership_id, principal_id, role_code, region_code, active_flag)
VALUES (4, 110, 'JFR_CROWN_SUP', 'NORTH', 'Y');

-- Cases
INSERT INTO jf_data.jf_spike_case (
  case_id, case_ref, title, region_code, status_code, version_no, stages_str, states_str, updated_by
) VALUES (
  1001, 'JF-SPIKE-N1', 'North Assessment File N1', 'NORTH', 'ACTIVE', 1,
  'Intake|Assessment|Charge|Hearing|Closed', 'D|A|P|P|P', 'SEED'
);

INSERT INTO jf_data.jf_spike_case (
  case_id, case_ref, title, region_code, status_code, version_no, stages_str, states_str, updated_by
) VALUES (
  2001, 'JF-SPIKE-C1', 'Coast Assessment File C1', 'COAST', 'ACTIVE', 1,
  'Intake|Assessment|Charge|Hearing|Closed', 'D|A|P|P|P', 'SEED'
);

-- Case assignments (JF_N_CROWN_B intentionally has ZERO assigned cases)
INSERT INTO jf_sec.jf_case_assignment (assignment_id, case_id, principal_id, active_flag, assigned_by)
VALUES (1, 1001, 101, 'Y', 'SEED');

INSERT INTO jf_sec.jf_case_assignment (assignment_id, case_id, principal_id, active_flag, assigned_by)
VALUES (2, 2001, 201, 'Y', 'SEED');

-- Seed timeline events
INSERT INTO jf_data.jf_spike_timeline (event_id, case_id, actor_display, category_code, summary_text)
VALUES (1, 1001, 'System Seed', 'INTAKE', 'North spike case initialized');

INSERT INTO jf_data.jf_spike_timeline (event_id, case_id, actor_display, category_code, summary_text)
VALUES (2, 1001, 'North Crown A', 'REVIEW', 'Initial file review started');

INSERT INTO jf_data.jf_spike_timeline (event_id, case_id, actor_display, category_code, summary_text)
VALUES (3, 2001, 'System Seed', 'INTAKE', 'Coast spike case initialized');

COMMIT;

-- Attach VPD policy to JF_DATA.JF_SPIKE_CASE (JF-SEC-003).
BEGIN
  DBMS_RLS.ADD_POLICY(
    object_schema   => 'JF_DATA',
    object_name     => 'JF_SPIKE_CASE',
    policy_name     => 'JF_SPIKE_CASE_VPD',
    function_schema => 'JF_SEC',
    policy_function => 'JF_VPD.CASE_PREDICATE',
    statement_types => 'SELECT,INSERT,UPDATE,DELETE',
    update_check    => TRUE
  );
END;
/
