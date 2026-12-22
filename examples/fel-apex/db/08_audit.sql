-- FEL-APEX Unified Audit Policies for APEX_DEV_OWNER in APEXPDB1.
-- Run as SYSDBA after install_fel_apex.sql and 07_vpd.sql.
-- Adapts examples/fel/sql/08_audit.sql for the isolated APEXPDB1 parsing schema.

ALTER SESSION SET CONTAINER = APEXPDB1;

CREATE AUDIT POLICY fel_data_aud
  ACTIONS INSERT ON apex_dev_owner.fel_request,
          UPDATE ON apex_dev_owner.fel_request,
          DELETE ON apex_dev_owner.fel_request,
          INSERT ON apex_dev_owner.fel_request_line,
          UPDATE ON apex_dev_owner.fel_request_line,
          DELETE ON apex_dev_owner.fel_request_line,
          EXECUTE ON apex_dev_owner.fel_api;
AUDIT POLICY fel_data_aud;

CREATE AUDIT POLICY fel_logon_aud ACTIONS LOGON;
AUDIT POLICY fel_logon_aud WHENEVER NOT SUCCESSFUL;
