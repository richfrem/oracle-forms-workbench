-- JusticeFlow Wave 6 trusted hand-off security (ADR-012; ISS-038, ISS-039): narrow application context, separate INSERT
-- policy on JF_PROSECUTION_CASE and the receipt columns that let the registry act without reading Crown records.
-- Run as DB_USER (admin) AFTER 12_api_handoff.sql. Idempotent: safe to run again.
-- Model: ability to deliver information never implies permission to read or modify the receiving agency's records.
--   * The sender (police) never gains SELECT, UPDATE or DELETE on Crown records; only one INSERT, of one row whose keys
--     equal the validated event, and only while JF_API.JF_HANDOFF_INTERNAL holds the context inside one transaction.
--   * No EXEMPT ACCESS POLICY, VPD stays enabled, no EXECUTE grants to application users or PUBLIC.
--   Pure ASCII only. No inline comments after semicolons.

-- 1. Read access the trusted package needs (JF_SEC owns the security logic). Not granted to any runtime role.
GRANT SELECT ON jf_data.jf_outbox_event          TO jf_sec;
GRANT SELECT ON jf_data.jf_police_report_version TO jf_sec;

-- 2. Receipt carries the minimum the registry needs, stored at delivery time (ISS-039). Intake carries the agency reference
--    so a duplicate report can be flagged without reading other agencies' police records.
DECLARE
  PROCEDURE add_col(p_table IN VARCHAR2, p_col IN VARCHAR2, p_def IN VARCHAR2) IS
    v_cnt PLS_INTEGER;
  BEGIN
    SELECT COUNT(*) INTO v_cnt FROM dba_tab_columns WHERE owner = 'JF_DATA' AND table_name = p_table AND column_name = p_col;
    IF v_cnt = 0 THEN
      EXECUTE IMMEDIATE 'ALTER TABLE jf_data.' || p_table || ' ADD (' || p_col || ' ' || p_def || ')';
    END IF;
  END add_col;
BEGIN
  add_col('JF_REGISTRY_RECEIPT', 'CASE_CORRELATION_ID', 'VARCHAR2(60)');
  add_col('JF_REGISTRY_RECEIPT', 'SENSITIVITY_TIER', 'VARCHAR2(4)');
  add_col('JF_CROWN_INTAKE', 'AGENCY_REF', 'VARCHAR2(60)');
END;
/

-- Backfill the curated seed (case ids 1..20 follow the seed naming; tiers follow the seed tier rule).
UPDATE jf_data.jf_registry_receipt r
   SET r.case_correlation_id = (SELECT 'JF-DEMO-' || LPAD(TO_CHAR(x.case_id), 3, '0') FROM jf_data.jf_charging_release x WHERE x.release_id = r.release_id),
       r.sensitivity_tier = (SELECT CASE WHEN x.case_id IN (5, 19) THEN 'P4' WHEN x.case_id IN (3, 6, 14) THEN 'P3' ELSE 'P2' END
                               FROM jf_data.jf_charging_release x WHERE x.release_id = r.release_id)
 WHERE r.case_correlation_id IS NULL
   AND r.release_id IN (SELECT x.release_id FROM jf_data.jf_charging_release x WHERE x.case_id BETWEEN 1 AND 20);

UPDATE jf_data.jf_crown_intake i
   SET i.agency_ref = 'RCC-JF-DEMO-' || LPAD(TO_CHAR(i.case_id), 3, '0')
 WHERE i.agency_ref IS NULL
   AND i.case_id BETWEEN 1 AND 20;

COMMIT;

-- 3. Trusted context: only JF_SEC.JF_HANDOFF_PKG can set it, and only JF_API.JF_HANDOFF_INTERNAL can call that package.
CREATE OR REPLACE PACKAGE jf_sec.jf_handoff_pkg AUTHID DEFINER
  ACCESSIBLE BY (PACKAGE jf_api.jf_handoff_internal)
AS
  PROCEDURE begin_insert_case(p_event_id IN NUMBER);
  PROCEDURE end_operation;
END jf_handoff_pkg;
/

