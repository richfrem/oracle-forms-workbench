# Report server setup: `rwservlet` in the Forms development domain

Goal: `http://localhost:7001/reports/rwservlet?KEY&report=name.rep&destype=cache&desformat=pdf&PARAM=VALUE`.

**State on 2026-12-14 (macOS):** the URL returns a PDF **with Reports security turned off**. With the shipped
security on, sign-in fails (`REP-50171`); the cause was not found.

## Why not Oracle's domain templates

The Reports Tools/Application templates require full **Oracle JRF** (a repository database created with RCU). The
testbed domain is **Restricted JRF**, so WLST refuses them (`CFGFWK-64071/64079`). `enable_reports_servlet.sh`
deploys `reports.ear` by hand instead. Oracle does not document this as supported; use it only on a local testbed.

## Commands

```bash
scripts/enable_reports_servlet.sh                                   # deploy (stops Forms, backs up domain, restarts)
scripts/enable_reports_servlet.sh --key NAME DB_USER PASSWORD_VAR   # cgicmd.dat key: no passwords in the URL
scripts/enable_reports_servlet.sh --security-off                    # required today; ask the owner first
scripts/enable_reports_servlet.sh --display                         # after XQuartz restarts
cp report.rep "$OFW_ORACLE_HOME/reports_apps/"                      # publish a compiled report
curl http://localhost:7001/reports/rwservlet/ping
```

To undo: stop the container and restore `user_projects/domains/base_domain.bak-before-reports`.

## What the script sets up, and the error without each

| Piece | Error without it |
|---|---|
| Library `oracle.reports.applib` and application `reports.ear` on AdminServer | 404 |
| Grants and `reports` app roles from the Tools template, into `system-jazn-data.xml` (`merge_reports_policy.py`) | `AccessControlException ... setApplicationID.reports`, `REP-52266` |
| `reports/cache`, `servers/AdminServer/reports/cache` | `REP-54005` |
| `reports/bin/reports.sh`, `rwengine.sh` filled from the Oracle Home templates | `REP-56022` |
| `reports/server` | `REP-50141` |
| `assets/reports-env.sh` appended to `setUserOverrides.sh`, XQuartz cookie | toolkit cannot start (`REP-3000`) |

## Report security

With `securityId="rwJaznSec"` on the report job (the shipped `rwserver.conf`), requests answer `REP-51019` without
`authid`, and `REP-50171` with the WebLogic administrator, whose password WebLogic itself accepts. Server logs name
no cause. `enable_reports_servlet.sh --security-off` comments out that element and attribute (original kept as
`rwserver.conf.secured`). Port 7001 is published on all interfaces, so anyone who can reach it and knows a key name
gets that account's data: local testbed with test data only, and ask the owner before running it.
