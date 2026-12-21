#!/usr/bin/env python3
"""Deterministic fictional document generator for JusticeFlow test fixtures.

Stdlib only. Produces small, valid, multi-page text PDFs (Helvetica, ASCII only)
whose content is entirely fictional. Every page carries a footer that states the
record is a FICTIONAL DEMONSTRATION RECORD. No network, no database.

Public functions:
    make_document(kind, seed, ordinal) -> dict(bytes, length, sha256, pages, title)
    verify_document(data, expected_sha256, expected_length) -> bool
    validate_pdf(data) -> list of problem strings (empty list means well-formed)
"""

import datetime
import hashlib
import random
import re
import textwrap

KINDS = (
    "police_report",
    "witness_statement",
    "crown_assessment_memo",
    "court_order",
    "disclosure_index",
)

FOOTER = "FICTIONAL DEMONSTRATION RECORD - SYNTHETIC TEST DATA ONLY"
PAGE_W = 612
PAGE_H = 792
LINES_PER_PAGE = 40
WRAP_WIDTH = 92
BASE_DATE = datetime.date(2026, 12, 1)
MIN_PAGES = 1
MAX_PAGES = 6

TITLES = {
    "police_report": "Police Occurrence Report",
    "witness_statement": "Witness Statement",
    "crown_assessment_memo": "Crown Assessment Memo",
    "court_order": "Court Order",
    "disclosure_index": "Disclosure Index",
}

CODES = {
    "police_report": "PR",
    "witness_statement": "WS",
    "crown_assessment_memo": "CA",
    "court_order": "CO",
    "disclosure_index": "DI",
}

FIRST_NAMES = ["Avery", "Casey", "Jordan", "Morgan", "Riley", "Quinn", "Sage", "Rowan", "Emery", "Dakota"]
LAST_NAMES = ["Testwell", "Sampleton", "Demoridge", "Fictionby", "Mockhurst", "Placeford", "Dummer", "Exemplar", "Notreal", "Pretendon"]
PLACES = [
    "the Riverside Storage Yard",
    "Unit 4 of the Maple Court strip mall",
    "a fictional parking lot on Example Avenue",
    "the Harbour Street community hall",
    "the Northgate transit shelter",
]
ITEMS = [
    "grey hatchback vehicle",
    "canvas tool bag",
    "red bicycle",
    "set of garden tools",
    "black leather wallet",
    "laptop computer case",
]
HEADINGS = {
    "police_report": ["Attendance", "Scene Description", "Enquiries Made", "Officer Notes", "Next Steps"],
    "witness_statement": ["Background", "Account of Events", "Description Given", "Declaration"],
    "crown_assessment_memo": ["Summary of Allegations", "Evidential Test", "Public Interest", "Recommendation"],
    "court_order": ["Background", "Directions", "Timetable", "Further Terms"],
    "disclosure_index": ["Scope", "Schedule of Items", "Review Status", "Exceptions"],
}
SUBJECTS = {
    "police_report": "Property offence at a fictional location",
    "witness_statement": "Statement about a fictional incident",
    "crown_assessment_memo": "Charge assessment for a fictional file",
    "court_order": "Directions in a fictional proceeding",
    "disclosure_index": "Disclosure schedule for a fictional file",
}

SENTENCE_POOLS = {
    "police_report": [
        "At approximately {time} on {date}, Constable {officer} attended {place} following a call logged under {ref}.",
        "The complainant {witness} reported that a {item} was taken from the rear storage area.",
        "Officer {officer} examined the scene and recorded {count} photographs, all retained on file under {ref}.",
        "No arrests were made at the time of attendance and enquiries remain open.",
        "A follow-up interview with {witness} is scheduled for {date}.",
        "The reporting officer notes that the account given is consistent with the initial call record.",
    ],
    "witness_statement": [
        "My name is {witness}. I am giving this statement voluntarily about what I saw at {place}.",
        "On {date} at about {time} I was walking past {place} when I noticed a {item}.",
        "I did not see the face of the person clearly, but I recall they were carrying a {item}.",
        "I have read this statement and it is true to the best of my knowledge.",
        "I can be contacted through the fictional reference {ref} if further detail is needed.",
    ],
    "crown_assessment_memo": [
        "File {ref} concerns allegations arising from an incident at {place} on {date}.",
        "The evidential test appears met on the present material, subject to {count} outstanding disclosure items.",
        "The public interest test favours continuing the matter given the nature of the {item} allegation.",
        "Recommendation: review again once the statement of {witness} has been received and checked.",
    ],
    "court_order": [
        "Upon reading the application under file {ref}, and hearing from counsel, the matter is adjourned to {date}.",
        "The respondent shall provide disclosure of {count} documents relating to the {item} within seven days.",
        "Nothing in this order authorises contact with {witness} except through counsel of record.",
        "Liberty to apply on fourteen days notice is reserved to all parties.",
    ],
    "disclosure_index": [
        "Item {count}: {item}, held under {ref}, served on {date}, status: disclosed.",
        "Item {count}: {item}, withheld pending review, reason recorded under {ref}.",
        "Schedule compiled by {officer} for disclosure review; no real personal data is included in this fictional index.",
        "Items are listed in the order they were logged against {ref}.",
    ],
}


