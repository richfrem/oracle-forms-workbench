# WLST (offline). Deploy Oracle's reports.ear (rwservlet) and its shared library to AdminServer in the Forms
# development domain. Used by enable_reports_servlet.sh; the Forms container must be stopped. Oracle's own Reports
# templates cannot be used here: they need a full-JRF domain with a repository database (this one is Restricted JRF).
oh = '/oracle_home_14c'
readDomain(oh + '/user_projects/domains/base_domain')
def deploy(kind, name, module_type, path):
    cd('/')
    if name not in (ls('/' + kind, returnMap='true') or []):
        create(name, kind)
    cd('/' + kind + '/' + name)
    set('SourcePath', path)
    set('ModuleType', module_type)
    set('StagingMode', 'nostage')
    cd('/')
    assign(kind, name, 'Target', 'AdminServer')
deploy('Library', 'oracle.reports.applib#14.1.2@14.1.2', 'jar', oh + '/reports/j2ee/oracle.reports.applib.jar')
deploy('AppDeployment', 'reports#14.1.2', 'ear', oh + '/reports/j2ee/reports.ear')
updateDomain()
closeDomain()
exit()