CREATE OR REPLACE CONTEXT jf_handoff_ctx USING jf_sec.jf_handoff_pkg;

-- EXECUTE for the definer schema only (the ACCESSIBLE BY clause further limits callers to JF_HANDOFF_INTERNAL). Never to roles, users or PUBLIC.
GRANT EXECUTE ON jf_sec.jf_handoff_pkg TO jf_api;

CREATE OR REPLACE PACKAGE BODY jf_sec.jf_handoff_pkg AS

  c_ns CONSTANT VARCHAR2(30) := 'JF_HANDOFF_CTX';

  PROCEDURE end_operation IS
  BEGIN
    DBMS_SESSION.CLEAR_ALL_CONTEXT(c_ns);
  END end_operation;

  PROCEDURE deny(p_code IN VARCHAR2, p_ref IN VARCHAR2) IS
  BEGIN
    DBMS_SESSION.CLEAR_ALL_CONTEXT(c_ns);
    jf_sec.jf_sec_pkg.raise_public_denial(
      SYS_CONTEXT('USERENV', 'SESSION_USER'), 'JF-XCTX-005', p_code, 'HANDOFF', 'BEGIN_INSERT_CASE', p_ref
    );
  END deny;

  -- Identity and authority come from the session user and server-side rows, never from parameters. The only parameter is the
  -- event id, and every other value is derived from that validated RCC_SUBMITTED event and its certified report version.
  PROCEDURE begin_insert_case(p_event_id IN NUMBER) IS
    v_user   VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid    NUMBER;
    v_type   VARCHAR2(50);
    v_prod   VARCHAR2(30);
    v_recip  VARCHAR2(30);
    v_actor  NUMBER;
    v_corr   VARCHAR2(60);
    v_rpt    NUMBER;
    v_ver    NUMBER;
    v_rcorr  VARCHAR2(60);
    v_region NUMBER;
    v_unit   NUMBER;
    v_tier   VARCHAR2(4);
    v_rst    VARCHAR2(30);
    v_verid  NUMBER;
    v_vst    VARCHAR2(30);
    v_ucode  VARCHAR2(40);
    v_ucnt   PLS_INTEGER;
  BEGIN
    DBMS_SESSION.CLEAR_ALL_CONTEXT(c_ns);
    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_POLICE_SUP') != 'Y' THEN
      deny('HANDOFF_CTX_NOT_AUTHORIZED', TO_CHAR(p_event_id));
    END IF;

    BEGIN
      SELECT e.event_type, e.producer_context, e.recipient_context, e.authenticated_actor_id, e.correlation_id, e.entity_id, e.entity_version
        INTO v_type, v_prod, v_recip, v_actor, v_corr, v_rpt, v_ver
        FROM jf_data.jf_outbox_event e
       WHERE e.event_id = p_event_id;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        deny('HANDOFF_CTX_EVENT_MISSING', TO_CHAR(p_event_id));
    END;
    IF v_type != 'RCC_SUBMITTED' OR v_prod != 'POLICE' OR v_recip != 'CROWN' OR v_actor != v_pid THEN
      deny('HANDOFF_CTX_EVENT_MISMATCH', TO_CHAR(p_event_id));
    END IF;

    BEGIN
      SELECT r.correlation_id, r.region_id, r.org_unit_id, r.sensitivity_tier, r.status, v.report_version_id, v.version_status
        INTO v_rcorr, v_region, v_unit, v_tier, v_rst, v_verid, v_vst
        FROM jf_data.jf_police_report r
        JOIN jf_data.jf_police_report_version v ON v.report_id = r.report_id AND v.version_no = v_ver
       WHERE r.report_id = v_rpt;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        deny('HANDOFF_CTX_REPORT_MISSING', TO_CHAR(v_rpt));
    END;
    IF v_rcorr != v_corr OR v_rst != 'SUBMITTED' OR v_vst != 'SUBMITTED' THEN
      deny('HANDOFF_CTX_REPORT_STATE', TO_CHAR(v_rpt));
    END IF;

    v_ucode := jf_sec.jf_sec_pkg.get_principal_unit(v_pid);
    SELECT COUNT(*) INTO v_ucnt FROM jf_data.jf_org_unit u WHERE u.unit_code = v_ucode AND u.org_unit_id = v_unit;
    IF v_ucnt = 0 THEN
      deny('HANDOFF_CTX_UNIT_MISMATCH', TO_CHAR(v_rpt));
    END IF;

    DBMS_SESSION.SET_CONTEXT(c_ns, 'OP', 'INSERT_CASE');
    DBMS_SESSION.SET_CONTEXT(c_ns, 'USER', v_user);
    DBMS_SESSION.SET_CONTEXT(c_ns, 'EVENT_ID', TO_CHAR(p_event_id));
    DBMS_SESSION.SET_CONTEXT(c_ns, 'REPORT_ID', TO_CHAR(v_rpt));
    DBMS_SESSION.SET_CONTEXT(c_ns, 'REPORT_VERSION_ID', TO_CHAR(v_verid));
    DBMS_SESSION.SET_CONTEXT(c_ns, 'REGION_ID', TO_CHAR(v_region));
    DBMS_SESSION.SET_CONTEXT(c_ns, 'CORRELATION_ID', v_corr);
    DBMS_SESSION.SET_CONTEXT(c_ns, 'TIER', v_tier);
    DBMS_SESSION.SET_CONTEXT(c_ns, 'TXN', DBMS_TRANSACTION.LOCAL_TRANSACTION_ID(TRUE));
    DBMS_SESSION.SET_CONTEXT(c_ns, 'SET_AT', TO_CHAR(ROUND((SYSDATE - DATE '2000-01-01') * 86400)));
  END begin_insert_case;