def _esc(text):
    """Escape a string for use inside a PDF literal string."""
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _context(kind, seed, ordinal, rng):
    """Build the fixed fictional values used by one document."""
    day_offset = rng.randint(0, 120)
    date = BASE_DATE + datetime.timedelta(days=day_offset)
    return {
        "ref": "DEMO-%s-%04d-%04d" % (CODES[kind], seed % 10000, ordinal % 10000),
        "date": date.isoformat(),
        "time": "%02d:%02d" % (rng.randint(6, 22), rng.choice([0, 15, 30, 45])),
        "place": rng.choice(PLACES),
        "officer": "%s %s" % (rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES)),
        "witness": "%s %s" % (rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES)),
        "item": rng.choice(ITEMS),
        "count": str(rng.randint(2, 40)),
        "subject": SUBJECTS[kind],
    }


def _header_lines(kind, ctx):
    return [
        TITLES[kind].upper(),
        "Reference: %s" % ctx["ref"],
        "Date: %s" % ctx["date"],
        "Prepared by: %s" % ctx["officer"],
        "Subject: %s" % ctx["subject"],
        "",
    ]


def _body_lines(kind, rng, ctx, target):
    """Fill wrapped body lines until at least target lines, then cut to target."""
    lines = _header_lines(kind, ctx)
    section = 0
    while len(lines) < target:
        section += 1
        lines.append("%d. %s" % (section, rng.choice(HEADINGS[kind])))
        para_ctx = dict(ctx, item=rng.choice(ITEMS), witness="%s %s" % (rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES)))
        for _ in range(rng.randint(2, 4)):
            count = rng.randint(2, 4)
            sentences = [rng.choice(SENTENCE_POOLS[kind]).format(**para_ctx) for _ in range(count)]
            lines.extend(textwrap.wrap(" ".join(sentences), WRAP_WIDTH))
            lines.append("")
    return lines[:target]


def _page_stream(lines, page_no, total):
    """Content stream for one page: body text plus the fictional footer."""
    out = ["BT", "/F1 10 Tf", "12 TL", "50 745 Td"]
    for line in lines:
        out.append("(%s) Tj T*" % _esc(line))
    out.append("ET")
    out.append("BT /F1 8 Tf 50 30 Td (%s) Tj ET" % _esc("%s - PAGE %d OF %d" % (FOOTER, page_no, total)))
    return "\n".join(out) + "\n"


