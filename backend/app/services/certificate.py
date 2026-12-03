"""结课奖状 PDF（A4 横版，可直接打印给学员）。"""

from __future__ import annotations

import io
from datetime import date
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .report import _register_font

NAVY = colors.HexColor("#0d47a1")
GOLD = colors.HexColor("#c9a227")
LIGHT = colors.HexColor("#f3f8ff")


def _esc(value: object, default: str = "—") -> str:
    if value is None:
        return default
    text = str(value).strip()
    return escape(text) if text else default


def build_certificate_pdf(
    *,
    student_name: str,
    coach_name: str,
    course_name: str,
    comment: str,
    venue_name: str | None,
    completed_on: date,
    site_name: str = "游泳教学",
) -> bytes:
    font = _register_font()
    page_size = landscape(A4)
    styles = getSampleStyleSheet()

    title = ParagraphStyle(
        "cert_title", parent=styles["Title"], fontName=font, fontSize=34, leading=42,
        textColor=NAVY, spaceAfter=2,
    )
    subtitle = ParagraphStyle(
        "cert_subtitle", parent=styles["Normal"], fontName=font, fontSize=11, leading=16,
        textColor=GOLD, spaceAfter=18,
    )
    body = ParagraphStyle(
        "cert_body", parent=styles["Normal"], fontName=font, fontSize=13, leading=22,
        alignment=1, textColor=colors.HexColor("#37474f"),
    )
    name_style = ParagraphStyle(
        "cert_name", parent=body, fontSize=26, leading=34, textColor=NAVY,
    )
    label = ParagraphStyle(
        "cert_label", parent=styles["Normal"], fontName=font, fontSize=10.5, leading=14,
        textColor=colors.HexColor("#607d8b"),
    )
    comment_style = ParagraphStyle(
        "cert_comment", parent=styles["Normal"], fontName=font, fontSize=11, leading=18,
        textColor=colors.HexColor("#455a64"),
    )
    footer = ParagraphStyle(
        "cert_footer", parent=styles["Normal"], fontName=font, fontSize=10.5, leading=15,
        alignment=1, textColor=colors.HexColor("#546e7a"),
    )
    small = ParagraphStyle(
        "cert_small", parent=styles["Normal"], fontName=font, fontSize=8.5, leading=12,
        alignment=1, textColor=colors.HexColor("#90a4ae"),
    )

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=page_size,
        leftMargin=2.4 * cm, rightMargin=2.4 * cm,
        topMargin=1.7 * cm, bottomMargin=1.7 * cm,
        title=f"{student_name} 结课证书", author=coach_name,
    )

    story = [
        Paragraph(_esc(site_name), subtitle),
        Paragraph("结 课 证 书", title),
        Paragraph("CERTIFICATE OF COMPLETION", subtitle),
        Spacer(1, 0.2 * cm),
        Paragraph("兹 证 明", body),
        Spacer(1, 0.15 * cm),
        Paragraph(_esc(student_name), name_style),
        Spacer(1, 0.25 * cm),
        Paragraph(
            f"已完成《{_esc(course_name)}》课程学习，达到结课要求，准予结课。",
            body,
        ),
        Spacer(1, 0.7 * cm),
    ]

    comment_table = Table(
        [
            [Paragraph("教练评语", label)],
            [Paragraph(_esc(comment).replace("\n", "<br/>"), comment_style)],
        ],
        colWidths=[22.5 * cm],
    )
    comment_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
        ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#bbdefb")),
        ("LINEBEFORE", (0, 0), (0, -1), 3, GOLD),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, 0), 8),
        ("BOTTOMPADDING", (0, 1), (-1, 1), 10),
    ]))
    story.append(comment_table)
    story.append(Spacer(1, 1.0 * cm))

    done = f"{completed_on.year} 年 {completed_on.month} 月 {completed_on.day} 日"
    footer_table = Table(
        [[
            Paragraph(f"教练签名：{_esc(coach_name)}", footer),
            Paragraph(f"所属场馆：{_esc(venue_name, '—')}", footer),
            Paragraph(f"结课日期：{done}", footer),
        ]],
        colWidths=[7.5 * cm] * 3,
    )
    footer_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("LINEABOVE", (0, 0), (-1, 0), 0.5, colors.HexColor("#cfd8dc")),
    ]))
    story.append(footer_table)
    story.append(Spacer(1, 0.5 * cm))
    story.append(Paragraph(f"本证书由 {_esc(site_name)} 出具", small))

    def _draw_border(canvas, doc_obj):
        width, height = page_size
        canvas.saveState()
        canvas.setStrokeColor(NAVY)
        canvas.setLineWidth(2.4)
        canvas.rect(0.9 * cm, 0.9 * cm, width - 1.8 * cm, height - 1.8 * cm)
        canvas.setStrokeColor(GOLD)
        canvas.setLineWidth(0.8)
        canvas.rect(1.15 * cm, 1.15 * cm, width - 2.3 * cm, height - 2.3 * cm)
        canvas.restoreState()

    doc.build(story, onFirstPage=_draw_border, onLaterPages=_draw_border)
    return buf.getvalue()
