#!/usr/bin/env python3
"""
gen_reports.py (CLI)
====================

Purpose:
    Generate the six JusticeFlow Oracle Reports XML layouts (one flat table per report code) from the row contract in
    docs/REPORT_CONTRACTS.md. Each report reads ONLY jf_api.jf_report_api.get_claimed_rows(P_JOB_ID, P_CLAIM_TOKEN) and splits
    summary_text on '~' into ten columns. Layout is deliberately plain (one repeating frame, no groups or charts yet).

Usage:
    python3 gen_reports.py [--out DIR]
"""
import argparse
from pathlib import Path
from xml.sax.saxutils import escape

# code -> (title, [(header, column index 1..10, width inches)]) ; widths sum to 10.0
REPORTS = {
    "QUEUE_AGING": ("Crown Queue Ageing", [("Type", 1, .8), ("Case id", 2, .8), ("Case ref", 3, 1.5), ("Status", 4, 1.5), ("Days", 5, .6),
                    ("Age band", 6, .8), ("Agency ref", 7, 1.4), ("Counsel", 8, 1.5), ("Prosecution", 9, .7), ("Received", 10, .4)]),
    "CROWN_PIPELINE": ("Crown Pipeline", [("Type", 1, .8), ("Case id", 2, .8), ("Case ref / stage", 3, 1.5), ("Stage status", 4, 1.5), ("Count / days", 5, .7),
                       ("Oldest / assess.", 6, 1.2), ("Agency ref", 7, 1.3), ("Counsel", 8, 1.2), ("Tier", 9, .5), ("Received", 10, .5)]),
    "DAILY_DOCKET": ("Daily Court Docket", [("Type", 1, .7), ("Booking", 2, .7), ("Court file", 3, 1.6), ("Hearing status", 4, 1.1), ("Minutes", 5, .6),
                     ("Local date", 6, 1.0), ("Start local", 7, .8), ("Start UTC", 8, 1.5), ("Room", 9, .9), ("Hearing type", 10, 1.1)]),
    "ROOM_UTILIZATION": ("Courtroom Utilization", [("Type", 1, .7), ("Room id", 2, .7), ("Room", 3, 1.0), ("State", 4, .9), ("Util %", 5, .7),
                         ("Day", 6, 1.1), ("Booked min", 7, .9), ("Available min", 8, 1.0), ("Hearings", 9, .8), ("Room name", 10, 2.2)]),
    "CASE_AUDIT_HISTORY": ("Audit History (Regional)", [("Type", 1, .7), ("Audit id", 2, .7), ("Operation", 3, 1.8), ("Outcome", 4, .8), ("Events", 5, .5),
                          ("Event time", 6, 1.4), ("Actor", 7, 1.5), ("Correlation", 8, 1.4), ("Rule", 9, .8), ("Scope", 10, .4)]),
    "RECORDS_RETENTION": ("Records Holds and Retention Dry Run - nothing is destroyed", [("Type", 1, .7), ("Id", 2, .7), ("Entity ref", 3, 1.6), ("Status", 4, 1.5),
                          ("Days", 5, .6), ("Eligible", 6, 1.0), ("Blocks", 7, .6), ("Policy", 8, 1.1), ("Requested by", 9, 1.4), ("Created", 10, .8)]),
}
FONT = "Helvetica"


def build(code: str) -> str:
    title, cols = REPORTS[code]
    name = "JF_RPT_" + code
    sel = ",\n       ".join(f"REGEXP_SUBSTR(summary_text, '[^~]+', 1, {i}) AS c{i}" for i in range(1, 11))
    items = "\n".join(f'        <dataItem name="C{i}" datatype="character" width="80"/>' for i in range(1, 11))
    x = 0.0
    heads, fields = [], []
    for h, i, w in cols:
        heads.append(f'''          <text name="H_C{i}">
            <geometryInfo x="{x:.2f}" y="0.00" width="{w - 0.04:.2f}" height="0.22"/>
            <textSegment><font face="{FONT}" size="8" bold="yes"/><string><![CDATA[{h}]]></string></textSegment>
          </text>''')
        fields.append(f'''            <field name="F_C{i}" source="C{i}" alignment="start">
              <font face="{FONT}" size="8"/>
              <geometryInfo x="{x:.2f}" y="0.26" width="{w - 0.04:.2f}" height="0.20"/>
            </field>''')
        x += w
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<report DTDVersion="9.0.4.0.0" name="{name}" title="{escape(title)}" unitOfMeasurement="inch">
  <data>
    <userParameter name="P_JOB_ID" datatype="character" width="20" initialValue="0"/>
    <userParameter name="P_CLAIM_TOKEN" datatype="character" width="128" initialValue="NONE"/>
    <dataSource name="Q_ROWS">
      <select><![CDATA[SELECT seq_no, scope_code,
       {sel}
  FROM TABLE(jf_api.jf_report_api.get_claimed_rows(TO_NUMBER(:P_JOB_ID), :P_CLAIM_TOKEN))
 ORDER BY seq_no]]></select>
      <group name="G_ROWS">
        <dataItem name="SEQ_NO" datatype="number" width="8"/>
        <dataItem name="SCOPE_CODE" datatype="character" width="20"/>
{items}
      </group>
    </dataSource>
  </data>
  <layout>
    <section name="main" width="11" height="8.5" orientation="landscape">
      <body width="10" height="6.8">
        <frame name="M_ROWS">
          <geometryInfo x="0.00" y="0.00" width="10.00" height="6.40"/>
          <generalLayout verticalElasticity="expand"/>
{chr(10).join(heads)}
          <repeatingFrame name="R_ROWS" source="G_ROWS" printDirection="down">
            <geometryInfo x="0.00" y="0.26" width="10.00" height="0.24"/>
            <generalLayout verticalElasticity="expand"/>
{chr(10).join(fields)}
          </repeatingFrame>
        </frame>
      </body>
      <margin>
        <text name="B_TITLE">
          <geometryInfo x="0.50" y="0.30" width="9.50" height="0.30"/>
          <textSegment><font face="{FONT}" size="13" bold="yes"/><string><![CDATA[SYNTHETIC DEMO - {title} (Job &P_JOB_ID)]]></string></textSegment>
        </text>
        <text name="B_FOOTER">
          <geometryInfo x="0.50" y="8.00" width="9.50" height="0.24"/>
          <textSegment><font face="{FONT}" size="8"/><string><![CDATA[SYNTHETIC DEMO - scoped snapshot via trusted job claim; fictional data]]></string></textSegment>
        </text>
      </margin>
    </section>
  </layout>
</report>
'''


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent / "xml"))
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for code in REPORTS:
        p = out / f"jf_rpt_{code.lower()}.xml"
        p.write_text(build(code), encoding="utf-8")
        print("wrote", p.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
