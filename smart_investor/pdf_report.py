"""Render the Markdown assessment report as a dated PDF (reportlab).

The PDF is generated from exactly the same text as the Markdown report, so the two never disagree. It supports the subset of Markdown the report
uses: # / ## / ### headings, paragraphs, '- ' bullets, '> ' quotes, pipe tables, **bold** and _italic_. Every page carries the generation date and
the methodology version.
"""
from __future__ import annotations

import io
import re
from datetime import datetime
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import HRFlowable, ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .config import METHODOLOGY_VERSION, PRODUCT_NAME

NAVY, TEAL, GRID = colors.HexColor("#0B1F3A"), colors.HexColor("#0F766E"), colors.HexColor("#CBD5E1")
_FONT_CANDIDATES = [("DejaVuSans", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
                    ("DejaVuSans", "/usr/share/fonts/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf")]


def _fonts() -> tuple[str, str, bool]:
    """A font that can print the rupee sign if one is installed (DejaVu), else Helvetica with 'Rs ' substituted."""
    import os
    for name, reg, bold in _FONT_CANDIDATES:
        if os.path.exists(reg) and os.path.exists(bold):
            try:
                pdfmetrics.registerFont(TTFont(name, reg))
                pdfmetrics.registerFont(TTFont(name + "-Bold", bold))
                pdfmetrics.registerFontFamily(name, normal=name, bold=name + "-Bold", italic=name, boldItalic=name + "-Bold")
                return name, name + "-Bold", True
            except Exception:
                pass
    return "Helvetica", "Helvetica-Bold", False


def _inline(text: str, rupee_ok: bool) -> str:
    s = escape(text)
    if not rupee_ok:
        s = s.replace("₹", "Rs ")
    s = s.replace("≈", "~").replace("→", "->") if not rupee_ok else s
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<![\w])_(.+?)_(?![\w])", r"<i>\1</i>", s)
    return s


def _is_table_sep(line: str) -> bool:
    return bool(re.fullmatch(r"\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?", line.strip()))


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def markdown_to_pdf(md: str, title: str = PRODUCT_NAME, methodology_version: str = METHODOLOGY_VERSION,
                    generated_at: datetime | None = None, compress: bool = True) -> bytes:
    generated_at = generated_at or datetime.now()
    base, bold, rupee_ok = _fonts()
    ss = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=ss["BodyText"], fontName=base, fontSize=9.5, leading=13.5, alignment=TA_LEFT, textColor=colors.HexColor("#0F172A"))
    h1 = ParagraphStyle("h1", parent=body, fontName=bold, fontSize=18, leading=22, textColor=NAVY, spaceAfter=6)
    h2 = ParagraphStyle("h2", parent=body, fontName=bold, fontSize=13, leading=17, textColor=TEAL, spaceBefore=12, spaceAfter=4)
    h3 = ParagraphStyle("h3", parent=body, fontName=bold, fontSize=11, leading=14, spaceBefore=8, spaceAfter=3)
    quote = ParagraphStyle("quote", parent=body, leftIndent=8, backColor=colors.HexColor("#FFFBEB"), borderPadding=5, spaceBefore=4, spaceAfter=6)
    cell = ParagraphStyle("cell", parent=body, fontSize=8, leading=10.5)
    cellb = ParagraphStyle("cellb", parent=cell, fontName=bold)

    story: list = []
    lines = md.splitlines()
    i = 0
    first_h1 = True
    while i < len(lines):
        line = lines[i].rstrip()
        if not line.strip():
            i += 1
            continue
        if line.startswith("|") and i + 1 < len(lines) and _is_table_sep(lines[i + 1]):
            header = _cells(line)
            rows = [header]
            i += 2
            while i < len(lines) and lines[i].startswith("|"):
                r = _cells(lines[i])
                rows.append((r + [""] * len(header))[: len(header)])
                i += 1
            data = [[Paragraph(_inline(c, rupee_ok), cellb if ri == 0 else cell) for c in row] for ri, row in enumerate(rows)]
            tbl = Table(data, repeatRows=1, hAlign="LEFT", colWidths=None)
            tbl.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E6F2F1")), ("GRID", (0, 0), (-1, -1), 0.4, GRID),
                                     ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                                     ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
            story += [tbl, Spacer(1, 6)]
            continue
        if line.startswith("### "):
            story.append(Paragraph(_inline(line[4:], rupee_ok), h3))
        elif line.startswith("## "):
            story.append(Paragraph(_inline(line[3:], rupee_ok), h2))
        elif line.startswith("# "):
            story.append(Paragraph(_inline(line[2:], rupee_ok), h1))
            if first_h1:
                story.append(HRFlowable(width="100%", thickness=1.2, color=TEAL, spaceAfter=6))
                first_h1 = False
        elif line.startswith("> "):
            story.append(Paragraph(_inline(line[2:], rupee_ok), quote))
        elif line.startswith("---"):
            story.append(HRFlowable(width="100%", thickness=0.5, color=GRID, spaceBefore=6, spaceAfter=6))
        elif line.startswith("- "):
            items = []
            while i < len(lines) and lines[i].startswith("- "):
                items.append(ListItem(Paragraph(_inline(lines[i][2:], rupee_ok), body), leftIndent=12))
                i += 1
            story.append(ListFlowable(items, bulletType="bullet", start="•", leftIndent=12, bulletFontName=base))
            continue
        else:
            story.append(Paragraph(_inline(line, rupee_ok), body))
        i += 1

    stamp = f"{PRODUCT_NAME} · Methodology v{methodology_version} · Generated {generated_at:%d %b %Y %H:%M}"

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont(base, 7.5)
        canvas.setFillColor(colors.HexColor("#64748B"))
        canvas.drawString(18 * mm, 10 * mm, stamp.replace("·", "|") if not rupee_ok else stamp)
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
        canvas.restoreState()

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=18 * mm,
                            title=title, author=PRODUCT_NAME, subject=f"Methodology version {methodology_version}", pageCompression=1 if compress else 0)
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()
