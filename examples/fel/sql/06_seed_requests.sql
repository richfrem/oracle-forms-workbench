-- FEL example app: fictional requests in every state, four per office. Run as an administrator,
-- after the CSV loads and before the VPD policies (an unmapped administrator sees and inserts nothing once VPD is on).
-- Dates are relative to today so the data never goes stale. The trigger sets the audit columns.
ALTER SESSION SET CURRENT_SCHEMA = fel_owner;

INSERT INTO fel_request (request_id, office_id, purpose, start_date, end_date, status, created_by)
VALUES (101, 10, 'Stream survey at the north creek', TRUNC(SYSDATE) + 7, TRUNC(SYSDATE) + 9, 'DRAFT', 'FEL_CLERK_A');
INSERT INTO fel_request (request_id, office_id, purpose, start_date, end_date, status, created_by)
VALUES (102, 10, 'Trail inspection, east loop', TRUNC(SYSDATE) + 3, TRUNC(SYSDATE) + 4, 'SUBMITTED', 'FEL_CLERK_A');
INSERT INTO fel_request (request_id, office_id, purpose, start_date, end_date, status, created_by,
                         decided_by, decided_at)
VALUES (103, 10, 'Culvert count after the spring melt', TRUNC(SYSDATE) + 1, TRUNC(SYSDATE) + 5, 'APPROVED',
        'FEL_CLERK_B', 'FEL_SUP_A', SYSTIMESTAMP);
INSERT INTO fel_request (request_id, office_id, purpose, start_date, end_date, status, created_by,
                         decision_note, decided_by, decided_at)
VALUES (104, 10, 'Weekend demonstration day', TRUNC(SYSDATE) + 10, TRUNC(SYSDATE) + 11, 'REJECTED',
        'FEL_CLERK_B', 'Overlaps the radio maintenance window; resubmit next month', 'FEL_SUP_A', SYSTIMESTAMP);
INSERT INTO fel_request (request_id, office_id, purpose, start_date, end_date, status, created_by)
VALUES (201, 20, 'Coastal plot photos', TRUNC(SYSDATE) + 5, TRUNC(SYSDATE) + 6, 'DRAFT', 'FEL_CLERK_C');
INSERT INTO fel_request (request_id, office_id, purpose, start_date, end_date, status, created_by)
VALUES (202, 20, 'Seedling survival count', TRUNC(SYSDATE) + 2, TRUNC(SYSDATE) + 8, 'SUBMITTED', 'FEL_CLERK_C');
INSERT INTO fel_request (request_id, office_id, purpose, start_date, end_date, status, created_by,
                         decided_by, decided_at)
VALUES (203, 20, 'Bridge deck measurements', TRUNC(SYSDATE) + 4, TRUNC(SYSDATE) + 4, 'APPROVED',
        'FEL_CLERK_C', 'FEL_SUP_A', SYSTIMESTAMP);
INSERT INTO fel_request (request_id, office_id, purpose, start_date, end_date, status, created_by,
                         decision_note, decided_by, decided_at)
VALUES (204, 20, 'Two-week equipment trial', TRUNC(SYSDATE) + 6, TRUNC(SYSDATE) + 19, 'REJECTED',
        'FEL_CLERK_C', 'Fourteen days is the longest loan; split the trial', 'FEL_SUP_A', SYSTIMESTAMP);

INSERT INTO fel_request_line (request_line_id, request_id, equipment_id, quantity) VALUES (1, 101, 1, 2);
INSERT INTO fel_request_line (request_line_id, request_id, equipment_id, quantity) VALUES (2, 101, 2, 1);
INSERT INTO fel_request_line (request_line_id, request_id, equipment_id, quantity) VALUES (3, 102, 4, 6);
INSERT INTO fel_request_line (request_line_id, request_id, equipment_id, quantity) VALUES (4, 103, 3, 2);
INSERT INTO fel_request_line (request_line_id, request_id, equipment_id, quantity) VALUES (5, 103, 5, 4);
INSERT INTO fel_request_line (request_line_id, request_id, equipment_id, quantity) VALUES (6, 104, 3, 6);
INSERT INTO fel_request_line (request_line_id, request_id, equipment_id, quantity) VALUES (7, 201, 5, 2);
INSERT INTO fel_request_line (request_line_id, request_id, equipment_id, quantity) VALUES (8, 202, 1, 3);
INSERT INTO fel_request_line (request_line_id, request_id, equipment_id, quantity) VALUES (9, 203, 2, 2);
INSERT INTO fel_request_line (request_line_id, request_id, equipment_id, quantity) VALUES (10, 204, 4, 10);
COMMIT;
