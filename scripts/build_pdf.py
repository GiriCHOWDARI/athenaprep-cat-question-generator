"""Render docs/DOCUMENTATION.md to docs/AthenaPrep_CAT_QGen_Documentation.pdf with reportlab.

Supports the subset of Markdown used in the documentation: headings, paragraphs,
bullet / numbered lists, fenced code, pipe tables, **bold**, *italic* and `code`,
plus two placeholders: [[DIAGRAM]] (architecture diagram) and [[SAMPLES]]
(a few questions pulled from outputs/generated_questions.json).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from reportlab.graphics.shapes import Drawing, Group, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "docs" / "DOCUMENTATION.md"
OUT = ROOT / "docs" / "AthenaPrep_CAT_QGen_Documentation.pdf"

INK = colors.HexColor("#1f2933")
ACCENT = colors.HexColor("#2f5d8a")
MUTED = colors.HexColor("#e8eef4")

ss = getSampleStyleSheet()
BODY = ParagraphStyle("body", parent=ss["BodyText"], fontName="Helvetica", fontSize=9.5, leading=13.2, textColor=INK, spaceAfter=5)
H1 = ParagraphStyle("h1", parent=BODY, fontName="Helvetica-Bold", fontSize=19, leading=23, textColor=ACCENT, spaceAfter=8)
H2 = ParagraphStyle("h2", parent=BODY, fontName="Helvetica-Bold", fontSize=13.5, leading=17, textColor=ACCENT, spaceBefore=10, spaceAfter=5)
H3 = ParagraphStyle("h3", parent=BODY, fontName="Helvetica-Bold", fontSize=11, leading=14, spaceBefore=6, spaceAfter=3)
CELL = ParagraphStyle("cell", parent=BODY, fontSize=8.2, leading=10.4, spaceAfter=0)
CELLB = ParagraphStyle("cellb", parent=CELL, fontName="Helvetica-Bold")
CODE = ParagraphStyle("code", fontName="Courier", fontSize=7.6, leading=9.4, textColor=INK, backColor=MUTED,
                      borderPadding=5, leftIndent=4, rightIndent=4, spaceBefore=3, spaceAfter=8)
BUL = ParagraphStyle("bul", parent=BODY, leftIndent=12, bulletIndent=2, spaceAfter=2.5)


def inline(t: str) -> str:
    t = t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    t = re.sub(r"`([^`]+)`", r'<font face="Courier" size="8.4">\1</font>', t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<![\w*])\*([^*]+)\*(?![\w*])", r"<i>\1</i>", t)
    return t


def diagram() -> Drawing:
    W, H = 170 * mm, 122 * mm
    outer = Drawing(W, H)
    d = Group()
    d.translate(0, 22)

    def box(x, y, w, h, title, lines, fill):
        d.add(Rect(x, y, w, h, rx=4, ry=4, fillColor=fill, strokeColor=ACCENT, strokeWidth=0.8))
        d.add(String(x + 5, y + h - 11, title, fontName="Helvetica-Bold", fontSize=8, fillColor=INK))
        for i, l in enumerate(lines):
            d.add(String(x + 5, y + h - 22 - i * 9, l, fontName="Helvetica", fontSize=6.6, fillColor=INK))

    def arrow(x1, y1, x2, y2, label=""):
        d.add(Line(x1, y1, x2, y2, strokeColor=ACCENT, strokeWidth=1))
        import math
        a = math.atan2(y2 - y1, x2 - x1)
        p = [x2, y2, x2 - 6 * math.cos(a - 0.4), y2 - 6 * math.sin(a - 0.4), x2 - 6 * math.cos(a + 0.4), y2 - 6 * math.sin(a + 0.4)]
        d.add(Polygon(p, fillColor=ACCENT, strokeColor=ACCENT))
        if label:
            d.add(String((x1 + x2) / 2 + 3, (y1 + y2) / 2 + 3, label, fontName="Helvetica-Oblique", fontSize=6.2, fillColor=ACCENT))

    light = colors.HexColor("#f4f7fa")
    green = colors.HexColor("#eef6ee")
    amber = colors.HexColor("#fbf4e6")
    # row 1: request + KB
    box(4, 262, 120, 50, "Generation request", ["section, topic, difficulty, n", "CLI / Python API"], light)
    box(330, 248, 150, 64, "Knowledge base", ["30 concept notes (formulas, methods)", "27 verified reference questions", "10 source passages (VARC)"], green)
    # row 2: generators
    box(4, 168, 150, 70, "Template generators", ["QA: 15 templates x 3 levels", "DILR: constraint puzzles, DI tables", "VARC: para-jumble, odd one out", "answer known by construction"], light)
    box(170, 168, 150, 70, "LLM generator (RAG)", ["Claude (Anthropic SDK) / OpenAI", "prompt = retrieved concepts +", "exemplars + avoid-list + schema", "returns solution_code / evidence"], light)
    box(330, 168, 150, 64, "Retrieval index", ["word + char TF-IDF (+ dense opt.)", "FAISS IndexFlatIP (cosine)", "concepts | exemplars | duplicates"], green)
    # row 3: question record
    box(88, 108, 230, 42, "Structured Question record (JSON)", ["stem, options, key, explanation, concepts, context,", "verification = proof record for independent re-checking"], light)
    # row 4: validator
    box(4, 18, 330, 74, "Validation pipeline", ["schema  |  answer key: solver / sandboxed code / constraint re-solve / provenance / evidence",
                                                 "ambiguity: unique option, DILR solution count, DI ties, opener rule, topic attribution",
                                                 "explanation: key match, exact arithmetic, concept grounding  |  duplicates: 4 signals",
                                                 "difficulty classifier  |  optional LLM blind-solve judge (n votes)"], amber)
    box(350, 62, 130, 30, "accept -> staging pool", ["10-15% random audit"], green)
    box(350, 26, 130, 30, "review -> reviewer queue", ["flags attached; 2nd reviewer for VARC"], amber)
    box(350, -4 + 0, 130, 22, "reject -> log + 10% audit", [], colors.HexColor("#f8e9e9"))
    arrow(64, 262, 64, 238)
    arrow(124, 290, 240, 238, "")
    arrow(330, 280, 245, 238, "concepts, exemplars")
    arrow(405, 248, 405, 232)
    arrow(80, 168, 160, 150)
    arrow(245, 168, 230, 150)
    arrow(200, 108, 170, 92)
    arrow(330, 200, 320, 200)
    arrow(334, 70, 350, 76)
    arrow(334, 50, 350, 41)
    arrow(334, 30, 350, 10)
    arrow(405, 168, 300, 92, "duplicate search")
    outer.add(d)
    outer.add(String(4, 2, "Figure 1. Generate, then verify independently. Reviewer decisions flow back into the knowledge base.",
                     fontName="Helvetica-Oblique", fontSize=7, fillColor=INK))
    return outer


def samples() -> list:
    path = ROOT / "outputs" / "generated_questions.json"
    if not path.exists():
        return [Paragraph("Run `python -m catqgen evaluate` to generate outputs first.", BODY)]
    qs = {q["id"]: q for q in json.loads(path.read_text())}
    out = [Paragraph("Six of the 39 items, one or more per section; the full set with validator verdicts is in "
                     "<font face='Courier'>outputs/sample_questions.md</font>.", BODY)]
    for qid in ["QA-15", "QA-02", "DILR-03a", "DILR-05a", "VARC-03", "VARC-RC-04"]:
        q = qs.get(qid)
        if not q:
            continue
        block = [Paragraph(f"<b>{q['id']}</b> - {q['section']} / {inline(q['topic'])} ({inline(q['subtopic'])}) - <i>{q['difficulty']}</i>", H3)]
        if q.get("context"):
            block.append(Preformatted(q["context"], CODE, maxLineLength=104))
        block.append(Paragraph("<b>Q.</b> " + inline(q["stem"]), BODY))
        if q["options"]:
            block.append(Paragraph("&nbsp;&nbsp; ".join(f"<b>{k}.</b> {inline(v)}" for k, v in q["options"].items()), BODY))
        key = f"{q['answer']} ({q['options'][q['answer']]})" if q["options"] else q["answer"]
        block.append(Paragraph(f"<b>Answer:</b> {inline(key)}", BODY))
        block.append(Preformatted(q["explanation"], CODE, maxLineLength=104))
        out.append(KeepTogether(block))
    return out


def table(rows: list[list[str]]):
    header, body = rows[0], rows[1:]
    ncol = len(header)
    data = [[Paragraph(inline(c), CELLB) for c in header]] + [[Paragraph(inline(c), CELL) for c in r] for r in body]
    total = 170 * mm
    lens = [max(len(r[i]) if i < len(r) else 0 for r in rows) for i in range(ncol)]
    lens = [min(max(l, 6), 60) for l in lens]
    widths = [total * l / sum(lens) for l in lens]
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), MUTED), ("LINEBELOW", (0, 0), (-1, 0), 0.6, ACCENT),
        ("LINEBELOW", (0, 1), (-1, -1), 0.25, colors.HexColor("#c9d3dd")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
    ]))
    return t


def build():
    lines = SRC.read_text().splitlines()
    story: list = []
    i = 0
    para: list[str] = []

    def flush():
        if para:
            story.append(Paragraph(inline(" ".join(para)), BODY))
            para.clear()

    while i < len(lines):
        l = lines[i]
        if l.startswith("```"):
            flush()
            j = i + 1
            buf = []
            while j < len(lines) and not lines[j].startswith("```"):
                buf.append(lines[j])
                j += 1
            story.append(Preformatted("\n".join(buf), CODE, maxLineLength=108))
            i = j + 1
            continue
        if l.strip() == "[[DIAGRAM]]":
            flush(); story.append(diagram()); story.append(Spacer(1, 6)); i += 1; continue
        if l.strip() == "[[SAMPLES]]":
            flush(); story += samples(); i += 1; continue
        if l.startswith("|"):
            flush()
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            story.append(table(rows)); story.append(Spacer(1, 6))
            continue
        if l.startswith("# "):
            flush(); story.append(Paragraph(inline(l[2:]), H1))
        elif l.startswith("## "):
            flush()
            if l.startswith("## Appendix"):
                story.append(PageBreak())
            story.append(Paragraph(inline(l[3:]), H2))
        elif l.startswith("### "):
            flush(); story.append(Paragraph(inline(l[4:]), H3))
        elif re.match(r"^\s*- ", l):
            flush(); story.append(Paragraph(inline(re.sub(r"^\s*- ", "", l)), BUL, bulletText="•"))
        elif re.match(r"^\d+\. ", l):
            flush()
            n, rest = l.split(". ", 1)
            story.append(Paragraph(inline(rest), BUL, bulletText=f"{n}."))
        elif not l.strip():
            flush()
        else:
            para.append(l.strip())
        i += 1
    flush()

    def on_page(c, doc):
        c.saveState()
        c.setFont("Helvetica", 7.5)
        c.setFillColor(colors.HexColor("#6b7785"))
        c.drawString(20 * mm, 10 * mm, "AthenaPrep assignment - CAT question generation and validation - Giri Chowdari")
        c.drawRightString(190 * mm, 10 * mm, f"{doc.page}")
        c.restoreState()

    doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=17 * mm,
                            bottomMargin=17 * mm, title="CAT Question Generation and Validation System", author="Giri Chowdari")
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    sys.exit(build())
