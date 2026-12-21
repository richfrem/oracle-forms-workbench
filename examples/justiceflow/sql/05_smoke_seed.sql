-- JusticeFlow Wave 3 Foundation: Deterministic smoke seed (pure ASCII, synthetic data only).
-- Run as DB_USER (admin) BEFORE 06_enable_vpd.sql so initial seed inserts cleanly.
-- All curated IDs use 1..9999 so identity columns (START WITH 10000) never collide.

-- =========================================================================
-- 1. Roles (13) & Runtime Principals (22) + Memberships
-- =========================================================================

BEGIN
  INSERT INTO jf_sec.jf_app_role (role_code, role_name, db_role_name) VALUES ('JFR_POLICE',           'Police Officer',               'JFR_POLICE');
  INSERT INTO jf_sec.jf_app_role (role_code, role_name, db_role_name) VALUES ('JFR_POLICE_SUP',       'Police Supervisor',            'JFR_POLICE_SUP');
  INSERT INTO jf_sec.jf_app_role (role_code, role_name, db_role_name) VALUES ('JFR_INTAKE',           'Crown Intake Clerk',           'JFR_INTAKE');
  INSERT INTO jf_sec.jf_app_role (role_code, role_name, db_role_name) VALUES ('JFR_COUNSEL',          'Crown Counsel',                'JFR_COUNSEL');
  INSERT INTO jf_sec.jf_app_role (role_code, role_name, db_role_name) VALUES ('JFR_CROWN_SUP',        'Crown Supervisor',             'JFR_CROWN_SUP');
  INSERT INTO jf_sec.jf_app_role (role_code, role_name, db_role_name) VALUES ('JFR_REGISTRY',         'Court Registry Clerk',         'JFR_REGISTRY');
  INSERT INTO jf_sec.jf_app_role (role_code, role_name, db_role_name) VALUES ('JFR_SCHED',            'Court Scheduler',              'JFR_SCHED');
  INSERT INTO jf_sec.jf_app_role (role_code, role_name, db_role_name) VALUES ('JFR_COURT_CLERK',      'Court Clerk',                  'JFR_COURT_CLERK');
  INSERT INTO jf_sec.jf_app_role (role_code, role_name, db_role_name) VALUES ('JFR_RECORDS',          'Records Officer',              'JFR_RECORDS');
  INSERT INTO jf_sec.jf_app_role (role_code, role_name, db_role_name) VALUES ('JFR_RECORDS_APPROVER', 'Records Release Approver',     'JFR_RECORDS_APPROVER');
  INSERT INTO jf_sec.jf_app_role (role_code, role_name, db_role_name) VALUES ('JFR_AUDIT',            'Scoped Auditor',               'JFR_AUDIT');
  INSERT INTO jf_sec.jf_app_role (role_code, role_name, db_role_name) VALUES ('JFR_ACCESS_ADMIN',     'Access Administrator',         'JFR_ACCESS_ADMIN');
  INSERT INTO jf_sec.jf_app_role (role_code, role_name, db_role_name) VALUES ('JFR_REPORT_WORKER',    'Report Worker Service',        'JFR_REPORT_WORKER');

  -- 22 runtime principals (matching persona-manifest.json 1-for-1).
  INSERT INTO jf_sec.jf_app_principal (principal_id, db_username, display_name) VALUES (1,  'JF_N_POL_A',          'SYNTHETIC DEMO North Police Officer A');
  INSERT INTO jf_sec.jf_app_principal (principal_id, db_username, display_name) VALUES (2,  'JF_N_POL_B',          'SYNTHETIC DEMO North Police Officer B');
  INSERT INTO jf_sec.jf_app_principal (principal_id, db_username, display_name) VALUES (3,  'JF_N_POL_SUP',        'SYNTHETIC DEMO North Police Supervisor');
  INSERT INTO jf_sec.jf_app_principal (principal_id, db_username, display_name) VALUES (4,  'JF_C_POL_A',          'SYNTHETIC DEMO Coast Police Officer A');
  INSERT INTO jf_sec.jf_app_principal (principal_id, db_username, display_name) VALUES (5,  'JF_N_INTAKE',         'SYNTHETIC DEMO North Crown Intake');
  INSERT INTO jf_sec.jf_app_principal (principal_id, db_username, display_name) VALUES (6,  'JF_C_INTAKE',         'SYNTHETIC DEMO Coast Crown Intake');
  INSERT INTO jf_sec.jf_app_principal (principal_id, db_username, display_name) VALUES (7,  'JF_N_CROWN_A',        'SYNTHETIC DEMO North Crown Counsel A');
  INSERT INTO jf_sec.jf_app_principal (principal_id, db_username, display_name) VALUES (8,  'JF_N_CROWN_B',        'SYNTHETIC DEMO North Crown Counsel B');
  INSERT INTO jf_sec.jf_app_principal (principal_id, db_username, display_name) VALUES (9,  'JF_C_CROWN_A',        'SYNTHETIC DEMO Coast Crown Counsel A');
  INSERT INTO jf_sec.jf_app_principal (principal_id, db_username, display_name) VALUES (10, 'JF_N_CROWN_SUP',      'SYNTHETIC DEMO North Crown Supervisor');
  INSERT INTO jf_sec.jf_app_principal (principal_id, db_username, display_name) VALUES (11, 'JF_N_SEALED_COUNSEL', 'SYNTHETIC DEMO North Sealed Counsel');
  INSERT INTO jf_sec.jf_app_principal (principal_id, db_username, display_name) VALUES (12, 'JF_N_REGISTRY',       'SYNTHETIC DEMO Northridge Registry Clerk');
  INSERT INTO jf_sec.jf_app_principal (principal_id, db_username, display_name) VALUES (13, 'JF_C_REGISTRY',       'SYNTHETIC DEMO Harbourview Registry Clerk');
  INSERT INTO jf_sec.jf_app_principal (principal_id, db_username, display_name) VALUES (14, 'JF_N_SCHED_A',        'SYNTHETIC DEMO Northridge Scheduler A');
  INSERT INTO jf_sec.jf_app_principal (principal_id, db_username, display_name) VALUES (15, 'JF_N_SCHED_B',        'SYNTHETIC DEMO Northridge Scheduler B');
  INSERT INTO jf_sec.jf_app_principal (principal_id, db_username, display_name) VALUES (16, 'JF_C_SCHED_A',        'SYNTHETIC DEMO Harbourview Scheduler A');
  INSERT INTO jf_sec.jf_app_principal (principal_id, db_username, display_name) VALUES (17, 'JF_N_COURT_CLERK',    'SYNTHETIC DEMO Northridge Court Clerk');
  INSERT INTO jf_sec.jf_app_principal (principal_id, db_username, display_name) VALUES (18, 'JF_N_RECORDS',        'SYNTHETIC DEMO North Records Officer');
  INSERT INTO jf_sec.jf_app_principal (principal_id, db_username, display_name) VALUES (19, 'JF_N_RECORDS_SUP',    'SYNTHETIC DEMO North Records Approver');
  INSERT INTO jf_sec.jf_app_principal (principal_id, db_username, display_name) VALUES (20, 'JF_N_AUDITOR',        'SYNTHETIC DEMO North Auditor');
  INSERT INTO jf_sec.jf_app_principal (principal_id, db_username, display_name) VALUES (21, 'JF_N_ACCESS_ADMIN_A', 'SYNTHETIC DEMO North Access Admin A');
  INSERT INTO jf_sec.jf_app_principal (principal_id, db_username, display_name) VALUES (22, 'JF_N_ACCESS_ADMIN_B', 'SYNTHETIC DEMO North Access Admin B');

  -- Memberships (effective_from in the past so active immediately).
  INSERT INTO jf_sec.jf_membership (membership_id, principal_id, role_code, region_code, org_unit_code, location_code, effective_from) VALUES (1,  1,  'JFR_POLICE',           'NORTH', 'N_POL_DET_A',         NULL,               TIMESTAMP '2026-01-01 00:00:00');
  INSERT INTO jf_sec.jf_membership (membership_id, principal_id, role_code, region_code, org_unit_code, location_code, effective_from) VALUES (2,  2,  'JFR_POLICE',           'NORTH', 'N_POL_DET_B',         NULL,               TIMESTAMP '2026-01-01 00:00:00');
  INSERT INTO jf_sec.jf_membership (membership_id, principal_id, role_code, region_code, org_unit_code, location_code, effective_from) VALUES (3,  3,  'JFR_POLICE_SUP',       'NORTH', 'N_POL_DET_A',         NULL,               TIMESTAMP '2026-01-01 00:00:00');
  INSERT INTO jf_sec.jf_membership (membership_id, principal_id, role_code, region_code, org_unit_code, location_code, effective_from) VALUES (4,  4,  'JFR_POLICE',           'COAST', 'C_POL_DET_A',         NULL,               TIMESTAMP '2026-01-01 00:00:00');
  INSERT INTO jf_sec.jf_membership (membership_id, principal_id, role_code, region_code, org_unit_code, location_code, effective_from) VALUES (5,  5,  'JFR_INTAKE',           'NORTH', 'N_CROWN_OFFICE',      NULL,               TIMESTAMP '2026-01-01 00:00:00');
  INSERT INTO jf_sec.jf_membership (membership_id, principal_id, role_code, region_code, org_unit_code, location_code, effective_from) VALUES (6,  6,  'JFR_INTAKE',           'COAST', 'C_CROWN_OFFICE',      NULL,               TIMESTAMP '2026-01-01 00:00:00');
  INSERT INTO jf_sec.jf_membership (membership_id, principal_id, role_code, region_code, org_unit_code, location_code, effective_from) VALUES (7,  7,  'JFR_COUNSEL',          'NORTH', 'N_CROWN_OFFICE',      NULL,               TIMESTAMP '2026-01-01 00:00:00');
  INSERT INTO jf_sec.jf_membership (membership_id, principal_id, role_code, region_code, org_unit_code, location_code, effective_from) VALUES (8,  8,  'JFR_COUNSEL',          'NORTH', 'N_CROWN_OFFICE',      NULL,               TIMESTAMP '2026-01-01 00:00:00');
  INSERT INTO jf_sec.jf_membership (membership_id, principal_id, role_code, region_code, org_unit_code, location_code, effective_from) VALUES (9,  9,  'JFR_COUNSEL',          'COAST', 'C_CROWN_OFFICE',      NULL,               TIMESTAMP '2026-01-01 00:00:00');
  INSERT INTO jf_sec.jf_membership (membership_id, principal_id, role_code, region_code, org_unit_code, location_code, effective_from) VALUES (10, 10, 'JFR_CROWN_SUP',        'NORTH', 'N_CROWN_SUP_UNIT',    NULL,               TIMESTAMP '2026-01-01 00:00:00');
  INSERT INTO jf_sec.jf_membership (membership_id, principal_id, role_code, region_code, org_unit_code, location_code, effective_from) VALUES (11, 11, 'JFR_COUNSEL',          'NORTH', 'N_CROWN_OFFICE',      NULL,               TIMESTAMP '2026-01-01 00:00:00');
  INSERT INTO jf_sec.jf_membership (membership_id, principal_id, role_code, region_code, org_unit_code, location_code, effective_from) VALUES (12, 12, 'JFR_REGISTRY',         'NORTH', 'N_REGISTRY_UNIT',     'N_CRT_NORTHRIDGE', TIMESTAMP '2026-01-01 00:00:00');
  INSERT INTO jf_sec.jf_membership (membership_id, principal_id, role_code, region_code, org_unit_code, location_code, effective_from) VALUES (13, 13, 'JFR_REGISTRY',         'COAST', 'C_REGISTRY_UNIT',     'C_CRT_HARBOUR',    TIMESTAMP '2026-01-01 00:00:00');
  INSERT INTO jf_sec.jf_membership (membership_id, principal_id, role_code, region_code, org_unit_code, location_code, effective_from) VALUES (14, 14, 'JFR_SCHED',            'NORTH', 'N_COURT_ADMIN',       'N_CRT_NORTHRIDGE', TIMESTAMP '2026-01-01 00:00:00');
  INSERT INTO jf_sec.jf_membership (membership_id, principal_id, role_code, region_code, org_unit_code, location_code, effective_from) VALUES (15, 15, 'JFR_SCHED',            'NORTH', 'N_COURT_ADMIN',       'N_CRT_NORTHRIDGE', TIMESTAMP '2026-01-01 00:00:00');
  INSERT INTO jf_sec.jf_membership (membership_id, principal_id, role_code, region_code, org_unit_code, location_code, effective_from) VALUES (16, 16, 'JFR_SCHED',            'COAST', 'C_COURT_ADMIN',       'C_CRT_HARBOUR',    TIMESTAMP '2026-01-01 00:00:00');
  INSERT INTO jf_sec.jf_membership (membership_id, principal_id, role_code, region_code, org_unit_code, location_code, effective_from) VALUES (17, 17, 'JFR_COURT_CLERK',      'NORTH', 'N_COURT_ADMIN',       'N_CRT_NORTHRIDGE', TIMESTAMP '2026-01-01 00:00:00');
  INSERT INTO jf_sec.jf_membership (membership_id, principal_id, role_code, region_code, org_unit_code, location_code, effective_from) VALUES (18, 18, 'JFR_RECORDS',          'NORTH', 'N_RECORDS_UNIT',      NULL,               TIMESTAMP '2026-01-01 00:00:00');
  INSERT INTO jf_sec.jf_membership (membership_id, principal_id, role_code, region_code, org_unit_code, location_code, effective_from) VALUES (19, 19, 'JFR_RECORDS_APPROVER', 'NORTH', 'N_RECORDS_UNIT',      NULL,               TIMESTAMP '2026-01-01 00:00:00');
  INSERT INTO jf_sec.jf_membership (membership_id, principal_id, role_code, region_code, org_unit_code, location_code, effective_from) VALUES (20, 20, 'JFR_AUDIT',            'NORTH', 'N_AUDIT_OFFICE',      NULL,               TIMESTAMP '2026-01-01 00:00:00');
  INSERT INTO jf_sec.jf_membership (membership_id, principal_id, role_code, region_code, org_unit_code, location_code, effective_from) VALUES (21, 21, 'JFR_ACCESS_ADMIN',     'NORTH', 'N_ACCESS_ADMIN_UNIT', NULL,               TIMESTAMP '2026-01-01 00:00:00');
  INSERT INTO jf_sec.jf_membership (membership_id, principal_id, role_code, region_code, org_unit_code, location_code, effective_from) VALUES (22, 22, 'JFR_ACCESS_ADMIN',     'NORTH', 'N_ACCESS_ADMIN_UNIT', NULL,               TIMESTAMP '2026-01-01 00:00:00');
