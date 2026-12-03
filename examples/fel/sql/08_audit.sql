-- FEL example app: unified audit policies. Run as an administrator.
CREATE AUDIT POLICY fel_data_aud
  ACTIONS INSERT ON fel_owner.fel_request, UPDATE ON fel_owner.fel_request, DELETE ON fel_owner.fel_request,
          INSERT ON fel_owner.fel_request_line, UPDATE ON fel_owner.fel_request_line,
          DELETE ON fel_owner.fel_request_line, EXECUTE ON fel_owner.fel_api;
AUDIT POLICY fel_data_aud;
CREATE AUDIT POLICY fel_logon_aud ACTIONS LOGON;
AUDIT POLICY fel_logon_aud WHENEVER NOT SUCCESSFUL;
