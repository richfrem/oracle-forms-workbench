# Deploying a report to `rwservlet`, end to end

Needs the servlet set up once: [reports-server-setup.md](reports-server-setup.md). `$OH` is the Oracle Home,
`$SK` the skills folder.

```bash
# 1. Build and compile; check the PDF by eye before publishing
$SK/compiling-and-running-oracle-forms/scripts/run_report.sh my_report.xml DB_USER PASSWORD_ENV_VAR P_X=1
# 2. Publish the compiled file
cp "$OFW_WORK_DIR/reports/my_report.rep" "$OH/reports_apps/"
# 3. Once per database account: a key that keeps the password out of the URL
$SK/setting-up-oracle-testbed/scripts/enable_reports_servlet.sh --key mykey DB_USER PASSWORD_ENV_VAR
# 4. Call it (quote the URL: it contains &)
curl -o out.pdf "http://localhost:7001/reports/rwservlet?mykey&report=my_report.rep&destype=cache&desformat=pdf&P_X=1"
file out.pdf    # must say PDF, not HTML
```

The key must be the first item in the query string. A republished `.rep` needs no restart. Entries in `cgicmd.dat`
are separated by an empty line and comments start with `;`. The key file holds the password in plain text.

To call a report from a form, the usual built-in is `WEB.SHOW_DOCUMENT(url, '_blank')` with this URL. That has not
been tried on this testbed.