END;
/

-- =========================================================================
-- 2. Regions (3), Org Units (14, incl. 4 police detachments), Locations (5), Courtrooms (10), Resources (12)
-- =========================================================================

BEGIN
  INSERT INTO jf_data.jf_region (region_id, region_code, region_name) VALUES (1, 'NORTH',   'North District');
  INSERT INTO jf_data.jf_region (region_id, region_code, region_name) VALUES (2, 'CENTRAL', 'Central District');
  INSERT INTO jf_data.jf_region (region_id, region_code, region_name) VALUES (3, 'COAST',   'Coast District');

  -- 4 Police detachments (IDs 1..4)
  INSERT INTO jf_data.jf_org_unit (org_unit_id, region_id, unit_code, unit_name, unit_type) VALUES (1, 1, 'N_POL_DET_A',  'North Detachment A (Boreal)',      'POLICE_DETACHMENT');
  INSERT INTO jf_data.jf_org_unit (org_unit_id, region_id, unit_code, unit_name, unit_type) VALUES (2, 1, 'N_POL_DET_B',  'North Detachment B (Pinehurst)',   'POLICE_DETACHMENT');
  INSERT INTO jf_data.jf_org_unit (org_unit_id, region_id, unit_code, unit_name, unit_type) VALUES (3, 2, 'CT_POL_DET_A', 'Central Detachment A (Midland)',   'POLICE_DETACHMENT');
  INSERT INTO jf_data.jf_org_unit (org_unit_id, region_id, unit_code, unit_name, unit_type) VALUES (4, 3, 'C_POL_DET_A',  'Coast Detachment A (Harbourview)', 'POLICE_DETACHMENT');

  -- Supporting justice org units
  INSERT INTO jf_data.jf_org_unit (org_unit_id, region_id, unit_code, unit_name, unit_type) VALUES (5,  1, 'N_CROWN_OFFICE',      'North Crown Office',       'CROWN_OFFICE');
  INSERT INTO jf_data.jf_org_unit (org_unit_id, region_id, unit_code, unit_name, unit_type) VALUES (6,  3, 'C_CROWN_OFFICE',      'Coast Crown Office',       'CROWN_OFFICE');
  INSERT INTO jf_data.jf_org_unit (org_unit_id, region_id, unit_code, unit_name, unit_type) VALUES (7,  1, 'N_CROWN_SUP_UNIT',    'North Crown Supervisors',  'CROWN_SUP_UNIT');
  INSERT INTO jf_data.jf_org_unit (org_unit_id, region_id, unit_code, unit_name, unit_type) VALUES (8,  1, 'N_REGISTRY_UNIT',     'Northridge Registry Unit', 'REGISTRY_UNIT');
  INSERT INTO jf_data.jf_org_unit (org_unit_id, region_id, unit_code, unit_name, unit_type) VALUES (9,  3, 'C_REGISTRY_UNIT',     'Harbourview Registry Unit','REGISTRY_UNIT');
  INSERT INTO jf_data.jf_org_unit (org_unit_id, region_id, unit_code, unit_name, unit_type) VALUES (10, 1, 'N_COURT_ADMIN',       'Northridge Court Admin',   'COURT_ADMIN');
  INSERT INTO jf_data.jf_org_unit (org_unit_id, region_id, unit_code, unit_name, unit_type) VALUES (11, 3, 'C_COURT_ADMIN',       'Harbourview Court Admin',  'COURT_ADMIN');
  INSERT INTO jf_data.jf_org_unit (org_unit_id, region_id, unit_code, unit_name, unit_type) VALUES (12, 1, 'N_RECORDS_UNIT',      'North Records Unit',       'RECORDS_UNIT');
  INSERT INTO jf_data.jf_org_unit (org_unit_id, region_id, unit_code, unit_name, unit_type) VALUES (13, 1, 'N_AUDIT_OFFICE',      'North Audit Office',       'AUDIT_OFFICE');
  INSERT INTO jf_data.jf_org_unit (org_unit_id, region_id, unit_code, unit_name, unit_type) VALUES (14, 1, 'N_ACCESS_ADMIN_UNIT', 'North Access Admin Unit',  'ACCESS_ADMIN_UNIT');

  -- 5 Court locations
  INSERT INTO jf_data.jf_court_location (location_id, region_id, location_code, location_name, time_zone) VALUES (1, 1, 'N_CRT_NORTHRIDGE', 'Northridge Provincial Court', 'America/Vancouver');
  INSERT INTO jf_data.jf_court_location (location_id, region_id, location_code, location_name, time_zone) VALUES (2, 1, 'N_CRT_PINEHURST',  'Pinehurst Provincial Court',  'America/Vancouver');
  INSERT INTO jf_data.jf_court_location (location_id, region_id, location_code, location_name, time_zone) VALUES (3, 2, 'CT_CRT_MIDLAND',   'Midland Provincial Court',    'America/Vancouver');
  INSERT INTO jf_data.jf_court_location (location_id, region_id, location_code, location_name, time_zone) VALUES (4, 3, 'C_CRT_HARBOUR',    'Harbourview Provincial Court','America/Vancouver');
  INSERT INTO jf_data.jf_court_location (location_id, region_id, location_code, location_name, time_zone) VALUES (5, 3, 'C_CRT_WESTPORT',   'Westport Provincial Court',   'America/Vancouver');

  -- 10 Courtrooms (2 per court location)
  INSERT INTO jf_data.jf_courtroom (courtroom_id, location_id, room_code, room_name, capacity) VALUES (1,  1, 'NR-101', 'Northridge Room 101', 30);
  INSERT INTO jf_data.jf_courtroom (courtroom_id, location_id, room_code, room_name, capacity) VALUES (2,  1, 'NR-102', 'Northridge Room 102', 20);
  INSERT INTO jf_data.jf_courtroom (courtroom_id, location_id, room_code, room_name, capacity) VALUES (3,  2, 'PH-101', 'Pinehurst Room 101',  25);
  INSERT INTO jf_data.jf_courtroom (courtroom_id, location_id, room_code, room_name, capacity) VALUES (4,  2, 'PH-102', 'Pinehurst Room 102',  18);
  INSERT INTO jf_data.jf_courtroom (courtroom_id, location_id, room_code, room_name, capacity) VALUES (5,  3, 'ML-101', 'Midland Room 101',    30);
  INSERT INTO jf_data.jf_courtroom (courtroom_id, location_id, room_code, room_name, capacity) VALUES (6,  3, 'ML-102', 'Midland Room 102',    20);
  INSERT INTO jf_data.jf_courtroom (courtroom_id, location_id, room_code, room_name, capacity) VALUES (7,  4, 'HV-101', 'Harbourview Room 101',35);
  INSERT INTO jf_data.jf_courtroom (courtroom_id, location_id, room_code, room_name, capacity) VALUES (8,  4, 'HV-102', 'Harbourview Room 102',22);
  INSERT INTO jf_data.jf_courtroom (courtroom_id, location_id, room_code, room_name, capacity) VALUES (9,  5, 'WP-101', 'Westport Room 101',   20);
  INSERT INTO jf_data.jf_courtroom (courtroom_id, location_id, room_code, room_name, capacity) VALUES (10, 5, 'WP-102', 'Westport Room 102',   16);

  -- 12 Scheduling resources (10 courtrooms + 1 judge slot + 1 video link)
  INSERT INTO jf_data.jf_resource (resource_id, location_id, resource_type, resource_code, display_name, courtroom_id) VALUES (1,  1, 'COURTROOM',  'RES-NR-101',   'Northridge Room 101',      1);
  INSERT INTO jf_data.jf_resource (resource_id, location_id, resource_type, resource_code, display_name, courtroom_id) VALUES (2,  1, 'COURTROOM',  'RES-NR-102',   'Northridge Room 102',      2);
  INSERT INTO jf_data.jf_resource (resource_id, location_id, resource_type, resource_code, display_name, courtroom_id) VALUES (3,  2, 'COURTROOM',  'RES-PH-101',   'Pinehurst Room 101',       3);
  INSERT INTO jf_data.jf_resource (resource_id, location_id, resource_type, resource_code, display_name, courtroom_id) VALUES (4,  2, 'COURTROOM',  'RES-PH-102',   'Pinehurst Room 102',       4);
  INSERT INTO jf_data.jf_resource (resource_id, location_id, resource_type, resource_code, display_name, courtroom_id) VALUES (5,  3, 'COURTROOM',  'RES-ML-101',   'Midland Room 101',         5);
  INSERT INTO jf_data.jf_resource (resource_id, location_id, resource_type, resource_code, display_name, courtroom_id) VALUES (6,  3, 'COURTROOM',  'RES-ML-102',   'Midland Room 102',         6);
  INSERT INTO jf_data.jf_resource (resource_id, location_id, resource_type, resource_code, display_name, courtroom_id) VALUES (7,  4, 'COURTROOM',  'RES-HV-101',   'Harbourview Room 101',     7);
  INSERT INTO jf_data.jf_resource (resource_id, location_id, resource_type, resource_code, display_name, courtroom_id) VALUES (8,  4, 'COURTROOM',  'RES-HV-102',   'Harbourview Room 102',     8);
  INSERT INTO jf_data.jf_resource (resource_id, location_id, resource_type, resource_code, display_name, courtroom_id) VALUES (9,  5, 'COURTROOM',  'RES-WP-101',   'Westport Room 101',        9);
  INSERT INTO jf_data.jf_resource (resource_id, location_id, resource_type, resource_code, display_name, courtroom_id) VALUES (10, 5, 'COURTROOM',  'RES-WP-102',   'Westport Room 102',        10);
  INSERT INTO jf_data.jf_resource (resource_id, location_id, resource_type, resource_code, display_name, courtroom_id) VALUES (11, 1, 'JUDGE_SLOT', 'RES-NR-JDG-1', 'Northridge Judicial Slot', NULL);
  INSERT INTO jf_data.jf_resource (resource_id, location_id, resource_type, resource_code, display_name, courtroom_id) VALUES (12, 1, 'VIDEO_LINK', 'RES-NR-VID-1', 'Northridge Video Bridge',  NULL);

  -- Availability windows and 2026 holidays
  INSERT INTO jf_data.jf_resource_availability (availability_id, resource_id, start_utc, end_utc, availability_type, reason_text)
    VALUES (1, 1, TIMESTAMP '2026-12-21 16:00:00', TIMESTAMP '2026-12-24 00:00:00', 'OPEN', 'SYNTHETIC DEMO Standard sitting window');
  INSERT INTO jf_data.jf_resource_availability (availability_id, resource_id, start_utc, end_utc, availability_type, reason_text)
    VALUES (2, 1, TIMESTAMP '2026-12-25 00:00:00', TIMESTAMP '2026-12-26 00:00:00', 'BLACKOUT', 'Statutory holiday');
  INSERT INTO jf_data.jf_holiday_calendar (holiday_id, location_id, holiday_date, holiday_name) VALUES (1, 1, DATE '2026-12-25', 'Christmas Day');
  INSERT INTO jf_data.jf_holiday_calendar (holiday_id, location_id, holiday_date, holiday_name) VALUES (2, 4, DATE '2026-12-25', 'Christmas Day');

  -- Reference lookups
  INSERT INTO jf_data.jf_config_lookup (domain_code, lookup_code, display_label, sort_order) VALUES ('DECISION_REASON', 'EVID_SUFF',   'Substantial likelihood of conviction', 10);
  INSERT INTO jf_data.jf_config_lookup (domain_code, lookup_code, display_label, sort_order) VALUES ('DECISION_REASON', 'EVID_INSUFF', 'Insufficient evidence',                20);
  INSERT INTO jf_data.jf_config_lookup (domain_code, lookup_code, display_label, sort_order) VALUES ('DECISION_REASON', 'PUB_INT_ALT', 'Public interest alternative measures', 30);
  INSERT INTO jf_data.jf_config_lookup (domain_code, lookup_code, display_label, sort_order) VALUES ('HEARING_TYPE',    'FIRST_APP',   'First Appearance',                     10);
  INSERT INTO jf_data.jf_config_lookup (domain_code, lookup_code, display_label, sort_order) VALUES ('HEARING_TYPE',    'ARRAIGN',     'Arraignment',                          20);
  INSERT INTO jf_data.jf_config_lookup (domain_code, lookup_code, display_label, sort_order) VALUES ('HEARING_TYPE',    'TRIAL',       'Trial Sitting',                        30);

  -- Retention policy version 1 (365-day synthetic dry-run policy)
  INSERT INTO jf_data.jf_retention_policy_version (policy_id, policy_code, version_no, retention_days, description)
    VALUES (1, 'STD-SYNTH-365', 1, 365, 'SYNTHETIC DEMO 365-day post-closure dry-run retention policy');
