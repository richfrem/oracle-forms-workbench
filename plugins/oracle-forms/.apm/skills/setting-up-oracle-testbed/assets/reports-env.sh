# >>> ofw-reports (added by enable_reports_servlet.sh): environment for the in-process engine behind rwservlet
export ORACLE_HOME=/oracle_home_14c
export TNS_ADMIN=${ORACLE_HOME}/user_projects/domains/base_domain/config/fmwconfig
export LD_LIBRARY_PATH=${ORACLE_HOME}/lib:${ORACLE_HOME}/oracle_common/lib:${LD_LIBRARY_PATH}
export PATH=${ORACLE_HOME}/bin:${PATH}
export REPORTS_PATH=${ORACLE_HOME}/reports_apps:${ORACLE_HOME}/reports/templates:${ORACLE_HOME}/reports/printers
export REPORTS_TMP=/tmp REPORTS_NO_DUMMY_PRINTER=TRUE TK_PRINT_STATUS=echo NLS_LANG=AMERICAN_AMERICA.WE8ISO8859P1
export TK_ICON=${ORACLE_HOME}/reports/plugins/resource
# The toolkit needs an X display. The cookie file is written by enable_reports_servlet.sh (macOS / XQuartz).
[ -f ${ORACLE_HOME}/reports_apps/.Xauthority ] && export XAUTHORITY=${ORACLE_HOME}/reports_apps/.Xauthority
EXTRA_JAVA_PROPERTIES="-Dreports.product.home=${ORACLE_HOME}/reports ${EXTRA_JAVA_PROPERTIES}"
export EXTRA_JAVA_PROPERTIES
# <<< ofw-reports
