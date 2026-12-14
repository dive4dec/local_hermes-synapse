#!/usr/bin/env python
"""
docx-build-template.py — copy-and-edit skeleton for department-facing Word memos.
Run with the Hermes venv python:
    cd /var/www/moodledata/.hermes/venv/bin && ./python /tmp/build_x_docx.py
Requires: ./python -m pip install python-docx  (once)
After building, ALWAYS verify by reopening and dumping content (last block).
"""
from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

NAVY = RGBColor(0x1F, 0x3A, 0x5F)
GREY = RGBColor(0x55, 0x55, 0x55)

doc = Document()
style = doc.styles['Normal']
style.font.name = 'Calibri'
style.font.size = Pt(11)
style.paragraph_format.space_after = Pt(6)


def shade_cell(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), hexcolor)
    tcPr.append(shd)


def add_title(text):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(18)
    r.font.color.rgb = NAVY
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(2)


def add_sub(text):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.italic = True
    r.font.size = Pt(11)
    r.font.color.rgb = GREY
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(14)


def h1(text):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(13)
    r.font.color.rgb = NAVY
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(4)


def h2(text):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(11.5)
    r.font.color.rgb = NAVY
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(2)


def para(text, size=11, after=6):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.font.size = Pt(size)
    p.paragraph_format.space_after = Pt(after)


def bullet(text, level=0):
    p = doc.add_paragraph(style='List Bullet')
    p.paragraph_format.left_indent = Inches(0.25 + 0.25 * level)
    p.paragraph_format.space_after = Pt(3)
    p.add_run(text)


def memo_header(pairs):
    """Borderless 2-col To/From/Date/Re table."""
    t = doc.add_table(rows=len(pairs), cols=2)
    t.alignment = WD_TABLE_ALIGNMENT.LEFT
    for i, (k, v) in enumerate(pairs):
        c0, c1 = t.cell(i, 0), t.cell(i, 1)
        c0.width = Inches(0.8)
        c1.width = Inches(5.7)
        r0 = c0.paragraphs[0].add_run(k)
        r0.bold = True
        r0.font.size = Pt(10.5)
        r1 = c1.paragraphs[0].add_run(v)
        r1.font.size = Pt(10.5)
        c0.paragraphs[0].paragraph_format.space_after = Pt(1)
        c1.paragraphs[0].paragraph_format.space_after = Pt(1)
    tblPr = t._tbl.tblPr
    borders = OxmlElement('w:tblBorders')
    for edge in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        e = OxmlElement('w:' + edge)
        e.set(qn('w:val'), 'none')
        borders.append(e)
    tblPr.append(borders)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def data_table(rows, first_col_left=True):
    """Shaded-header table. rows[0] = header. First column left-aligned, rest centred."""
    t = doc.add_table(rows=len(rows), cols=len(rows[0]))
    t.style = 'Light Grid Accent 1'
    t.alignment = WD_TABLE_ALIGNMENT.LEFT
    for j, cell in enumerate(t.rows[0].cells):
        cell.text = ''
        r = cell.paragraphs[0].add_run(rows[0][j])
        r.bold = True
        r.font.size = Pt(10)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        shade_cell(cell, '1F3A5F')
        cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    for i in range(1, len(rows)):
        for j in range(len(rows[0])):
            cell = t.rows[i].cells[j]
            cell.text = ''
            r = cell.paragraphs[0].add_run(rows[i][j])
            r.font.size = Pt(10)
            left = (j == 0) and first_col_left
            cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT if left else WD_ALIGN_PARAGRAPH.CENTER
            if j == 0:
                r.bold = True


def footer_note(text):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.font.size = Pt(8)
    r.font.color.rgb = GREY
    r.italic = True


# ============================ CONTENT ============================
add_title("Document Title")
add_sub("Subtitle — Scope (date) — Evidence and Recommendation")

memo_header([
    ("To", "…"),
    ("From", "…"),
    ("Date", "…"),
    ("Re", "…"),
])

h1("1. Purpose and Recommendation")
para("Context paragraph. ")
para("Recommendation. <decision sentence, stated explicitly>.")

h1("2. The Arrangement in Use")
bullet("…")

h1("3. Evidence")
h2("3.1 Cohort outcome")
bullet("…")
h2("3.2 Per-student outcomes")
para("…", after=4)
data_table([
    ("Student", "Standard", "Time used", "Score", "%"),
    ("SURNAME", "…", "…", "…", "…"),
])
h2("3.3 Nature of the difficulties")
para("…")

h1("4. Risks of the Alternative")
bullet("…")

h1("5. Recommendation")
para("…")

footer_note("Data note: figures verified against the live records on <date>. "
            "Names identified for internal review only.")

# ============================ SAVE + VERIFY ============================
out = "/var/www/moodledata/.hermes/cron/output/NAME.docx"
doc.save(out)
print("saved", out)

# Verify: reopen and dump — DO NOT skip this before delivering.
d = Document(out)
for p in d.paragraphs:
    if p.text.strip():
        print(p.text)
print("=== TABLES ===")
for t in d.tables:
    for row in t.rows:
        print(" | ".join(c.text for c in row.cells))
    print("---")
