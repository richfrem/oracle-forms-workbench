#!/usr/bin/env python3
"""Merge Oracle's Reports security grants into the domain's system-jazn-data.xml.

The grants and the "reports" application roles come from the Reports Tools template shipped in the Oracle Home.
The template itself cannot be applied to a Restricted-JRF domain. Run with the Forms server stopped.
Usage: merge_reports_policy.py ORACLE_HOME WEBLOGIC_USER
Without the grants rwservlet answers REP-52266 (AccessControlException ... setApplicationID.reports).
"""
import re
import sys
import zipfile
from pathlib import Path

home, user = Path(sys.argv[1]), sys.argv[2]
template = home / "ReportsToolsComponent/common/templates/wls/oracle.reports_tools_template.jar"
target = home / "user_projects/domains/base_domain/config/fmwconfig/system-jazn-data.xml"

source = zipfile.ZipFile(template).read("security/authorization/jazn-data.xml").decode("utf-8")
application = re.search(r"<application>\s*<name>reports</name>.*?</application>", source, re.S).group(0)
application = application.replace("$$Weblogic.user$$", user)
system = re.search(r"<system-policy>\s*<jazn-policy>(.*?)</jazn-policy>\s*</system-policy>", source, re.S).group(1)

text = target.read_text(encoding="utf-8")
if "<name>reports</name>" in text:
    print("Reports policy already present.")
    sys.exit(0)

start = text.index("<system-policy")
end = text.index("</jazn-policy>", start)
# the system policy has no nested jazn-policy, so the first closing tag after it is its own
text = text[:end] + system.strip() + "\n" + text[end:]

if "<policy-store>" not in text:
    text = text.replace("<system-policy", "<policy-store>\n<applications>\n</applications>\n</policy-store>\n<system-policy", 1)
elif "<applications" not in text:
    text = text.replace("<policy-store>", "<policy-store>\n<applications>\n</applications>", 1)
text = re.sub(r"<applications\s*/>", "<applications>\n</applications>", text)
text = text.replace("</applications>", application + "\n</applications>", 1)
target.write_text(text, encoding="utf-8")
print("Reports grants and application roles merged.")