END jf_handoff_pkg;
/

-- 4. Predicate for the separate INSERT policy. build_insert_case_predicate is pure (testable with arbitrary inputs);
--    case_insert_predicate reads the trusted context. Anything not exactly valid returns 1=0.
CREATE OR REPLACE PACKAGE jf_sec.jf_vpd_handoff AUTHID DEFINER AS
  FUNCTION build_insert_case_predicate(
    p_session_user IN VARCHAR2,
    p_op           IN VARCHAR2,
    p_ctx_user     IN VARCHAR2,
    p_ctx_txn      IN VARCHAR2,
    p_cur_txn      IN VARCHAR2,
    p_set_at       IN VARCHAR2,
    p_now          IN NUMBER,
    p_report_id    IN VARCHAR2,
    p_region_id    IN VARCHAR2,
    p_corr         IN VARCHAR2,
    p_tier         IN VARCHAR2
  ) RETURN VARCHAR2;

  FUNCTION case_insert_predicate(p_schema IN VARCHAR2, p_table IN VARCHAR2) RETURN VARCHAR2;
END jf_vpd_handoff;
/

CREATE OR REPLACE PACKAGE BODY jf_sec.jf_vpd_handoff AS

  c_ns CONSTANT VARCHAR2(30) := 'JF_HANDOFF_CTX';

  FUNCTION build_insert_case_predicate(
    p_session_user IN VARCHAR2,
    p_op           IN VARCHAR2,
    p_ctx_user     IN VARCHAR2,
    p_ctx_txn      IN VARCHAR2,
    p_cur_txn      IN VARCHAR2,
    p_set_at       IN VARCHAR2,
    p_now          IN NUMBER,
    p_report_id    IN VARCHAR2,
    p_region_id    IN VARCHAR2,
    p_corr         IN VARCHAR2,
    p_tier         IN VARCHAR2
  ) RETURN VARCHAR2 IS
  BEGIN
    IF p_op = 'INSERT_CASE'
       AND p_ctx_user IS NOT NULL AND p_ctx_user = p_session_user
       AND p_ctx_txn IS NOT NULL AND p_ctx_txn = p_cur_txn
       AND REGEXP_LIKE(p_set_at, '^[0-9]+$') AND p_now - TO_NUMBER(p_set_at) BETWEEN 0 AND 60
       AND REGEXP_LIKE(p_report_id, '^[0-9]+$') AND REGEXP_LIKE(p_region_id, '^[0-9]+$')
       AND p_corr IS NOT NULL AND p_tier IN ('P2', 'P3', 'P4') THEN
      RETURN 'correlation_id = ''' || REPLACE(p_corr, '''', '''''') || ''''
             || ' AND origin_report_id = ' || p_report_id
             || ' AND region_id = ' || p_region_id
             || ' AND sensitivity_tier = ''' || p_tier || ''''
             || ' AND assessment_status = ''ASSIGNED'' AND prosecution_status = ''OPEN'' AND current_version_id IS NULL'
             || ' AND (target_location_id IS NULL OR target_location_id IN (SELECT l.location_id FROM jf_data.jf_court_location l WHERE l.region_id = '
             || p_region_id || '))';
    END IF;
    RETURN '1=0';
  END build_insert_case_predicate;

  FUNCTION case_insert_predicate(p_schema IN VARCHAR2, p_table IN VARCHAR2) RETURN VARCHAR2 IS
    v_user VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
  BEGIN
    IF v_user IN ('JF_DATA', 'JF_SEC', 'SYS', 'SYSTEM') THEN
      RETURN NULL;
    END IF;
    RETURN build_insert_case_predicate(
      v_user,
      SYS_CONTEXT(c_ns, 'OP'),
      SYS_CONTEXT(c_ns, 'USER'),
      SYS_CONTEXT(c_ns, 'TXN'),
      DBMS_TRANSACTION.LOCAL_TRANSACTION_ID,
      SYS_CONTEXT(c_ns, 'SET_AT'),
      ROUND((SYSDATE - DATE '2000-01-01') * 86400),
      SYS_CONTEXT(c_ns, 'REPORT_ID'),
      SYS_CONTEXT(c_ns, 'REGION_ID'),
      SYS_CONTEXT(c_ns, 'CORRELATION_ID'),
      SYS_CONTEXT(c_ns, 'TIER')
    );
  END case_insert_predicate;

END jf_vpd_handoff;
/

-- 5. Policy split. Oracle ANDs every policy that applies to a statement, so the original all-statement policy would still
--    deny the INSERT. It is narrowed to SELECT, UPDATE and DELETE (unchanged function and update check) and the INSERT gets
--    its own DYNAMIC policy (re-evaluated for every statement, never cached).
BEGIN
  BEGIN
    DBMS_RLS.DROP_POLICY('JF_DATA', 'JF_PROSECUTION_CASE', 'JF_VPD_PROS_CASE');
  EXCEPTION
    WHEN OTHERS THEN
      IF SQLCODE NOT IN (-28102) THEN
        RAISE;
      END IF;
  END;
  BEGIN
    DBMS_RLS.DROP_POLICY('JF_DATA', 'JF_PROSECUTION_CASE', 'JF_VPD_PROS_CASE_INS');
  EXCEPTION
    WHEN OTHERS THEN
      IF SQLCODE NOT IN (-28102) THEN
        RAISE;
      END IF;
  END;
  DBMS_RLS.ADD_POLICY(
    object_schema   => 'JF_DATA',
    object_name     => 'JF_PROSECUTION_CASE',
    policy_name     => 'JF_VPD_PROS_CASE',
    function_schema => 'JF_SEC',
    policy_function => 'JF_VPD.PROSECUTION_CASE_PREDICATE',
    statement_types => 'SELECT,UPDATE,DELETE',
    update_check    => TRUE,
    policy_type     => DBMS_RLS.DYNAMIC
  );
  DBMS_RLS.ADD_POLICY(
    object_schema   => 'JF_DATA',
    object_name     => 'JF_PROSECUTION_CASE',
    policy_name     => 'JF_VPD_PROS_CASE_INS',
    function_schema => 'JF_SEC',
    policy_function => 'JF_VPD_HANDOFF.CASE_INSERT_PREDICATE',
    statement_types => 'INSERT',
    update_check    => TRUE,
    policy_type     => DBMS_RLS.DYNAMIC
  );
END;
/