END;
/

-- =========================================================================
-- 3. Parties (20) + 20 Curated Fixtures (JF-DEMO-001 .. JF-DEMO-020)
--    >= 40 allegations, >= 30 document versions, hearings, holds, grants, outbox
-- =========================================================================

DECLARE
  v_corr       VARCHAR2(60);
  v_reg_id     NUMBER;
  v_unit_id    NUMBER;
  v_loc_id     NUMBER;
  v_tier       VARCHAR2(4);
  v_astat      VARCHAR2(30);
  v_pstat      VARCHAR2(30);
  v_rstat      VARCHAR2(30);
  v_ist        VARCHAR2(30);
  v_sha        VARCHAR2(64);
  v_blob       BLOB;
  v_alleg_seq  NUMBER := 0;
  v_doc_seq    NUMBER := 0;
  v_docv_seq   NUMBER := 0;
BEGIN
  v_blob := UTL_RAW.CAST_TO_RAW('%PDF-1.4 SYNTHETIC DEMO PLACEHOLDER DOCUMENT');

  FOR i IN 1..20 LOOP
    v_corr := 'JF-DEMO-' || LPAD(TO_CHAR(i), 3, '0');
    v_sha  := LPAD(TO_CHAR(i), 64, 'a');

    -- Fixture routing: #8 is COAST negative fixture; others default to NORTH.
    IF i = 8 THEN
      v_reg_id  := 3;
      v_unit_id := 4;
      v_loc_id  := 4;
    ELSE
      v_reg_id  := 1;
      v_unit_id := 1;
      v_loc_id  := 1;
    END IF;

    IF i IN (5, 19) THEN
      v_tier := 'P4';
    ELSIF i IN (3, 6, 14) THEN
      v_tier := 'P3';
    ELSE
      v_tier := 'P2';
    END IF;

    -- Per-fixture initial lifecycle states
    CASE i
      WHEN 1  THEN v_ist := 'INVESTIGATING'; v_rstat := 'ACKNOWLEDGED'; v_astat := 'FINALIZED';           v_pstat := 'ACTIVE_PROSECUTION';
      WHEN 2  THEN v_ist := 'REPORT_PREPARATION'; v_rstat := 'SUBMITTED'; v_astat := 'ASSIGNED';           v_pstat := 'OPEN';
      WHEN 3  THEN v_ist := 'INVESTIGATING'; v_rstat := 'ACKNOWLEDGED'; v_astat := 'FINALIZED';           v_pstat := 'PREPARATION';
      WHEN 4  THEN v_ist := 'FOLLOW_UP';     v_rstat := 'ACKNOWLEDGED'; v_astat := 'WAITING_INFORMATION'; v_pstat := 'OPEN';
      WHEN 5  THEN v_ist := 'INVESTIGATING'; v_rstat := 'ACKNOWLEDGED'; v_astat := 'REVIEW_REQUIRED';     v_pstat := 'OPEN';
      WHEN 6  THEN v_ist := 'INVESTIGATING'; v_rstat := 'ACKNOWLEDGED'; v_astat := 'REVISION_REQUIRED';   v_pstat := 'OPEN';
      WHEN 7  THEN v_ist := 'CLOSED';        v_rstat := 'ACKNOWLEDGED'; v_astat := 'FINALIZED';           v_pstat := 'CLOSED';
      WHEN 12 THEN v_ist := 'CLOSED';        v_rstat := 'ACKNOWLEDGED'; v_astat := 'FINALIZED';           v_pstat := 'CLOSED';
      ELSE         v_ist := 'INVESTIGATING'; v_rstat := 'ACKNOWLEDGED'; v_astat := 'ASSESSING';           v_pstat := 'OPEN';
    END CASE;

    -- Synthetic party and restricted contact
    INSERT INTO jf_data.jf_party (party_id, party_ref, display_name, sensitivity_tier)
      VALUES (i, 'PTY-DEMO-' || LPAD(TO_CHAR(i), 3, '0'), 'SYNTHETIC DEMO Party ' || LPAD(TO_CHAR(i), 3, '0'), v_tier);

    INSERT INTO jf_data.jf_party_contacts_restricted (party_id, region_id, correlation_id, contact_summary, address_synthetic, email_synthetic, sensitivity_tier)
      VALUES (i, v_reg_id, v_corr, 'SYNTHETIC DEMO Contact ' || i, i || '00 Example Ave, Testville', 'party' || i || '@example.invalid', CASE WHEN v_tier = 'P4' THEN 'P4' ELSE 'P3' END);

    INSERT INTO jf_data.jf_case_party (case_party_id, correlation_id, party_id, party_role_code, owner_context)
      VALUES (i, v_corr, i, 'ACCUSED', 'POLICE');

    -- Police investigation and report
    INSERT INTO jf_data.jf_police_investigation (investigation_id, correlation_id, region_id, org_unit_id, external_ref, title_summary, status, sensitivity_tier)
      VALUES (i, v_corr, v_reg_id, v_unit_id, 'INV-' || v_corr, 'SYNTHETIC DEMO Investigation ' || v_corr, v_ist, v_tier);

    INSERT INTO jf_data.jf_police_report (report_id, investigation_id, correlation_id, region_id, org_unit_id, agency_ref, current_version, status, sensitivity_tier)
      VALUES (i, i, v_corr, v_reg_id, v_unit_id, 'RCC-' || v_corr, CASE WHEN i = 2 THEN 2 ELSE 1 END, v_rstat, v_tier);

    INSERT INTO jf_data.jf_police_report_version (report_version_id, report_id, version_no, version_status, submitted_by, submitted_at, narrative_text, payload_checksum)
      VALUES (i, i, 1, CASE WHEN i = 2 THEN 'SUPERSEDED' ELSE v_rstat END, 1, TIMESTAMP '2026-12-10 10:00:00', 'SYNTHETIC DEMO RCC narrative v1 for ' || v_corr, v_sha);

    -- Crown prosecution case and intake
    INSERT INTO jf_data.jf_prosecution_case (case_id, correlation_id, origin_report_id, region_id, target_location_id, sensitivity_tier, assessment_status, prosecution_status)
      VALUES (i, v_corr, i, v_reg_id, v_loc_id, v_tier, v_astat, v_pstat);

    INSERT INTO jf_data.jf_crown_intake (intake_id, case_id, report_version_id, region_id, status, decided_by, decided_at)
      VALUES (i, i, i, v_reg_id, CASE WHEN i = 2 THEN 'TRIAGE' ELSE 'ROUTED' END, 5, TIMESTAMP '2026-12-11 09:00:00');

    -- Assessment version 1
    INSERT INTO jf_data.jf_assessment_version (assessment_version_id, case_id, version_no, status, restricted_notes, created_by)
      VALUES (i, i, 1, v_astat, 'SYNTHETIC DEMO internal assessment note for ' || v_corr, CASE WHEN i = 8 THEN 9 ELSE 7 END);

    UPDATE jf_data.jf_prosecution_case SET current_version_id = i WHERE case_id = i;

    -- Case team assignment (North counsel A on North cases; Coast counsel A on #8; Sealed counsel on #5)
    IF i = 8 THEN
      INSERT INTO jf_sec.jf_case_assignment (assignment_id, case_id, assignee_id, assigned_by, assignment_role)
        VALUES (i, i, 9, 10, 'PRIMARY_COUNSEL');
    ELSIF i = 5 THEN
      INSERT INTO jf_sec.jf_case_assignment (assignment_id, case_id, assignee_id, assigned_by, assignment_role)
        VALUES (i, i, 11, 10, 'PRIMARY_COUNSEL');
    ELSIF i != 9 THEN
      INSERT INTO jf_sec.jf_case_assignment (assignment_id, case_id, assignee_id, assigned_by, assignment_role)
        VALUES (i, i, 7, 10, 'PRIMARY_COUNSEL');
    END IF;

    -- At least 2 allegations per fixture = 40 base (+4 extra below = 44 total)
    FOR a IN 1..2 LOOP
      v_alleg_seq := v_alleg_seq + 1;
      INSERT INTO jf_data.jf_report_allegation (report_allegation_id, report_version_id, party_id, allegation_code, description_text)
        VALUES (v_alleg_seq, i, i, 'STAT-' || LPAD(TO_CHAR(a), 2, '0'), 'SYNTHETIC DEMO allegation ' || a || ' for ' || v_corr);

      INSERT INTO jf_data.jf_allegation (allegation_id, case_id, party_id, allegation_code, summary_text, latest_decision_status)
        VALUES (v_alleg_seq, i, i, 'STAT-' || LPAD(TO_CHAR(a), 2, '0'), 'SYNTHETIC DEMO allegation ' || a || ' for ' || v_corr,
          CASE WHEN i = 3 AND a = 2 THEN 'FINAL_DECLINE' WHEN i IN (1, 3, 12) THEN 'FINAL_APPROVE' ELSE 'PENDING' END);
    END LOOP;

    -- 1 document per fixture (+10 extra v2 versions below = 30+ document versions)
    v_doc_seq := v_doc_seq + 1;
    v_docv_seq := v_docv_seq + 1;
    INSERT INTO jf_data.jf_document (document_id, correlation_id, region_id, org_unit_id, owner_context, category, sensitivity_tier, active_version_no)
      VALUES (v_doc_seq, v_corr, v_reg_id, v_unit_id, CASE WHEN i = 5 THEN 'CROWN' ELSE 'POLICE' END, 'EVIDENCE_SUMMARY', v_tier, 1);

    INSERT INTO jf_data.jf_document_version (document_version_id, document_id, version_no, sanitized_name, mime_type, byte_size, content_sha256, content_blob, uploaded_by)
      VALUES (v_docv_seq, v_doc_seq, 1, 'demo_' || LPAD(TO_CHAR(i), 3, '0') || '_v1.pdf', 'application/pdf', DBMS_LOB.GETLENGTH(v_blob), v_sha, v_blob, 1);

    INSERT INTO jf_data.jf_report_doc_link (report_version_id, document_version_id, link_purpose)
      VALUES (i, v_docv_seq, 'EVIDENCE');

    -- Extra v2 document versions for first 12 fixtures -> 32 total document versions
    IF i <= 12 THEN
      v_docv_seq := v_docv_seq + 1;
      INSERT INTO jf_data.jf_document_version (document_version_id, document_id, version_no, sanitized_name, mime_type, byte_size, content_sha256, content_blob, uploaded_by)
        VALUES (v_docv_seq, v_doc_seq, 2, 'demo_' || LPAD(TO_CHAR(i), 3, '0') || '_v2.pdf', 'application/pdf', DBMS_LOB.GETLENGTH(v_blob), LPAD(TO_CHAR(i), 64, 'b'), v_blob, 1);
      UPDATE jf_data.jf_document SET active_version_no = 2 WHERE document_id = v_doc_seq;
    END IF;
  END LOOP;

  -- Extra v2 police report version for JF-DEMO-002 (missing info returned and resubmitted)
  INSERT INTO jf_data.jf_police_report_version (report_version_id, report_id, version_no, version_status, submitted_by, submitted_at, narrative_text, payload_checksum)
    VALUES (102, 2, 2, 'SUBMITTED', 1, TIMESTAMP '2026-12-12 14:00:00', 'SYNTHETIC DEMO RCC narrative v2 (corrected) for JF-DEMO-002', LPAD('2', 64, 'c'));

  -- 4 extra allegations on JF-DEMO-003 -> 44 total allegations
  FOR e IN 1..4 LOOP
    v_alleg_seq := v_alleg_seq + 1;
    INSERT INTO jf_data.jf_report_allegation (report_allegation_id, report_version_id, party_id, allegation_code, description_text)
      VALUES (v_alleg_seq, 3, 3, 'STAT-EX-' || e, 'SYNTHETIC DEMO extra allegation ' || e || ' for JF-DEMO-003');
    INSERT INTO jf_data.jf_allegation (allegation_id, case_id, party_id, allegation_code, summary_text, latest_decision_status)
      VALUES (v_alleg_seq, 3, 3, 'STAT-EX-' || e, 'SYNTHETIC DEMO extra allegation ' || e || ' for JF-DEMO-003',
        CASE WHEN MOD(e, 2) = 0 THEN 'FINAL_DECLINE' ELSE 'FINAL_APPROVE' END);
  END LOOP;

  -- JF-DEMO-001: supervisory review, charging release, receipt, court file, charge, hearing and booking
  INSERT INTO jf_data.jf_supervisory_review (supervisory_review_id, assessment_version_id, proposed_by_principal_id, reviewer_principal_id, review_outcome, review_comment)
    VALUES (1, 1, 7, 10, 'APPROVED', 'SYNTHETIC DEMO independent approval');

  INSERT INTO jf_data.jf_charging_release (release_id, case_id, release_version, assessment_version_id, supervisory_review_id, snapshot_hash, instrument_ref, instrument_confirmed_at, instrument_confirmed_by, status)
    VALUES (1, 1, 1, 1, 1, LPAD('1', 64, 'd'), 'INST-DEMO-001-V1', TIMESTAMP '2026-12-13 11:00:00', 10, 'RELEASED');

  INSERT INTO jf_data.jf_referral_allegation (referral_allegation_id, release_id, allegation_id, party_id, approved_charge_code, released_summary)
    VALUES (1, 1, 1, 1, 'STAT-01', 'SYNTHETIC DEMO released charge 1 for JF-DEMO-001');

  INSERT INTO jf_data.jf_registry_receipt (receipt_id, release_id, location_id, received_version, payload_checksum, status)
    VALUES (1, 1, 1, 1, LPAD('1', 64, 'd'), 'REGISTERED');

  INSERT INTO jf_data.jf_court_file (court_file_id, correlation_id, location_id, receipt_id, court_file_ref, current_release_version, status)
    VALUES (1, 'JF-DEMO-001', 1, 1, 'CF-NR-2026-0001', 1, 'ACTIVE');

  INSERT INTO jf_data.jf_court_case_charge (court_charge_id, court_file_id, referral_allegation_id, charge_code, status)
    VALUES (1, 1, 1, 'STAT-01', 'ACTIVE');

  INSERT INTO jf_data.jf_hearing (hearing_id, court_file_id, location_id, hearing_type, duration_minutes, status)
    VALUES (1, 1, 1, 'FIRST_APP', 30, 'SCHEDULED');

  INSERT INTO jf_data.jf_hearing_booking (booking_id, hearing_id, location_id, start_utc, end_utc, display_tz, booking_status)
    VALUES (1, 1, 1, TIMESTAMP '2026-12-21 17:00:00', TIMESTAMP '2026-12-21 17:30:00', 'America/Vancouver', 'ACTIVE');

  INSERT INTO jf_data.jf_booking_resource (booking_id, resource_id, location_id, participation_role)
    VALUES (1, 1, 1, 'COURTROOM');

  -- JF-DEMO-017: adjacent non-conflicting booking immediately after #1 (17:30 - 18:00 UTC)
  INSERT INTO jf_data.jf_hearing (hearing_id, court_file_id, location_id, predecessor_hearing_id, hearing_type, duration_minutes, status)
    VALUES (2, 1, 1, 1, 'ARRAIGN', 30, 'SCHEDULED');

  INSERT INTO jf_data.jf_hearing_booking (booking_id, hearing_id, location_id, start_utc, end_utc, display_tz, booking_status)
    VALUES (2, 2, 1, TIMESTAMP '2026-12-21 17:30:00', TIMESTAMP '2026-12-21 18:00:00', 'America/Vancouver', 'ACTIVE');

  INSERT INTO jf_data.jf_booking_resource (booking_id, resource_id, location_id, participation_role)
    VALUES (2, 1, 1, 'COURTROOM');

  -- JF-DEMO-004: open information request awaiting police supplement
  INSERT INTO jf_data.jf_information_request (request_id, correlation_id, report_version_id, prompt_text, status, due_at, requested_by)
    VALUES (1, 'JF-DEMO-004', 4, 'SYNTHETIC DEMO please clarify witness timeline', 'OPEN', TIMESTAMP '2026-12-28 17:00:00', 7);

  -- JF-DEMO-005: active time-limited P4 sealed grant to JF_N_SEALED_COUNSEL (approved by JF_N_CROWN_SUP)
  INSERT INTO jf_sec.jf_case_access_grant (grant_id, principal_id, correlation_id, scope_class, sensitivity_tier, approved_by, grant_reason, valid_until)
    VALUES (1, 11, 'JF-DEMO-005', 'SEALED_NEED_TO_KNOW', 'P4', 10, 'SYNTHETIC DEMO assigned sealed matter counsel', SYSTIMESTAMP + INTERVAL '30' DAY);

  -- JF-DEMO-019: expired P4 sealed grant (must be denied by policy)
  INSERT INTO jf_sec.jf_case_access_grant (grant_id, principal_id, correlation_id, scope_class, sensitivity_tier, approved_by, grant_reason, granted_at, valid_until)
    VALUES (2, 8, 'JF-DEMO-019', 'SEALED_NEED_TO_KNOW', 'P4', 10, 'SYNTHETIC DEMO expired sealed grant fixture', SYSTIMESTAMP - INTERVAL '40' DAY, SYSTIMESTAMP - INTERVAL '10' DAY);

  -- JF-DEMO-012: active record hold blocking retention approval
  INSERT INTO jf_data.jf_record_hold (hold_id, correlation_id, domain_entity_ref, hold_reason, status, requested_by_principal_id)
    VALUES (1, 'JF-DEMO-012', 'CASE:JF-DEMO-012', 'SYNTHETIC DEMO preservation hold active', 'HOLD_ACTIVE', 18);

  INSERT INTO jf_data.jf_retention_review (retention_review_id, correlation_id, policy_id, status, dry_run_flag, eligible_date, requested_by)
    VALUES (1, 'JF-DEMO-012', 1, 'NOT_ELIGIBLE', 'Y', DATE '2027-12-20', 18);

  -- JF-DEMO-020: pending role access request (dual-control approval demo)
  INSERT INTO jf_sec.jf_access_request (request_id, principal_id, role_code, target_scope, status, requested_by, reason_text)
    VALUES (1, 8, 'JFR_COUNSEL', 'REGION:NORTH', 'PENDING', 21, 'SYNTHETIC DEMO pending access request');

  -- Outbox + inbox sample event (13-field envelope)
  INSERT INTO jf_data.jf_outbox_event (
    event_id, event_type, schema_version, correlation_id, entity_id, entity_version,
    producer_context, recipient_context, authenticated_actor_id, created_at,
    idempotency_key, payload_hash, release_class
  ) VALUES (
    1, 'REFERRAL_RELEASED', '1.0', 'JF-DEMO-001', 1, 1,
    'CROWN', 'COURT_REGISTRY', 10, TIMESTAMP '2026-12-13 11:00:00',
    'IDEM-JF-DEMO-001-REL-V1', LPAD('1', 64, 'd'), 'RELEASED_SUBSET'
  );

  INSERT INTO jf_data.jf_inbox_receipt (receipt_event_id, event_id, recipient_context, status, processed_at)
    VALUES (1, 1, 'COURT_REGISTRY', 'PROCESSED', TIMESTAMP '2026-12-13 11:05:00');

  -- Seed initial audit/migration history
  INSERT INTO jf_sec.jf_migration_history (migration_id, description, checksum, applied_by)
    VALUES ('WAVE3-FOUNDATION-1.0', 'JusticeFlow Wave 3 database foundation and deterministic smoke seed', LPAD('3', 64, 'f'), USER);

  INSERT INTO jf_sec.jf_business_audit_event (audit_id, correlation_id, actor_principal_id, actor_username, operation_code, outcome_code, rule_id, safe_detail)
    VALUES (1, 'JF-DEMO-001', 10, 'JF_N_CROWN_SUP', 'SEED_INIT', 'INFO', 'JF-SEC-014', 'SYNTHETIC DEMO baseline audit record');

  INSERT INTO jf_sec.jf_access_audit_event (access_audit_id, actor_principal_id, actor_username, resource_type, resource_ref, action_code, outcome_code, rule_id, internal_code)
    VALUES (1, 10, 'JF_N_CROWN_SUP', 'SYSTEM', 'WAVE3', 'SEED_INIT', 'ALLOW', 'JF-SEC-001', 'BASELINE_SEED');

  INSERT INTO jf_sec.jf_workflow_event (wf_event_id, correlation_id, aggregate_name, entity_id, from_status, to_status, command_code, entity_version, actor_principal_id)
    VALUES (1, 'JF-DEMO-001', 'CHARGING_RELEASE', 1, 'APPROVED', 'RELEASED', 'confirm_instrument_and_release', 1, 10);

  INSERT INTO jf_sec.jf_role_change_event (role_event_id, principal_id, role_code, action_code, actor_principal_id, safe_detail)
    VALUES (1, 11, 'JFR_COUNSEL', 'GRANT', 21, 'SYNTHETIC DEMO baseline sealed counsel role');
END;
/

COMMIT;
