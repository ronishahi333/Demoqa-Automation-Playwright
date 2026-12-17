#!/usr/bin/env python3
"""Render web UI (manual functional) test cases (JSON) into the QA team's Excel test case template.

Usage:
    python build_workbook.py cases.json "Test Case/Apply Coupon Test Cases.xlsx"

Missing parent folders of the output path are created. Everything goes on ONE sheet.

The workbook uses only features that survive a Google Sheets import:
cell styles, borders, merges, rich strings (bold runs, stored as shared strings with
full font info), list data validation, COUNTIF/COUNTA formulas and simple conditional formatting.

Input JSON shape (see SKILL.md for field meaning):
{
  "testing_start_date": "2026-12-17",            # optional, defaults to today
  "sheet_name": "DP-123 Apply Coupon",           # <= 31 chars
  "scenarios": [
    {
      "id": "TS_ACV_01",                         # TS_<initials of title>_01
      "title": "Apply Coupon Validation",
      "category": "Negative",                    # Positive|Negative|Boundary|UI|Access|Accessibility
      "cases": [
        {
          "id": "TC_ACV_01",                     # TC_<same initials>_NN, NN = 01, 02, ...
          "title": "Verify if ...",
          "priority": "Critical",                # Critical|High|Medium|Low
          "precondition": "...",
          "test_data": "...",
          "steps": "1. ...\n2. ...",
          "expected": "One or two sentences; important values in \"double quotes\" render bold"
        }
      ]
    }
  ]
}
The Remarks column is always left blank for the tester.
"""
import datetime as _dt
import json
import os
import re
import sys

import math

import xlsxwriter
from xlsxwriter.utility import xl_rowcol_to_cell, xl_col_to_name

STATUSES = ["PASS", "FAIL", "BLOCKED", "INCOMPLETE", "DEFFERED"]  # spelling matches the team template
FEATURE_STATUSES = ["Complete", "Incomplete"]
PRIORITIES = ["Critical", "High", "Medium", "Low"]
CATEGORIES = ["Positive", "Negative", "Boundary", "UI", "Access", "Accessibility"]
SMALL_WORDS = {"a", "an", "the", "of", "for", "and", "or", "with", "by", "to", "in", "on", "at", "via"}

VAGUE_PATTERNS = [
    r"\bas expected\b", r"\bproperly\b", r"\bappropriate\b", r"\bcorrectly\b",
    r"\bworks? fine\b", r"\bshould work\b", r"\bproper (error|response|message)\b",
    r"\bvalid response\b", r"\bcorrect response\b", r"\betc\.?\b", r"\bsome error\b", r"\bsuitable\b",
]

PRIORITY_FILL = {"Critical": "#F4CCCC", "High": "#FCE5CD", "Medium": "#FFF2CC", "Low": "#EFEFEF"}
STATUS_FILL = {"PASS": "#D9EAD3", "FAIL": "#F4CCCC", "BLOCKED": "#FCE5CD", "INCOMPLETE": "#FFF2CC", "DEFFERED": "#D9D9D9"}
FEATURE_FILL = {"Complete": "#D9EAD3", "Incomplete": "#FFF2CC"}
PINK, BLUE = "#F2CEEF", "#DAE9F8"
FONT = {"font_name": "Calibri", "font_size": 11}

TC_HEADERS = [
    ("Test Scenario ID", 18), ("Test Scenario", 32), ("Test Case ID", 14),
    ("Test Case Title", 40), ("Priority", 11), ("Precondition", 36),
    ("Test Data", 40), ("Test Steps", 44), ("Expected Result", 55),
    ("Actual Result", 16), ("Test Status", 14), ("Remarks", 22),
]
COL = {name: i for i, (name, _) in enumerate(TC_HEADERS)}  # 0-based for xlsxwriter
WIDTH = {i: w for i, (_, w) in enumerate(TC_HEADERS)}
# Columns merged when consecutive rows of the same scenario hold the same value.
SCENARIO_COLS = ("Test Scenario ID", "Test Scenario")
MERGE_COLS = ["Test Scenario ID", "Test Scenario", "Precondition", "Test Data", "Test Steps"]
# Columns whose long text is split onto a new line after each sentence / clause.
BREAK_COLS = ["Precondition", "Expected Result"]
BREAK_AT = 60  # characters; shorter text stays on one line