def _build_pdf(title, pages_lines):
    """Assemble PDF objects with a correct cross-reference table."""
    count = len(pages_lines)
    objs = {}
    objs[1] = "<< /Type /Catalog /Pages 2 0 R >>"
    kids = " ".join("%d 0 R" % (5 + 2 * i) for i in range(count))
    objs[2] = "<< /Type /Pages /Kids [%s] /Count %d >>" % (kids, count)
    objs[3] = "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"
    objs[4] = "<< /Title (%s) /Producer (justiceflow synthetic_docs) >>" % _esc(title)
    for i, lines in enumerate(pages_lines):
        page_num = 5 + 2 * i
        content_num = page_num + 1
        stream = _page_stream(lines, i + 1, count)
        body = stream.rstrip("\n")
        objs[page_num] = (
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] "
            "/Resources << /Font << /F1 3 0 R >> >> /Contents %d 0 R >>" % (PAGE_W, PAGE_H, content_num)
        )
        objs[content_num] = "<< /Length %d >>\nstream\n%s\nendstream" % (len(body.encode("ascii")), body)

    size = max(objs) + 1
    out = bytearray(b"%PDF-1.4\n%SYNTHETIC-DEMO\n")
    offsets = {}
    for num in sorted(objs):
        offsets[num] = len(out)
        out += ("%d 0 obj\n%s\nendobj\n" % (num, objs[num])).encode("ascii")
    xref_offset = len(out)
    xref = ["xref\n0 %d\n" % size, "0000000000 65535 f \n"]
    for num in range(1, size):
        xref.append("%010d 00000 n \n" % offsets[num])
    out += "".join(xref).encode("ascii")
    out += ("trailer\n<< /Size %d /Root 1 0 R /Info 4 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (size, xref_offset)).encode("ascii")
    return bytes(out)


def make_document(kind, seed, ordinal):
    """Return a deterministic fictional PDF for (kind, seed, ordinal).

    Returns a dict with keys: bytes, length, sha256, pages, title.
    The same arguments always produce identical bytes.
    """
    if kind not in KINDS:
        raise ValueError("unknown document kind: %r" % (kind,))
    rng = random.Random("%s:%s:%s" % (seed, kind, ordinal))
    pages = rng.randint(MIN_PAGES, MAX_PAGES)
    ctx = _context(kind, seed, ordinal, rng)
    lines = _body_lines(kind, rng, ctx, pages * LINES_PER_PAGE)
    pages_lines = [lines[i * LINES_PER_PAGE:(i + 1) * LINES_PER_PAGE] for i in range(pages)]
    title = "%s %s" % (TITLES[kind], ctx["ref"])
    data = _build_pdf(title, pages_lines)
    return {
        "bytes": data,
        "length": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "pages": pages,
        "title": title,
    }


def verify_document(data, expected_sha256, expected_length):
    """Recompute length and SHA-256 from the bytes and compare with expectations."""
    if not isinstance(data, (bytes, bytearray)):
        return False
    if len(data) != expected_length:
        return False
    digest = hashlib.sha256(bytes(data)).hexdigest()
    return digest == str(expected_sha256).lower()


_ENTRY_RE = re.compile(rb"(\d{10}) (\d{5}) ([nf]) \n")


def validate_pdf(data):
    """Check structure: header, ASCII, startxref, xref offsets, trailer, EOF.

    Returns a list of problem strings. An empty list means the file is well formed.
    """
    problems = []
    if not isinstance(data, (bytes, bytearray)):
        return ["not bytes"]
    data = bytes(data)
    try:
        data.decode("ascii")
    except UnicodeDecodeError:
        problems.append("non-ASCII bytes present")
    if not data.startswith(b"%PDF-"):
        problems.append("missing %PDF- header")
    if not data.rstrip().endswith(b"%%EOF"):
        problems.append("missing %%EOF trailer marker")

    sx = data.rfind(b"startxref")
    if sx < 0:
        return problems + ["missing startxref"]
    try:
        xref_offset = int(data[sx + len(b"startxref"):].split()[0])
    except (ValueError, IndexError):
        return problems + ["startxref value is not an integer"]
    if data[xref_offset:xref_offset + 5] != b"xref\n":
        return problems + ["startxref does not point at an xref table"]

    header = re.match(rb"xref\n0 (\d+)\n", data[xref_offset:])
    if not header:
        return problems + ["malformed xref subsection header"]
    size = int(header.group(1))
    pos = xref_offset + header.end()
    for num in range(size):
        entry = data[pos + 20 * num: pos + 20 * (num + 1)]
        match = _ENTRY_RE.fullmatch(entry)
        if not match:
            problems.append("malformed xref entry %d" % num)
            continue
        if match.group(3) == b"f":
            continue
        offset = int(match.group(1))
        if not data[offset:].startswith(("%d 0 obj" % num).encode("ascii")):
            problems.append("xref offset for object %d does not point at its header" % num)

    trailer = data.rfind(b"trailer")
    if trailer < 0:
        problems.append("missing trailer dictionary")
    else:
        trailer_text = data[trailer:sx]
        size_match = re.search(rb"/Size (\d+)", trailer_text)
        if not size_match or int(size_match.group(1)) != size:
            problems.append("trailer /Size does not match xref subsection")
        if b"/Root 1 0 R" not in trailer_text:
            problems.append("trailer /Root missing or wrong")
    return problems


def page_count(data):
    """Return the /Count of the page tree, or None if absent."""
    match = re.search(rb"/Type /Pages /Kids \[[^\]]*\] /Count (\d+)", bytes(data))
    return int(match.group(1)) if match else None


if __name__ == "__main__":
    for kind in KINDS:
        doc = make_document(kind, 1, 1)
        print("%-22s pages=%d length=%d sha256=%s" % (kind, doc["pages"], doc["length"], doc["sha256"]))
