-- CSC example app: unified audit policies. Run as an administrator.
CREATE AUDIT POLICY csc_data_aud
  ACTIONS INSERT ON csc_owner.csc_case, UPDATE ON csc_owner.csc_case, DELETE ON csc_owner.csc_case,
          INSERT ON csc_owner.csc_note, INSERT ON csc_owner.csc_case_event, EXECUTE ON csc_owner.csc_api;
AUDIT POLICY csc_data_aud;
CREATE AUDIT POLICY csc_logon_aud ACTIONS LOGON;
AUDIT POLICY csc_logon_aud WHENEVER NOT SUCCESSFUL;