def initials(title):
    words = re.findall(r"[A-Za-z0-9]+", title)
    return "".join(w[0].upper() for w in words if w.lower() not in SMALL_WORDS)


def validate(data):
    errors, warnings = [], []
    seen_sheets, seen_ids = set(), set()
    for ep in [data]:
        name = ep.get("sheet_name", "")
        if not name or len(name) > 31 or re.search(r"[\[\]:*?/\\]", name):
            errors.append(f"Bad sheet_name {name!r} (1-31 chars, no []:*?/\\)")
        if name.lower() in seen_sheets:
            errors.append(f"Duplicate sheet_name {name!r}")
        seen_sheets.add(name.lower())
        cats = set()
        for sc in ep.get("scenarios", []):
            sid, stitle = sc.get("id", ""), sc.get("title", "")
            cats.add(sc.get("category"))
            if sc.get("category") not in CATEGORIES:
                errors.append(f"{sid}: category must be one of {CATEGORIES}")
            m = re.fullmatch(r"TS_([A-Z0-9]+)_01", sid)
            if not m:
                errors.append(f"{sid!r}: scenario id must look like TS_<INITIALS>_01")
                abbr = None
            else:
                abbr = m.group(1)
                if abbr != initials(stitle):
                    warnings.append(f"{sid}: initials of '{stitle}' are {initials(stitle)}, not {abbr}")
            if sid in seen_ids:
                errors.append(f"Duplicate scenario id {sid} - make the scenario title more specific")
            seen_ids.add(sid)
            if not sc.get("cases"):
                errors.append(f"{sid}: scenario has no test cases")
            for n, tc in enumerate(sc.get("cases", []), 1):
                tid = tc.get("id")
                if abbr and tid != f"TC_{abbr}_{n:02d}":
                    errors.append(f"{tid}: expected id TC_{abbr}_{n:02d}")
                if tid in seen_ids:
                    errors.append(f"Duplicate test case id {tid}")
                seen_ids.add(tid)
                for f in ("id", "title", "priority", "test_data", "steps", "expected"):
                    if not str(tc.get(f, "")).strip():
                        errors.append(f"{tid}: missing {f}")
                if not str(tc.get("title", "")).startswith("Verify if "):
                    errors.append(f"{tid}: title must start with 'Verify if'")
                if tc.get("priority") not in PRIORITIES:
                    errors.append(f"{tid}: priority must be one of {PRIORITIES}")
                exp = str(tc.get("expected", ""))
                if re.match(r"\s*1\.\s*(open|go to|navigate to|launch)\b.*(https?://|www\.)", str(tc.get("steps", "")), re.I):
                    warnings.append(f"{tid}: first step only opens a URL - start with the action on the page")
                blob = " ".join(str(tc.get(f, "")) for f in ("title", "precondition", "test_data", "steps", "expected"))
                if re.search(r"\bNPR\b|\bRs\.?\s?\d|\+977|\bNepal|\bKathmandu|\bLalitpur|\bPokhara|\bBhaktapur", blob, re.I):
                    warnings.append(f"{tid}: Nepali location, phone or currency - use fake US-style data")
                if len(exp.split()) < 6:
                    warnings.append(f"{tid}: expected result is too short - write a full sentence")
                if re.search(r"\b(because|since|due to|as the)\b", exp, re.I):
                    warnings.append(f"{tid}: expected result gives a reason - state only the outcome")
                if len(re.findall(r"[.;](\s|$)", exp.replace("e.g.", "eg"))) > 2:
                    warnings.append(f"{tid}: expected result has more than two sentences")
                if exp.count('"') % 2:
                    warnings.append(f"{tid}: unbalanced double quotes in expected result")
                for pat in VAGUE_PATTERNS:
                    if re.search(pat, exp, re.I) or re.search(pat, str(tc.get("title", "")), re.I):
                        warnings.append(f"{tid}: vague wording matches /{pat}/ - make it checkable")
        missing = [c for c in CATEGORIES if c not in cats]
        if missing:
            warnings.append(f"{name}: no scenarios for categories {missing}")
        used = {tc.get("priority") for sc in ep.get("scenarios", []) for tc in sc.get("cases", [])}
        for p in PRIORITIES:
            if p not in used:
                warnings.append(f"{name}: no {p} test cases - see the coverage checklist")
    return errors, warnings


