-- 21_demo_reference_data.sql  (Wave 7, reference data only)
-- Owns ONLY reference/configuration rows used by the demonstration dataset: business-hours availability windows
-- (OPEN, 09:00-16:30 America/Vancouver, Mon-Fri) for every active COURTROOM resource from 2026-12-29 to 2027-03-12
-- (before the March DST change, so every window is PST = UTC-8) and BC statutory holidays in that period for every
-- court location. No application records (investigations, cases, hearings) are written here; those come from the API.
-- Idempotent: windows carry reason_text 'DEMO7 business hours'; holidays rely on the unique (location, date) key.
SET DEFINE OFF
DECLARE
  v_d DATE;
BEGIN
  FOR r IN (SELECT resource_id FROM jf_data.jf_resource WHERE resource_type = 'COURTROOM' AND active_flag = 'Y') LOOP
    v_d := DATE '2026-12-29';
    WHILE v_d <= DATE '2027-03-12' LOOP
      IF TO_CHAR(v_d, 'DY', 'NLS_DATE_LANGUAGE=ENGLISH') NOT IN ('SAT', 'SUN') THEN
        INSERT INTO jf_data.jf_resource_availability (resource_id, start_utc, end_utc, availability_type, reason_text)
        SELECT r.resource_id,
               CAST(v_d AS TIMESTAMP) + INTERVAL '17:00' HOUR TO MINUTE,
               CAST(v_d AS TIMESTAMP) + INTERVAL '24:30' HOUR TO MINUTE,
               'OPEN', 'DEMO7 business hours'
          FROM dual
         WHERE NOT EXISTS (SELECT 1 FROM jf_data.jf_resource_availability a
                            WHERE a.resource_id = r.resource_id AND a.reason_text = 'DEMO7 business hours'
                              AND a.start_utc = CAST(v_d AS TIMESTAMP) + INTERVAL '17:00' HOUR TO MINUTE);
      END IF;
      v_d := v_d + 1;
    END LOOP;
  END LOOP;
  FOR l IN (SELECT location_id FROM jf_data.jf_court_location) LOOP
    FOR h IN (SELECT DATE '2026-12-28' d, 'Boxing Day (observed)' n FROM dual UNION ALL
              SELECT DATE '2027-01-01', 'New Year''s Day' FROM dual UNION ALL
              SELECT DATE '2027-02-15', 'Family Day' FROM dual) LOOP
      BEGIN
        INSERT INTO jf_data.jf_holiday_calendar (location_id, holiday_date, holiday_name) VALUES (l.location_id, h.d, h.n);
      EXCEPTION WHEN DUP_VAL_ON_INDEX THEN NULL;
      END;
    END LOOP;
  END LOOP;
  COMMIT;
END;
/