class Formats:
    """Cache of xlsxwriter formats keyed by their properties."""

    def __init__(self, wb):
        self.wb, self.cache = wb, {}

    def get(self, **props):
        p = dict(FONT, **props)
        key = tuple(sorted(p.items()))
        if key not in self.cache:
            self.cache[key] = self.wb.add_format(p)
        return self.cache[key]

    def cell(self, align="left", valign="top", bold=False, fill=None, border=True):
        props = {"text_wrap": True, "align": align, "valign": valign}
        if border:
            props["border"] = 1
        if bold:
            props["bold"] = True
        if fill:
            props["bg_color"] = fill
        return self.get(**props)


def break_sentences(text):
    """Put each sentence / clause of long text on its own line (inside the same cell).

    Splits after '. ', '; ' and ': ' that are outside "double quotes". Decimals such as
    2450.50 and abbreviations such as e.g. are left alone.
    """
    if not text or len(text) <= BREAK_AT:
        return text
    out, inq, i = [], False, 0
    while i < len(text):
        ch = text[i]
        out.append(ch)
        if ch == '"':
            inq = not inq
        elif (not inq and ch in ".;" and i + 1 < len(text) and text[i + 1] == " "
              and not re.search(r"\b(e\.g|i\.e|vs|etc)\.$", "".join(out[-5:]))):
            out.append("\n")
            i += 2
            continue
        i += 1
    return "".join(out).strip()


def rich_parts(text, bold_fmt):
    """Split text into xlsxwriter rich-string fragments with "quoted" values bold.

    The quote marks stay plain; only the value between them is bold.
    """
    runs = []  # (is_bold, text)
    for p in re.split(r'("[^"\n]*")', text):
        if not p:
            continue
        if len(p) >= 2 and p[0] == '"' and p[-1] == '"':
            runs += [(False, '"'), (True, p[1:-1]), (False, '"')]
        else:
            runs.append((False, p))
    merged = []
    for b, t in runs:
        if not t:
            continue
        if merged and merged[-1][0] == b:
            merged[-1] = (b, merged[-1][1] + t)
        else:
            merged.append((b, t))
    frags = []
    for b, t in merged:
        frags += [bold_fmt, t] if b else [t]
    return frags


def lines_needed(text, width):
    if not text:
        return 1
    per_line = max(int(width * 0.95) - 1, 8)
    return sum(max(1, math.ceil(len(seg) / per_line)) for seg in str(text).split("\n"))


def write_text(ws, fmt, r, c, text, cell_fmt, bold_quotes=True):
    """Write text; anything inside "double quotes" is bold, in every column."""
    if bold_quotes and text and '"' in text:
        frags = rich_parts(text, fmt.get(bold=True))
        if len(frags) > 1:
            ws.write_rich_string(r, c, *frags, cell_fmt)
            return
    ws.write_string(r, c, text or "", cell_fmt)


def merge_block(ws, fmt, r1, r2, c, value, align, valign):
    """Merge rows r1..r2 in column c into one cell with no inner borders.

    Scenario ID / Scenario use centre + middle; other columns use left + top. Each hidden
    cell gets only the outer edges of the border; otherwise some viewers (Google
    Sheets, LibreOffice Online) draw the inner row lines and the merge looks like
    separate blank rows.
    """
    first_fmt = fmt.get(text_wrap=True, align=align, valign=valign,
                        top=1, left=1, right=1, bottom=1 if r1 == r2 else 0)
    ws.merge_range(r1, c, r2, c, "", first_fmt)
    write_text(ws, fmt, r1, c, value, first_fmt, bold_quotes=True)
    for r in range(r1 + 1, r2 + 1):
        ws.write_blank(r, c, None, fmt.get(text_wrap=True, align=align, valign=valign,
                                           left=1, right=1, bottom=1 if r == r2 else 0))


def build_sheet(ws, fmt, ep, start_date):
    for i, w in WIDTH.items():
        ws.set_column(i, i, w)

    # Header block A1:B6 (the team's original six rows)
    header = [
        ("Prepared By", ""),
        ("Testing Start Date", start_date),
        ("Testing End Date", ""),
        ("Jira Ticket Link", ""),  # always blank: the tester fills it in
        ("Ticket Status", "In Development"),
        ("Notes", ""),
    ]
    for r, (label, value) in enumerate(header):
        ws.write_string(r, 0, label, fmt.get(border=1, valign="vcenter"))
        centred = label in ("Ticket Status", "Testing Start Date")
        ws.write_string(r, 1, value, fmt.cell(align="center" if centred else "left", valign="vcenter"))

    scenarios = ep["scenarios"]

    # Features to be Tested
    feat_hdr = len(header) + 1
    hdr_fmt = lambda fill: fmt.cell(align="center", valign="vcenter", bold=True, fill=fill)
    for c, title in enumerate(["S.NO", "Features to be Tested", "Status"]):
        ws.write_string(feat_hdr, c, title, hdr_fmt(PINK))
    for i, sc in enumerate(scenarios, start=1):
        r = feat_hdr + i
        ws.write_number(r, 0, i, fmt.cell(align="center", valign="vcenter"))
        ws.write_string(r, 1, sc["title"], fmt.cell(valign="vcenter"))
        ws.write_blank(r, 2, None, fmt.cell(align="center", valign="vcenter"))
    feat_first, feat_last = feat_hdr + 1, feat_hdr + len(scenarios)

    # Test case table
    tc_hdr = feat_last + 2
    for c, (title, _) in enumerate(TC_HEADERS):
        ws.write_string(tc_hdr, c, title, hdr_fmt(BLUE))
    first = tc_hdr + 1
    plain, centre = fmt.cell(), fmt.cell(align="center")
    mid = fmt.cell(align="center", valign="vcenter")  # single-case scenarios: same look as a merged block
    r = first
    for sc in scenarios:
        rows = []
        for tc in sc["cases"]:
            rows.append({
                "Test Scenario ID": sc["id"], "Test Scenario": sc["title"],
                "Test Case ID": tc["id"], "Test Case Title": tc["title"],
                "Priority": tc["priority"],
                "Precondition": break_sentences(tc.get("precondition", "")),
                "Test Data": tc.get("test_data", ""), "Test Steps": tc.get("steps", ""),
                "Expected Result": break_sentences(tc.get("expected", "")),
                "Actual Result": "", "Test Status": "", "Remarks": "",
            })
        block_start = r
        # merge runs of identical values (top-aligned so they start at the first case)
        merged_cells = set()
        for name in MERGE_COLS:
            c, i = COL[name], 0
            while i < len(rows):
                j = i
                while j + 1 < len(rows) and rows[j + 1][name] == rows[i][name]:
                    j += 1
                if j > i:
                    merge_block(ws, fmt, block_start + i, block_start + j, c, rows[i][name],
                                *(("center", "vcenter") if name in SCENARIO_COLS else ("left", "top")))
                    merged_cells.update((block_start + k, c) for k in range(i, j + 1))
                i = j + 1
        for k, row in enumerate(rows):
            rr = block_start + k
            for name, v in row.items():
                c = COL[name]
                if (rr, c) in merged_cells:
                    continue
                if name == "Priority":
                    ws.write_string(rr, c, v, fmt.cell(align="center", valign="vcenter", bold=v == "Critical", fill=PRIORITY_FILL[v]))
                elif name in SCENARIO_COLS:
                    ws.write_string(rr, c, v, mid)
                elif name == "Test Case ID":
                    ws.write_string(rr, c, v, mid)  # centred horizontally and vertically
                elif name == "Test Case Title":
                    write_text(ws, fmt, rr, c, v, fmt.cell(valign="vcenter"), bold_quotes=True)  # left, vertically centred
                elif name == "Test Status":
                    ws.write_string(rr, c, v, centre)
                else:
                    write_text(ws, fmt, rr, c, v, plain, bold_quotes=True)
            # row height from the tallest non-merged cell, so wrapped lines are visible on open
            h = max(lines_needed(v, WIDTH[COL[n]]) for n, v in row.items()
                    if n not in MERGE_COLS or (rr, COL[n]) not in merged_cells)
            ws.set_row(rr, 16 * h + 4)
        # make sure merged blocks are tall enough for their text
        for name in MERGE_COLS:
            c = COL[name]
            need = lines_needed(rows[0][name], WIDTH[c]) * 16 + 4
            have = sum(16 * max(lines_needed(v, WIDTH[COL[n]]) for n, v in row.items()
                                if (block_start + k, COL[n]) not in merged_cells) + 4
                       for k, row in enumerate(rows))
            if (block_start, c) in merged_cells and need > have:
                extra = (need - have) / len(rows)
                for k, row in enumerate(rows):
                    base = 16 * max(lines_needed(v, WIDTH[COL[n]]) for n, v in row.items()
                                    if (block_start + k, COL[n]) not in merged_cells) + 4
                    ws.set_row(block_start + k, base + extra)
        r += len(rows)
    last = max(r - 1, first)

    st, idc, pr = xl_col_to_name(COL["Test Status"]), xl_col_to_name(COL["Test Case ID"]), xl_col_to_name(COL["Priority"])
    status_rng = f"${st}${first + 1}:${st}${last + 1}"

    # Summary block (F1:G7)
    s1 = COL["Precondition"]
    ws.merge_range(0, s1, 0, s1 + 1, "Summary", fmt.cell(align="center", valign="vcenter", bold=True))
    for i, s in enumerate(STATUSES, start=1):
        ws.write_string(i, s1, s, fmt.cell(align="center", valign="vcenter"))
        ws.write_formula(i, s1 + 1, f'=COUNTIF({status_rng},"{s}")', fmt.cell(align="center", valign="vcenter"), 0)
    ws.write_string(6, s1, "TOTAL", fmt.cell(align="center", valign="vcenter"))
    ws.write_formula(6, s1 + 1, f"=COUNTA(${idc}${first + 1}:${idc}${last + 1})",
                     fmt.cell(align="center", valign="vcenter"), r - first)

    # Dropdowns
    ws.data_validation(first, COL["Test Status"], last, COL["Test Status"], {"validate": "list", "source": STATUSES})
    ws.data_validation(feat_first, 2, feat_last, 2, {"validate": "list", "source": FEATURE_STATUSES})
    ws.data_validation(first, COL["Priority"], last, COL["Priority"], {"validate": "list", "source": PRIORITIES})

    for s, color in STATUS_FILL.items():
        ws.conditional_format(first, COL["Test Status"], last, COL["Test Status"], {
            "type": "formula", "criteria": f'={st}{first + 1}="{s}"', "format": fmt.wb.add_format({"bg_color": color})})
    for s, color in FEATURE_FILL.items():
        ws.conditional_format(feat_first, 2, feat_last, 2, {
            "type": "formula", "criteria": f'=C{feat_first + 1}="{s}"', "format": fmt.wb.add_format({"bg_color": color})})

    ws.set_zoom(90)
    ws.set_landscape()
    ws.fit_to_pages(1, 0)

def main():
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(2)
    with open(sys.argv[1], encoding="utf-8") as f:
        data = json.load(f)
    errors, warnings = validate(data)
    for w in warnings:
        print("WARNING:", w)
    if errors:
        for e in errors:
            print("ERROR:", e)
        sys.exit(1)
    start = data.get("testing_start_date") or _dt.date.today().isoformat()
    out = sys.argv[2]
    if os.path.dirname(out):
        os.makedirs(os.path.dirname(out), exist_ok=True)
    wb = xlsxwriter.Workbook(out)
    fmt = Formats(wb)
    build_sheet(wb.add_worksheet(data["sheet_name"]), fmt, data, start)
    wb.close()
    n = sum(len(sc["cases"]) for sc in data["scenarios"])
    print(f"Saved {os.path.abspath(out)}: 1 sheet, {n} test cases")


if __name__ == "__main__":
    main()
